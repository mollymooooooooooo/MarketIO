import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { notificationsApi } from "../api/endpoints";
import type { NotificationItem } from "../api/schema";
import { useAuthStore } from "../store/authStore";
import { useToastStore } from "../store/toastStore";

const BASE_RECONNECT_DELAY_MS = 1000;
const MAX_RECONNECT_DELAY_MS = 30000;
const WS_CLOSE_UNAUTHORIZED = 4001;

function resolveWsUrl(accessToken: string): string {
  const configured = import.meta.env.VITE_WS_BASE_URL as string | undefined;
  if (configured) {
    const cleanBase = configured.replace(/\/$/, "");
    return `${cleanBase}/notifications/?token=${encodeURIComponent(accessToken)}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/notifications/?token=${encodeURIComponent(accessToken)}`;
}

function formatNotificationToast(notif: NotificationItem): {
  title: string;
  description: string;
  variant: "info" | "success" | "warning";
} {
  const p = notif.payload;
  switch (notif.type) {
    case "new_order":
      return {
        title: `Новый заказ #${String(p.order_id ?? "")}`,
        description: `Магазин «${String(p.vendor_name ?? "")}»: ${String(p.items_count ?? 0)} шт. на сумму ${String(p.vendor_subtotal ?? 0)} ₽`,
        variant: "success",
      };
    case "order_status":
      return {
        title: `Статус заказа #${String(p.order_id ?? "")} обновлен`,
        description: `Новый статус: ${String(p.status ?? "")}`,
        variant: "info",
      };
    case "vendor_approved":
      return {
        title: "Магазин верифицирован",
        description: `«${String(p.vendor_name ?? "")}» одобрен. Теперь вы можете публиковать товары.`,
        variant: "success",
      };
    case "vendor_rejected":
      return {
        title: "Заявка магазина отклонена",
        description: `Заявка «${String(p.vendor_name ?? "")}» отклонена администратором.`,
        variant: "warning",
      };
    case "vendor_application":
      return {
        title: "Новая заявка продавца",
        description: `Магазин «${String(p.vendor_name ?? "")}» (${String(p.owner_email ?? "")}) ожидает проверки.`,
        variant: "info",
      };
    default:
      return {
        title: "Новое уведомление",
        description: JSON.stringify(p),
        variant: "info",
      };
  }
}

export function useNotifications() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const pushToast = useToastStore((s) => s.pushToast);
  const queryClient = useQueryClient();

  const [wsConnected, setWsConnected] = useState(false);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const listQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: notificationsApi.list,
    enabled: Boolean(accessToken),
  });

  const unreadQuery = useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: notificationsApi.unreadCount,
    enabled: Boolean(accessToken),
  });

  const markReadMutation = useMutation({
    mutationFn: (id: number) => notificationsApi.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllReadMutation = useMutation({
    mutationFn: notificationsApi.markAllRead,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  useEffect(() => {
    if (!accessToken) {
      setWsConnected(false);
      return;
    }

    let isUnmounted = false;

    const connect = () => {
      if (isUnmounted) return;
      const ws = new WebSocket(resolveWsUrl(accessToken));
      wsRef.current = ws;

      ws.onopen = () => {
        reconnectAttemptsRef.current = 0;
        setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data) as {
            event?: string;
            notification?: NotificationItem;
          };
          if (parsed.event === "notification" && parsed.notification) {
            const notif = parsed.notification;
            pushToast(formatNotificationToast(notif));

            queryClient.invalidateQueries({ queryKey: ["notifications"] });
            if (notif.type === "order_status" || notif.type === "new_order") {
              queryClient.invalidateQueries({ queryKey: ["orders"] });
              queryClient.invalidateQueries({ queryKey: ["analytics"] });
            }
            if (notif.type === "vendor_approved" || notif.type === "vendor_rejected") {
              queryClient.invalidateQueries({ queryKey: ["vendor-me"] });
            }
          }
        } catch {
        }
      };

      ws.onclose = (event) => {
        setWsConnected(false);
        wsRef.current = null;
        if (isUnmounted || event.code === WS_CLOSE_UNAUTHORIZED) {
          return;
        }
        const attempt = reconnectAttemptsRef.current;
        const baseDelay = Math.min(BASE_RECONNECT_DELAY_MS * 2 ** attempt, MAX_RECONNECT_DELAY_MS);
        const jitter = Math.floor(Math.random() * 500);
        reconnectAttemptsRef.current += 1;

        reconnectTimerRef.current = window.setTimeout(connect, baseDelay + jitter);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      isUnmounted = true;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [accessToken, pushToast, queryClient]);

  return {
    wsConnected,
    notifications: listQuery.data?.results ?? [],
    unreadCount: unreadQuery.data?.unread_count ?? 0,
    markRead: markReadMutation.mutate,
    markAllRead: markAllReadMutation.mutate,
  };
}