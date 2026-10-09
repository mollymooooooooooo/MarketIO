import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { extractApiError } from "../api/client";
import { orderApi } from "../api/endpoints";
import type { Order } from "../api/schema";
import { useAuthStore } from "../store/authStore";
import { useToastStore } from "../store/toastStore";

const NEXT_STATUSES: Record<Order["status"], Order["status"][]> = {
  pending: ["paid", "cancelled"],
  paid: ["shipped", "cancelled"],
  shipped: ["completed"],
  completed: [],
  cancelled: [],
};

export function OrdersPage() {
  const user = useAuthStore((s) => s.user);
  const queryClient = useQueryClient();
  const pushToast = useToastStore((s) => s.pushToast);

  const [viewMode, setViewMode] = useState<"default" | "customer">("default");

  const ordersQuery = useQuery({
    queryKey: ["orders", viewMode],
    queryFn: () => orderApi.list(viewMode === "customer" ? "customer" : undefined),
    enabled: Boolean(user),
  });

  const payMutation = useMutation({
    mutationFn: (orderId: number) => orderApi.pay(orderId),
    onSuccess: (payment) => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      pushToast({
        title: `Заказ #${payment.order} оплачен`,
        description: `Транзакция: ${payment.transaction_id}`,
        variant: "success",
      });
    },
    onError: (err) =>
      pushToast({ title: "Ошибка оплаты", description: extractApiError(err), variant: "error" }),
  });

  const statusMutation = useMutation({
    mutationFn: ({ orderId, status }: { orderId: number; status: Order["status"] }) =>
      orderApi.updateStatus(orderId, status),
    onSuccess: (order) => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      pushToast({ title: `Статус заказа #${order.id}: ${order.status}`, variant: "success" });
    },
    onError: (err) =>
      pushToast({ title: "Нельзя изменить статус", description: extractApiError(err), variant: "error" }),
  });

  const canManageStatus =
    user && (user.role === "admin" || (user.role === "vendor" && viewMode === "default"));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold">Заказы</h1>
        {user?.role === "vendor" && (
          <div className="flex gap-2 rounded-xl bg-zinc-200/70 p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => setViewMode("default")}
              className={`rounded-lg px-3 py-1.5 ${viewMode === "default" ? "bg-white shadow-sm" : ""}`}
            >
              Заказы магазина
            </button>
            <button
              type="button"
              onClick={() => setViewMode("customer")}
              className={`rounded-lg px-3 py-1.5 ${viewMode === "customer" ? "bg-white shadow-sm" : ""}`}
            >
              Мои покупки
            </button>
          </div>
        )}
      </div>

      {ordersQuery.isLoading ? (
        <p className="text-sm text-zinc-500">Загрузка заказов...</p>
      ) : (ordersQuery.data?.results.length ?? 0) === 0 ? (
        <p className="rounded-2xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500">
          Заказов пока нет.
        </p>
      ) : (
        <div className="space-y-4">
          {ordersQuery.data?.results.map((order) => (
            <div key={order.id} className="rounded-2xl border border-zinc-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-100 pb-3">
                <div>
                  <span className="font-bold">Заказ #{order.id}</span>
                  <span className="ml-3 rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-semibold uppercase">
                    {order.status}
                  </span>
                  <p className="mt-1 text-xs text-zinc-500">
                    {new Date(order.created_at).toLocaleString("ru-RU")} · {order.user_email}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <span className="mr-2 text-lg font-bold">
                    {Number(order.total_amount).toLocaleString("ru-RU")} ₽
                  </span>

                  {order.status === "pending" && order.user_id === user?.id && (
                    <button
                      type="button"
                      disabled={payMutation.isPending}
                      onClick={() => payMutation.mutate(order.id)}
                      className="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                    >
                      Оплатить (Mock)
                    </button>
                  )}

                  {canManageStatus &&
                    NEXT_STATUSES[order.status].map((nextStatus) => (
                      <button
                        key={nextStatus}
                        type="button"
                        disabled={statusMutation.isPending}
                        onClick={() => statusMutation.mutate({ orderId: order.id, status: nextStatus })}
                        className="rounded-xl border border-zinc-300 px-3 py-1.5 text-xs font-medium hover:bg-zinc-100"
                      >
                        → {nextStatus}
                      </button>
                    ))}
                </div>
              </div>

              <div className="mt-3 space-y-1.5 text-sm">
                {order.items.map((item) => (
                  <div key={item.id} className="flex justify-between text-zinc-700">
                    <span>
                      {item.product_name_snapshot}{" "}
                      <span className="text-xs text-zinc-400">({item.sku_code})</span> × {item.quantity}
                    </span>
                    <span className="font-medium">
                      {Number(item.line_total).toLocaleString("ru-RU")} ₽
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}