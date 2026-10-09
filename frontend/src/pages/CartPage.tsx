import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";

import { extractApiError } from "../api/client";
import { cartApi, orderApi } from "../api/endpoints";
import { useAuthStore } from "../store/authStore";
import { useToastStore } from "../store/toastStore";

export function CartPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const pushToast = useToastStore((s) => s.pushToast);

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("Москва");
  const [street, setStreet] = useState("");
  const [postalCode, setPostalCode] = useState("");

  const cartQuery = useQuery({
    queryKey: ["cart"],
    queryFn: cartApi.get,
  });

  const updateQtyMutation = useMutation({
    mutationFn: ({ id, quantity }: { id: number; quantity: number }) =>
      cartApi.updateItem(id, quantity),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["cart"] }),
    onError: (err) =>
      pushToast({ title: "Нельзя изменить количество", description: extractApiError(err), variant: "error" }),
  });

  const removeMutation = useMutation({
    mutationFn: (id: number) => cartApi.removeItem(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["cart"] }),
  });

  const checkoutMutation = useMutation({
    mutationFn: () =>
      orderApi.create({
        full_name: fullName,
        phone,
        city,
        street,
        postal_code: postalCode,
      }),
    onSuccess: (order) => {
      queryClient.invalidateQueries({ queryKey: ["cart"] });
      queryClient.invalidateQueries({ queryKey: ["orders"] });
      pushToast({
        title: `Заказ #${order.id} оформлен`,
        description: `Сумма: ${Number(order.total_amount).toLocaleString("ru-RU")} ₽`,
        variant: "success",
      });
      navigate("/orders");
    },
    onError: (err) =>
      pushToast({ title: "Ошибка оформления заказа", description: extractApiError(err), variant: "error" }),
  });

  const cart = cartQuery.data;

  const handleCheckout = (e: FormEvent) => {
    e.preventDefault();
    checkoutMutation.mutate();
  };

  if (cartQuery.isLoading) return <p className="text-sm text-zinc-500">Загрузка корзины...</p>;

  if (!cart || cart.items.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-200 bg-white p-10 text-center">
        <p className="text-zinc-600">Корзина пока пуста.</p>
        <Link
          to="/"
          className="mt-4 inline-block rounded-xl bg-zinc-900 px-5 py-2.5 text-sm font-medium text-white"
        >
          Перейти в каталог
        </Link>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <div className="space-y-3 lg:col-span-2">
        <h1 className="text-xl font-bold">Корзина ({cart.total_items} шт.)</h1>
        {cart.items.map((item) => (
          <div
            key={item.id}
            className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-zinc-200 bg-white p-4"
          >
            <div>
              <Link to={`/products/${item.product_slug}`} className="font-semibold hover:underline">
                {item.product_name}
              </Link>
              <p className="text-xs text-zinc-500">
                {item.sku_code} · {item.vendor_name} · {Number(item.unit_price).toLocaleString("ru-RU")} ₽
              </p>
            </div>
            <div className="flex items-center gap-3">
              <input
                type="number"
                min={1}
                max={item.available_stock}
                value={item.quantity}
                onChange={(e) =>
                  updateQtyMutation.mutate({ id: item.id, quantity: Math.max(1, Number(e.target.value)) })
                }
                className="w-16 rounded-lg border border-zinc-300 px-2 py-1 text-center text-sm"
              />
              <span className="w-28 text-right font-semibold">
                {Number(item.subtotal).toLocaleString("ru-RU")} ₽
              </span>
              <button
                type="button"
                onClick={() => removeMutation.mutate(item.id)}
                className="rounded-lg p-1.5 text-zinc-400 hover:bg-red-50 hover:text-red-600"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-2xl border border-zinc-200 bg-white p-6">
        <h2 className="text-lg font-bold">Оформление заказа</h2>
        <div className="mt-2 flex items-baseline justify-between border-b border-zinc-100 pb-4">
          <span className="text-sm text-zinc-600">Итого:</span>
          <span className="text-2xl font-bold">
            {Number(cart.total_amount).toLocaleString("ru-RU")} ₽
          </span>
        </div>

        {!user ? (
          <div className="mt-4 text-sm text-zinc-600">
            Для оформления заказа необходимо{" "}
            <Link to="/login" className="font-semibold text-zinc-900 underline">
              войти в аккаунт
            </Link>
            .
          </div>
        ) : (
          <form onSubmit={handleCheckout} className="mt-4 space-y-3">
            <input
              required
              placeholder="ФИО получателя"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Телефон (+7999...)"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Город"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Улица, дом, квартира"
              value={street}
              onChange={(e) => setStreet(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Индекс (необязательно)"
              value={postalCode}
              onChange={(e) => setPostalCode(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={checkoutMutation.isPending}
              className="w-full rounded-xl bg-zinc-900 py-2.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              Подтвердить заказ
            </button>
          </form>
        )}
      </div>
    </div>
  );
}