import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";

import { extractApiError } from "../api/client";
import { authApi, catalogApi, vendorApi } from "../api/endpoints";
import { useAuthStore } from "../store/authStore";
import { useToastStore } from "../store/toastStore";

interface SkuDraft {
  sku_code: string;
  price: string;
  stock: number;
}

export function VendorStudioPage() {
  const queryClient = useQueryClient();
  const { user, setUser } = useAuthStore();
  const pushToast = useToastStore((s) => s.pushToast);

  const [shopName, setShopName] = useState("");
  const [shopDesc, setShopDesc] = useState("");

  const [prodName, setProdName] = useState("");
  const [prodDesc, setProdDesc] = useState("");
  const [categoryId, setCategoryId] = useState<number>(0);
  const [skus, setSkus] = useState<SkuDraft[]>([
    { sku_code: "", price: "4990.00", stock: 10 },
    { sku_code: "", price: "5490.00", stock: 5 },
  ]);

  const vendorQuery = useQuery({
    queryKey: ["vendor-me"],
    queryFn: vendorApi.me,
    enabled: user?.role === "vendor",
    retry: false,
  });

  const categoriesQuery = useQuery({
    queryKey: ["categories-flat"],
    queryFn: catalogApi.getCategoriesFlat,
  });

  const createVendorMutation = useMutation({
    mutationFn: () => vendorApi.create({ name: shopName, description: shopDesc }),
    onSuccess: async (vendor) => {
      const updatedUser = await authApi.me();
      setUser(updatedUser);
      queryClient.invalidateQueries({ queryKey: ["vendor-me"] });
      pushToast({
        title: `Магазин «${vendor.name}» создан`,
        description: "Ожидает одобрения администратора в Django Admin.",
        variant: "success",
      });
    },
    onError: (err) =>
      pushToast({ title: "Не удалось создать магазин", description: extractApiError(err), variant: "error" }),
  });

  const createProductMutation = useMutation({
    mutationFn: () =>
      catalogApi.createProduct({
        name: prodName,
        description: prodDesc,
        category_id: categoryId || (categoriesQuery.data?.[0]?.id ?? 1),
        skus: skus.map((s) => ({ ...s, attribute_value_ids: [] })),
      }),
    onSuccess: (product) => {
      setProdName("");
      setProdDesc("");
      queryClient.invalidateQueries({ queryKey: ["products"] });
      pushToast({
        title: `Товар «${product.name}» создан`,
        description: "Эмбеддинг для семантического поиска поставлен в очередь Celery.",
        variant: "success",
      });
    },
    onError: (err) =>
      pushToast({ title: "Ошибка создания товара", description: extractApiError(err), variant: "error" }),
  });

  if (user?.role !== "vendor") {
    return (
      <div className="mx-auto max-w-lg rounded-2xl border border-zinc-200 bg-white p-6">
        <h1 className="text-xl font-bold">Стать продавцом</h1>
        <p className="mt-1 text-sm text-zinc-600">
          Отправьте заявку на открытие магазина. После верификации вы сможете публиковать товары и видеть аналитику.
        </p>
        <form
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            createVendorMutation.mutate();
          }}
          className="mt-4 space-y-3"
        >
          <input
            required
            placeholder="Название магазина"
            value={shopName}
            onChange={(e) => setShopName(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
          />
          <textarea
            placeholder="Описание магазина"
            rows={3}
            value={shopDesc}
            onChange={(e) => setShopDesc(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
          />
          <button
            type="submit"
            disabled={createVendorMutation.isPending}
            className="w-full rounded-xl bg-zinc-900 py-2.5 text-sm font-medium text-white hover:bg-zinc-800"
          >
            Создать магазин
          </button>
        </form>
      </div>
    );
  }

  const vendor = vendorQuery.data;

  return (
    <div className="space-y-6">
      {vendor && (
        <div className="flex flex-wrap items-center justify-between rounded-2xl border border-zinc-200 bg-white p-5">
          <div>
            <h1 className="text-xl font-bold">{vendor.name}</h1>
            <p className="text-sm text-zinc-500">{vendor.description}</p>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold uppercase ${
              vendor.verification_status === "approved"
                ? "bg-emerald-100 text-emerald-800"
                : vendor.verification_status === "rejected"
                  ? "bg-red-100 text-red-800"
                  : "bg-amber-100 text-amber-800"
            }`}
          >
            Статус: {vendor.verification_status}
          </span>
        </div>
      )}

      {vendor?.verification_status === "approved" ? (
        <form
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            createProductMutation.mutate();
          }}
          className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-6"
        >
          <h2 className="text-lg font-bold">Добавить новый товар с SKU</h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <input
              required
              placeholder="Название товара (например, Пуховик полярный)"
              value={prodName}
              onChange={(e) => setProdName(e.target.value)}
              className="rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
            />
            <select
              required
              value={categoryId || (categoriesQuery.data?.[0]?.id ?? "")}
              onChange={(e) => setCategoryId(Number(e.target.value))}
              className="rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
            >
              {categoriesQuery.data?.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.full_path}
                </option>
              ))}
            </select>
          </div>
          <textarea
            placeholder="Подробное описание (используется для семантического поиска pgvector)"
            rows={3}
            value={prodDesc}
            onChange={(e) => setProdDesc(e.target.value)}
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm"
          />

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold">Варианты товара (SKU)</span>
              <button
                type="button"
                onClick={() => setSkus((prev) => [...prev, { sku_code: "", price: "1000.00", stock: 1 }])}
                className="flex items-center gap-1 rounded-lg border border-zinc-300 px-2.5 py-1 text-xs font-medium hover:bg-zinc-100"
              >
                <Plus className="h-3.5 w-3.5" /> Добавить SKU
              </button>
            </div>
            {skus.map((sku, idx) => (
              <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-4">
                <input
                  required
                  placeholder="Артикул (SKU-001)"
                  value={sku.sku_code}
                  onChange={(e) =>
                    setSkus((prev) =>
                      prev.map((item, i) => (i === idx ? { ...item, sku_code: e.target.value } : item))
                    )
                  }
                  className="rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  type="number"
                  step="0.01"
                  min="0.01"
                  placeholder="Цена"
                  value={sku.price}
                  onChange={(e) =>
                    setSkus((prev) =>
                      prev.map((item, i) => (i === idx ? { ...item, price: e.target.value } : item))
                    )
                  }
                  className="rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
                <input
                  required
                  type="number"
                  min="0"
                  placeholder="Остаток"
                  value={sku.stock}
                  onChange={(e) =>
                    setSkus((prev) =>
                      prev.map((item, i) =>
                        i === idx ? { ...item, stock: Math.max(0, Number(e.target.value)) } : item
                      )
                    )
                  }
                  className="rounded-xl border border-zinc-300 px-3 py-2 text-sm"
                />
                {skus.length > 1 && (
                  <button
                    type="button"
                    onClick={() => setSkus((prev) => prev.filter((_, i) => i !== idx))}
                    className="flex items-center justify-center rounded-xl border border-zinc-200 text-zinc-500 hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>

          <button
            type="submit"
            disabled={createProductMutation.isPending}
            className="rounded-xl bg-zinc-900 px-6 py-2.5 text-sm font-medium text-white hover:bg-zinc-800"
          >
            Опубликовать товар
          </button>
        </form>
      ) : (
        <p className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
          Публикация товаров станет доступна сразу после одобрения магазина администратором.
        </p>
      )}
    </div>
  );
}