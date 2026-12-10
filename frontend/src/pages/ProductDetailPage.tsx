import { FormEvent, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ImageOff, Star } from "lucide-react";

import { extractApiError } from "../api/client";
import { cartApi, catalogApi } from "../api/endpoints";
import { ProductCard } from "../components/ProductCard";
import { useAuthStore } from "../store/authStore";
import { useToastStore } from "../store/toastStore";

export function ProductDetailPage() {
  const { slug = "" } = useParams();
  const queryClient = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const pushToast = useToastStore((s) => s.pushToast);

  const [selectedSkuId, setSelectedSkuId] = useState<number | null>(null);
  const [quantity, setQuantity] = useState(1);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewText, setReviewText] = useState("");
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null);

  const productQuery = useQuery({
    queryKey: ["product", slug],
    queryFn: () => catalogApi.getProduct(slug),
    enabled: Boolean(slug),
  });

  const similarQuery = useQuery({
    queryKey: ["product-similar", slug],
    queryFn: () => catalogApi.getSimilar(slug),
    enabled: Boolean(slug),
  });

  const reviewsQuery = useQuery({
    queryKey: ["product-reviews", slug],
    queryFn: () => catalogApi.getReviews(slug),
    enabled: Boolean(slug),
  });

  const product = productQuery.data;

  useEffect(() => {
    if (product?.skus.length) {
      const firstAvailable = product.skus.find((s) => s.is_active && s.stock > 0) ?? product.skus[0];
      setSelectedSkuId(firstAvailable.id);
    }
  }, [product]);

  const addToCartMutation = useMutation({
    mutationFn: () => cartApi.addItem({ sku_id: selectedSkuId!, quantity }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["cart"] });
      pushToast({ title: "Добавлено в корзину", variant: "success" });
    },
    onError: (err) => {
      pushToast({ title: "Ошибка добавления", description: extractApiError(err), variant: "error" });
    },
  });

  const reviewMutation = useMutation({
    mutationFn: () => catalogApi.createReview(slug, { rating: reviewRating, text: reviewText }),
    onSuccess: () => {
      setReviewText("");
      queryClient.invalidateQueries({ queryKey: ["product-reviews", slug] });
      queryClient.invalidateQueries({ queryKey: ["product", slug] });
      pushToast({ title: "Отзыв опубликован", variant: "success" });
    },
    onError: (err) => {
      pushToast({ title: "Не удалось отправить отзыв", description: extractApiError(err), variant: "error" });
    },
  });

  if (productQuery.isLoading) return <p className="text-sm text-zinc-500">Загрузка товара...</p>;
  if (!product) return <p className="text-sm text-red-600">Товар не найден.</p>;

  const selectedSku = product.skus.find((s) => s.id === selectedSkuId) ?? null;
  const showImage = Boolean(product.image_url) && failedImageUrl !== product.image_url;

  const handleReviewSubmit = (e: FormEvent) => {
    e.preventDefault();
    reviewMutation.mutate();
  };

  return (
    <div className="space-y-10">
      <section className="grid grid-cols-1 gap-8 rounded-2xl border border-zinc-200 bg-white p-6 lg:grid-cols-3">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-5 lg:col-span-2">
          <div className="overflow-hidden rounded-xl border border-zinc-200 bg-zinc-100 md:col-span-2">
            <div className="aspect-square w-full">
              {showImage ? (
                <img
                  src={product.image_url}
                  alt={product.name}
                  onError={() => setFailedImageUrl(product.image_url)}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-zinc-400">
                  <ImageOff className="h-10 w-10" />
                  <span className="text-xs">Изображение отсутствует</span>
                </div>
              )}
            </div>
          </div>

          <div className="md:col-span-3">
            <p className="text-xs text-zinc-500">{product.category.full_path}</p>
            <h1 className="mt-1 text-2xl font-bold">{product.name}</h1>
            <div className="mt-2 flex flex-wrap items-center gap-4 text-sm text-zinc-600">
              <span>Продавец: <strong>{product.vendor.name}</strong></span>
              <span className="flex items-center gap-1">
                <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                {product.avg_rating.toFixed(1)} ({product.reviews_count} отзывов)
              </span>
            </div>
            <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-zinc-700">
              {product.description || "Описание отсутствует."}
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-zinc-500">Выберите вариант (SKU)</p>
          <div className="mt-3 space-y-2">
            {product.skus.map((sku) => (
              <button
                key={sku.id}
                type="button"
                onClick={() => setSelectedSkuId(sku.id)}
                className={`w-full rounded-xl border p-3 text-left text-sm transition ${
                  sku.id === selectedSkuId
                    ? "border-zinc-900 bg-white shadow-sm"
                    : "border-zinc-200 bg-white/60 hover:border-zinc-400"
                }`}
              >
                <div className="flex items-center justify-between font-semibold">
                  <span>{sku.sku_code}</span>
                  <span>{Number(sku.price).toLocaleString("ru-RU")} ₽</span>
                </div>
                <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-xs text-zinc-500">
                  <span>
                    {sku.attributes.map((a) => `${a.attribute_name}: ${a.value}`).join(" · ") || "Базовый вариант"}
                  </span>
                  <span>Остаток: {sku.stock}</span>
                </div>
              </button>
            ))}
          </div>

          {selectedSku && (
            <div className="mt-4 space-y-3 border-t border-zinc-200 pt-4">
              <div className="flex items-center justify-between">
                <span className="text-sm text-zinc-600">Количество:</span>
                <input
                  type="number"
                  min={1}
                  max={Math.max(1, selectedSku.stock)}
                  value={quantity}
                  onChange={(e) => setQuantity(Math.max(1, Number(e.target.value)))}
                  className="w-20 rounded-lg border border-zinc-300 px-2.5 py-1 text-center text-sm"
                />
              </div>
              <button
                type="button"
                disabled={selectedSku.stock === 0 || addToCartMutation.isPending}
                onClick={() => addToCartMutation.mutate()}
                className="w-full rounded-xl bg-zinc-900 py-2.5 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
              >
                {selectedSku.stock === 0 ? "Нет в наличии" : "Добавить в корзину"}
              </button>
            </div>
          )}
        </div>
      </section>

      {(similarQuery.data?.results.length ?? 0) > 0 && (
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-bold">Похожие товары</h2>
            <span className="text-xs text-zinc-500">подбор: {similarQuery.data?.mode}</span>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {similarQuery.data?.results.map((item) => (
              <ProductCard key={item.id} product={item} />
            ))}
          </div>
        </section>
      )}

      <section className="rounded-2xl border border-zinc-200 bg-white p-6">
        <h2 className="text-lg font-bold">Отзывы ({reviewsQuery.data?.count ?? 0})</h2>

        {user && (
          <form onSubmit={handleReviewSubmit} className="mt-4 space-y-3 rounded-xl bg-zinc-50 p-4">
            <div className="flex items-center gap-3 text-sm">
              <label htmlFor="rating">Оценка:</label>
              <select
                id="rating"
                value={reviewRating}
                onChange={(e) => setReviewRating(Number(e.target.value))}
                className="rounded-lg border border-zinc-300 px-2.5 py-1"
              >
                {[5, 4, 3, 2, 1].map((n) => (
                  <option key={n} value={n}>
                    {n} / 5
                  </option>
                ))}
              </select>
            </div>
            <textarea
              value={reviewText}
              onChange={(e) => setReviewText(e.target.value)}
              placeholder="Поделитесь впечатлением о товаре..."
              rows={2}
              className="w-full rounded-xl border border-zinc-300 p-3 text-sm"
            />
            <button
              type="submit"
              disabled={reviewMutation.isPending}
              className="rounded-xl bg-zinc-900 px-4 py-2 text-xs font-medium text-white hover:bg-zinc-800"
            >
              Оставить отзыв
            </button>
          </form>
        )}

        <div className="mt-4 divide-y divide-zinc-100">
          {reviewsQuery.data?.results.map((rev) => (
            <div key={rev.id} className="py-3">
              <div className="flex items-center justify-between text-xs text-zinc-500">
                <span className="font-semibold text-zinc-900">{rev.user_name}</span>
                <span>Оценка: {rev.rating} / 5</span>
              </div>
              {rev.text && <p className="mt-1 text-sm text-zinc-700">{rev.text}</p>}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}