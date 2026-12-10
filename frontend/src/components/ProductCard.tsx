import { useState } from "react";
import { Link } from "react-router-dom";
import { ImageOff, Star } from "lucide-react";

import type { Product, SemanticProduct } from "../api/schema";

interface ProductCardProps {
  product: Product | SemanticProduct;
}

export function ProductCard({ product }: ProductCardProps) {
  const similarity = "similarity" in product ? product.similarity : null;
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  const showImage = Boolean(product.image_url) && failedUrl !== product.image_url;

  return (
    <Link
      to={`/products/${product.slug}`}
      className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-zinc-200 bg-white transition hover:border-zinc-400 hover:shadow-sm"
    >
      <div>
        <div className="relative aspect-[4/3] w-full overflow-hidden bg-zinc-100">
          {showImage ? (
            <img
              src={product.image_url}
              alt={product.name}
              loading="lazy"
              onError={() => setFailedUrl(product.image_url)}
              className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
            />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center gap-1.5 text-zinc-400">
              <ImageOff className="h-7 w-7" />
              <span className="text-xs">Нет фото</span>
            </div>
          )}

          {similarity !== null && similarity !== undefined && (
            <span className="absolute right-3 top-3 rounded-full bg-zinc-900/90 px-2.5 py-0.5 text-[11px] font-medium text-white backdrop-blur-sm">
              {Math.round(similarity * 100)}% совп.
            </span>
          )}
        </div>

        <div className="p-5 pb-0">
          <div className="text-xs text-zinc-500">
            <span className="truncate">{product.category.name}</span>
          </div>

          <h3 className="mt-1.5 text-base font-semibold text-zinc-900 group-hover:underline">
            {product.name}
          </h3>
          <p className="mt-1 line-clamp-2 text-xs text-zinc-600">{product.description}</p>
        </div>
      </div>

      <div className="p-5 pt-4">
        <div className="border-t border-zinc-100 pt-3">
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
      </div>
    </Link>
  );
}