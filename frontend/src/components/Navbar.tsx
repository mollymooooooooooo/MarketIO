import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart3, Bell, LogOut, Package, ShoppingCart, Store, User as UserIcon } from "lucide-react";

import { authApi, cartApi } from "../api/endpoints";
import { useNotifications } from "../hooks/useNotifications";
import { useAuthStore } from "../store/authStore";

const NOTIFICATION_TYPE_LABELS: Record<string, string> = {
  ORDER_STATUS: "Статус заказа",
  NEW_ORDER: "Новый заказ",
  ORDER_CREATED: "Новый заказ",
  PAYMENT_STATUS: "Оплата",
  NEW_REVIEW: "Новый отзыв",
  VENDOR_STATUS: "Статус магазина",
  SYSTEM: "Системное уведомление",
};

const ORDER_STATUS_LABELS: Record<string, string> = {
  pending: "ожидает оплаты",
  paid: "оплачен",
  processing: "в сборке",
  shipped: "отправлен",
  delivered: "доставлен",
  completed: "завершён",
  cancelled: "отменён",
  canceled: "отменён",
};

function formatNotificationType(type: string): string {
  const normalized = type.trim().toUpperCase();
  return NOTIFICATION_TYPE_LABELS[normalized] ?? type;
}

function formatNotificationMessage(payload: unknown): string {
  let data: unknown = payload;

  if (typeof data === "string") {
    const trimmed = data.trim();
    if (!trimmed) return "Новое уведомление";
    try {
      data = JSON.parse(trimmed);
    } catch {
      return trimmed;
    }
  }

  if (data && typeof data === "object" && !Array.isArray(data)) {
    const obj = data as Record<string, unknown>;

    for (const key of ["message", "text", "detail", "title"]) {
      const value = obj[key];
      if (typeof value === "string" && value.trim()) {
        return value;
      }
    }

    const orderId = obj.order_id ?? obj.order;
    const rawStatus = obj.new_status ?? obj.status;
    if (orderId !== undefined && typeof rawStatus === "string") {
      const statusLabel = ORDER_STATUS_LABELS[rawStatus.toLowerCase()] ?? rawStatus;
      return `Заказ #${String(orderId)}: ${statusLabel}`;
    }
    if (orderId !== undefined) {
      return `Обновление по заказу #${String(orderId)}`;
    }

    const entries = Object.entries(obj)
      .filter(([, value]) => value !== null && value !== undefined && value !== "")
      .map(([key, value]) => `${key}: ${String(value)}`);
    if (entries.length > 0) {
      return entries.join(" • ");
    }
  }

  return "Новое уведомление";
}

export function Navbar() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user, refreshToken, clearAuth } = useAuthStore();
  const [notifOpen, setNotifOpen] = useState(false);

  const { wsConnected, notifications, unreadCount, markRead, markAllRead } = useNotifications();

  const cartQuery = useQuery({
    queryKey: ["cart"],
    queryFn: cartApi.get,
  });

  const handleLogout = async () => {
    try {
      if (refreshToken) {
        await authApi.logout(refreshToken);
      }
    } finally {
      clearAuth();
      queryClient.clear();
      navigate("/login");
    }
  };

  return (
    <header className="sticky top-0 z-40 border-b border-zinc-200 bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4">
        <div className="flex items-center gap-6">
          <Link to="/" className="text-lg font-bold tracking-tight text-zinc-900">
            Marketplace
          </Link>
          <nav className="hidden items-center gap-5 text-sm font-medium text-zinc-600 md:flex">
            <Link to="/" className="hover:text-zinc-900">
              Каталог
            </Link>
            {user && (
              <Link to="/orders" className="flex items-center gap-1.5 hover:text-zinc-900">
                <Package className="h-4 w-4" />
                Заказы
              </Link>
            )}
            {user && (
              <Link to="/vendor/studio" className="flex items-center gap-1.5 hover:text-zinc-900">
                <Store className="h-4 w-4" />
                {user.role === "vendor" ? "Мой магазин" : "Стать продавцом"}
              </Link>
            )}
            {user?.role === "vendor" && (
              <Link to="/vendor/analytics" className="flex items-center gap-1.5 hover:text-zinc-900">
                <BarChart3 className="h-4 w-4" />
                Аналитика
              </Link>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to="/cart"
            className="relative flex items-center gap-1.5 rounded-lg border border-zinc-200 px-3 py-1.5 text-sm font-medium hover:bg-zinc-100"
          >
            <ShoppingCart className="h-4 w-4" />
            <span>Корзина</span>
            {(cartQuery.data?.total_items ?? 0) > 0 && (
              <span className="rounded-full bg-zinc-900 px-1.5 py-0.5 text-xs text-white">
                {cartQuery.data?.total_items}
              </span>
            )}
          </Link>

          {user && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((prev) => !prev)}
                className="relative rounded-lg border border-zinc-200 p-2 hover:bg-zinc-100"
                title={wsConnected ? "WebSocket подключен" : "WebSocket переподключается..."}
              >
                <Bell className="h-4 w-4" />
                <span
                  className={`absolute bottom-1 right-1 h-2 w-2 rounded-full ${
                    wsConnected ? "bg-emerald-500" : "bg-amber-400"
                  }`}
                />
                {unreadCount > 0 && (
                  <span className="absolute -right-1.5 -top-1.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1 text-[11px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-zinc-200 bg-white shadow-xl">
                  <div className="flex items-center justify-between border-b border-zinc-100 px-4 py-2.5">
                    <span className="text-sm font-semibold">Уведомления</span>
                    {unreadCount > 0 && (
                      <button
                        type="button"
                        onClick={() => markAllRead()}
                        className="text-xs font-medium text-zinc-600 hover:text-zinc-900"
                      >
                        Прочитать все
                      </button>
                    )}
                  </div>
                  <div className="max-h-80 divide-y divide-zinc-100 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <p className="p-4 text-center text-xs text-zinc-500">Уведомлений пока нет</p>
                    ) : (
                      notifications.map((n) => (
                        <button
                          key={n.id}
                          type="button"
                          onClick={() => !n.is_read && markRead(n.id)}
                          className={`block w-full px-4 py-3 text-left text-xs hover:bg-zinc-50 ${
                            n.is_read ? "opacity-60" : "bg-zinc-50/70 font-medium"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[11px] font-semibold uppercase tracking-wide text-zinc-500">
                              {formatNotificationType(n.type)}
                            </span>
                            {!n.is_read && <span className="h-2 w-2 shrink-0 rounded-full bg-blue-600" />}
                          </div>
                          <p className="mt-1 leading-relaxed text-zinc-800">
                            {formatNotificationMessage(n.payload)}
                          </p>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden items-center gap-1 text-xs text-zinc-600 sm:flex">
                <UserIcon className="h-3.5 w-3.5" />
                {user.email}
                <span className="rounded bg-zinc-100 px-1.5 py-0.5 font-medium text-zinc-700">
                  {user.role}
                </span>
              </span>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-lg border border-zinc-200 p-2 text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
                title="Выйти"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="rounded-lg bg-zinc-900 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-zinc-800"
            >
              Войти
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}