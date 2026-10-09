import { Link } from "react-router-dom";
import { Star } from "lucide-react";

import type { Product, SemanticProduct } from "../api/schema";

interface ProductCardProps {
  product: Product | SemanticProduct;
}

export function ProductCard({ product }: ProductCardProps) {
  const similarity = "similarity" in product ? product.similarity : null;

  return (
    <Link
      to={`/products/${product.slug}`}
      className="group flex flex-col justify-between rounded-2xl border border-zinc-200 bg-white p-5 transition hover:border-zinc-400 hover:shadow-sm"
    >
      <div>
        <div className="flex items-center justify-between gap-2 text-xs text-zinc-500">
          <span className="truncate">{product.category.name}</span>
          {similarity !== null && similarity !== undefined && (
            <span className="rounded-full bg-zinc-900 px-2 py-0.5 text-[11px] font-medium text-white">
              {Math.round(similarity * 100)}% совп.
            </span>
          )}
        </div>

        <h3 className="mt-2 text-base font-semibold text-zinc-900 group-hover:underline">
          {product.name}
        </h3>
        <p className="mt-1 line-clamp-2 text-xs text-zinc-600">{product.description}</p>
      </div>

      <div className="mt-4 border-t border-zinc-100 pt-3">
        <div className="flex items-baseline justify-between">
          <span className="text-lg font-bold text-zinc-900">
            {product.min_price ? `от ${Number(product.min_price).toLocaleString("ru-RU")} ₽` : "Нет SKU"}
          </span>
          <span className="flex items-center gap-1 text-xs text-zinc-600">
            <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            {product.avg_rating.toFixed(1)} ({product.reviews_count})
          </span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-xs text-zinc-500">
          <span>{product.vendor.name}</span>
          <span>{product.total_stock > 0 ? `В наличии: ${product.total_stock}` : "Нет в наличии"}</span>
        </div>
      </div>
    </Link>
  );
}