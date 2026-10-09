import { X } from "lucide-react";

import { useToastStore } from "../store/toastStore";

const VARIANT_STYLES: Record<string, string> = {
  info: "border-zinc-300 bg-white text-zinc-900",
  success: "border-emerald-300 bg-emerald-50 text-emerald-950",
  warning: "border-amber-300 bg-amber-50 text-amber-950",
  error: "border-red-300 bg-red-50 text-red-950",
};

export function ToastContainer() {
  const toasts = useToastStore((s) => s.toasts);
  const removeToast = useToastStore((s) => s.removeToast);

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`flex items-start justify-between gap-3 rounded-xl border p-4 shadow-lg transition-all ${
            VARIANT_STYLES[toast.variant ?? "info"]
          }`}
        >
          <div className="text-sm">
            <p className="font-semibold">{toast.title}</p>
            {toast.description && <p className="mt-1 text-xs opacity-80">{toast.description}</p>}
          </div>
          <button
            type="button"
            onClick={() => removeToast(toast.id)}
            className="rounded p-0.5 opacity-60 hover:opacity-100"
            aria-label="Закрыть уведомление"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
}