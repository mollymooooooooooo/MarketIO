import { FormEvent, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, Sparkles } from "lucide-react";

import { catalogApi } from "../api/endpoints";
import { ProductCard } from "../components/ProductCard";
import { useAuthStore } from "../store/authStore";

export function CatalogPage() {
  const user = useAuthStore((s) => s.user);

  const [searchInput, setSearchInput] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [semanticMode, setSemanticMode] = useState(true);
  const [categorySlug, setCategorySlug] = useState("");
  const [priceMin, setPriceMin] = useState("");
  const [priceMax, setPriceMax] = useState("");
  const [ordering, setOrdering] = useState("-created_at");

  const categoriesQuery = useQuery({
    queryKey: ["categories-flat"],
    queryFn: catalogApi.getCategoriesFlat,
  });

  const catalogQuery = useQuery({
    queryKey: ["products", { categorySlug, priceMin, priceMax, ordering, q: semanticMode ? "" : submittedQuery }],
    queryFn: () =>
      catalogApi.getProducts({
        category: categorySlug || undefined,
        price_min: priceMin || undefined,
        price_max: priceMax || undefined,
        ordering,
        q: !semanticMode && submittedQuery ? submittedQuery : undefined,
      }),
    enabled: !(semanticMode && submittedQuery.length > 0),
  });

  const semanticQuery = useQuery({
    queryKey: ["products-semantic-search", submittedQuery],
    queryFn: () => catalogApi.semanticSearch(submittedQuery),
    enabled: semanticMode && submittedQuery.length > 0,
  });

  const recommendedQuery = useQuery({
    queryKey: ["products-recommended"],
    queryFn: catalogApi.getRecommended,
    enabled: Boolean(user) && !submittedQuery,
  });

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    setSubmittedQuery(searchInput.trim());
  };

  const isShowingSemantic = semanticMode && submittedQuery.length > 0;
  const products = isShowingSemantic
    ? (semanticQuery.data?.results ?? [])
    : (catalogQuery.data?.results ?? []);
  const isLoading = isShowingSemantic ? semanticQuery.isLoading : catalogQuery.isLoading;

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-zinc-200 bg-white p-6">
        <form onSubmit={handleSearch} className="flex flex-col gap-3 md:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-zinc-400" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Попробуйте по смыслу: «теплая зимняя куртка»..."
              className="w-full rounded-xl border border-zinc-300 py-2.5 pl-10 pr-4 text-sm focus:border-zinc-900 focus:outline-none"
            />
          </div>
          <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-zinc-200 px-3.5 py-2 text-xs font-medium text-zinc-700">
            <input
              type="checkbox"
              checked={semanticMode}
              onChange={(e) => setSemanticMode(e.target.checked)}
              className="accent-zinc-900"
            />
            <Sparkles className="h-3.5 w-3.5" />
            AI-поиск (pgvector)
          </label>
          <button
            type="submit"
            className="rounded-xl bg-zinc-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-zinc-800"
          >
            Найти
          </button>
          {submittedQuery && (
            <button
              type="button"
              onClick={() => {
                setSearchInput("");
                setSubmittedQuery("");
              }}
              className="rounded-xl border border-zinc-200 px-4 py-2.5 text-sm text-zinc-600 hover:bg-zinc-100"
            >
              Сбросить
            </button>
          )}
        </form>

        {!isShowingSemantic && (
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4">
            <select
              value={categorySlug}
              onChange={(e) => setCategorySlug(e.target.value)}
              className="rounded-xl border border-zinc-200 px-3 py-2 text-sm"
            >
              <option value="">Все категории</option>
              {categoriesQuery.data?.map((cat) => (
                <option key={cat.id} value={cat.slug}>
                  {cat.full_path}
                </option>
              ))}
            </select>
            <input
              type="number"
              min="0"
              placeholder="Цена от"
              value={priceMin}
              onChange={(e) => setPriceMin(e.target.value)}
              className="rounded-xl border border-zinc-200 px-3 py-2 text-sm"
            />
            <input
              type="number"
              min="0"
              placeholder="Цена до"
              value={priceMax}
              onChange={(e) => setPriceMax(e.target.value)}
              className="rounded-xl border border-zinc-200 px-3 py-2 text-sm"
            />
            <select
              value={ordering}
              onChange={(e) => setOrdering(e.target.value)}
              className="rounded-xl border border-zinc-200 px-3 py-2 text-sm"
            >
              <option value="-created_at">Сначала новые</option>
              <option value="min_price">Сначала дешевле</option>
              <option value="-min_price">Сначала дороже</option>
              <option value="-avg_rating">По рейтингу</option>
            </select>
          </div>
        )}

        {isShowingSemantic && semanticQuery.data && (
          <div className="mt-3 text-xs text-zinc-500">
            Найдено: <strong>{semanticQuery.data.count}</strong> · режим:{" "}
            <code className="rounded bg-zinc-100 px-1.5 py-0.5">{semanticQuery.data.mode}</code>
          </div>
        )}
      </section>

      <section>
        <h1 className="mb-4 text-xl font-bold">
          {isShowingSemantic ? `Результаты по смыслу: «${submittedQuery}»` : "Каталог товаров"}
        </h1>
        {isLoading ? (
          <p className="text-sm text-zinc-500">Загрузка каталога...</p>
        ) : products.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-zinc-300 p-10 text-center text-sm text-zinc-500">
            Товары не найдены.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {products.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </section>

      {user && !submittedQuery && (recommendedQuery.data?.results.length ?? 0) > 0 && (
        <section>
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-bold">Рекомендуем для вас</h2>
            <span className="text-xs text-zinc-500">режим: {recommendedQuery.data?.mode}</span>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {recommendedQuery.data?.results.slice(0, 4).map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}