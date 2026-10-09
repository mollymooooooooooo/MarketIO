import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { RefreshCw } from "lucide-react";

import { extractApiError } from "../api/client";
import { analyticsApi } from "../api/endpoints";
import { useToastStore } from "../store/toastStore";

export function VendorAnalyticsPage() {
  const queryClient = useQueryClient();
  const pushToast = useToastStore((s) => s.pushToast);

  const [metric, setMetric] = useState<"revenue" | "units">("revenue");
  const [period, setPeriod] = useState<"7d" | "30d" | "90d">("30d");
  const [granularity, setGranularity] = useState<"day" | "week" | "month">("day");

  const summaryQuery = useQuery({
    queryKey: ["analytics", "summary"],
    queryFn: analyticsApi.summary,
  });

  const timeseriesQuery = useQuery({
    queryKey: ["analytics", "timeseries", metric, period],
    queryFn: () => analyticsApi.timeseries(metric, period),
  });

  const salesQuery = useQuery({
    queryKey: ["analytics", "sales", granularity],
    queryFn: () => analyticsApi.sales({ granularity }),
  });

  const topSkusQuery = useQuery({
    queryKey: ["analytics", "top-skus"],
    queryFn: () => analyticsApi.topSkus(20),
  });

  const refreshMutation = useMutation({
    mutationFn: analyticsApi.refresh,
    onSuccess: (res) => {
      pushToast({
        title: "Обновление витрин запущено",
        description: res.detail,
        variant: "success",
      });
      window.setTimeout(() => {
        queryClient.invalidateQueries({ queryKey: ["analytics"] });
      }, 1500);
    },
    onError: (err) => {
      pushToast({
        title: "Ограничение обновления",
        description: extractApiError(err, "Повторное обновление доступно не чаще 1 раза в минуту."),
        variant: "warning",
      });
    },
  });

  const summary = summaryQuery.data;
  const chartPoints =
    timeseriesQuery.data?.points.map((p) => ({
      date: p.date.slice(5),
      value: Number(p.value),
    })) ?? [];

  const salesBars =
    salesQuery.data?.results.map((r) => ({
      period: r.period,
      revenue: Number(r.revenue),
      orders: r.orders_count,
    })) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Аналитика продавца</h1>
          <p className="text-xs text-zinc-500">
            Данные из Materialized Views (автообновление Celery Beat каждые 5 минут
            {summary?.last_refreshed_at
              ? ` · последний refresh: ${new Date(summary.last_refreshed_at).toLocaleTimeString("ru-RU")}`
              : ""}
            )
          </p>
        </div>

        <button
          type="button"
          disabled={refreshMutation.isPending}
          onClick={() => refreshMutation.mutate()}
          className="flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${refreshMutation.isPending ? "animate-spin" : ""}`} />
          Обновить витрины
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Выручка"
          value={summary ? `${Number(summary.total_revenue).toLocaleString("ru-RU")} ₽` : "—"}
        />
        <KpiCard label="Оплаченные заказы" value={summary ? String(summary.total_orders) : "—"} />
        <KpiCard
          label="Средний чек (AOV)"
          value={summary ? `${Number(summary.avg_order_value).toLocaleString("ru-RU")} ₽` : "—"}
        />
        <KpiCard
          label="Конверсия"
          value={summary ? `${Number(summary.conversion_rate).toFixed(1)} %` : "—"}
        />
      </div>

      <div className="rounded-2xl border border-zinc-200 bg-white p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold">Динамика продаж</h2>
          <div className="flex gap-2 text-xs">
            <select
              value={metric}
              onChange={(e) => setMetric(e.target.value as "revenue" | "units")}
              className="rounded-lg border border-zinc-300 px-2.5 py-1.5"
            >
              <option value="revenue">Выручка (₽)</option>
              <option value="units">Проданные единицы (шт.)</option>
            </select>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value as "7d" | "30d" | "90d")}
              className="rounded-lg border border-zinc-300 px-2.5 py-1.5"
            >
              <option value="7d">7 дней</option>
              <option value="30d">30 дней</option>
              <option value="90d">90 дней</option>
            </select>
          </div>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartPoints}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
              <XAxis dataKey="date" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Area
                type="monotone"
                dataKey="value"
                name={metric === "revenue" ? "Выручка" : "Единицы"}
                stroke="#18181b"
                fill="#e4e4e7"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl border border-zinc-200 bg-white p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-bold">Выручка по периодам</h2>
          <select
            value={granularity}
            onChange={(e) => setGranularity(e.target.value as "day" | "week" | "month")}
            className="rounded-lg border border-zinc-300 px-2.5 py-1.5 text-xs"
          >
            <option value="day">По дням</option>
            <option value="week">По неделям</option>
            <option value="month">По месяцам</option>
          </select>
        </div>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={salesBars}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
              <XAxis dataKey="period" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="revenue" name="Выручка (₽)" fill="#18181b" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-white">
        <div className="border-b border-zinc-100 px-6 py-4">
          <h2 className="text-base font-bold">Топ-20 SKU по выручке</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-zinc-50 text-xs uppercase text-zinc-500">
              <tr>
                <th className="px-6 py-3">#</th>
                <th className="px-6 py-3">SKU</th>
                <th className="px-6 py-3">Товар</th>
                <th className="px-6 py-3 text-right">Продано (шт.)</th>
                <th className="px-6 py-3 text-right">Выручка</th>
                <th className="px-6 py-3 text-right">Остаток</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {(topSkusQuery.data?.length ?? 0) === 0 ? (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-zinc-500">
                    Пока нет данных по продажам.
                  </td>
                </tr>
              ) : (
                topSkusQuery.data?.map((row) => (
                  <tr key={row.sku_id} className="hover:bg-zinc-50">
                    <td className="px-6 py-3 font-semibold">{row.rank}</td>
                    <td className="px-6 py-3 font-mono text-xs">{row.sku_code}</td>
                    <td className="px-6 py-3">{row.product_name}</td>
                    <td className="px-6 py-3 text-right">{row.units_sold}</td>
                    <td className="px-6 py-3 text-right font-semibold">
                      {Number(row.revenue).toLocaleString("ru-RU")} ₽
                    </td>
                    <td className="px-6 py-3 text-right text-zinc-500">{row.current_stock}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function KpiCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-5">
      <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">{label}</p>
      <p className="mt-2 text-2xl font-bold text-zinc-900">{value}</p>
    </div>
  );
}