"use client";

import { Heart, Plus, Star } from "lucide-react";
import type { ProductCard as Card } from "@aeroparthub/types";
import { formatPaise } from "@aeroparthub/types";
import { useAddToCart as useAddToCartMutation } from "@aeroparthub/data";
import { useUiStore, useSavedProductsStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { useNav } from "@/hooks/useNav";
import { ProductVisual } from "./ProductVisual";
import { Status } from "./ui";

const AVAILABILITY_LABEL: Record<string, string> = { in_stock: "In stock", low_stock: "Low stock", out_of_stock: "Out of stock", pre_order: "Pre-order" };
export const availabilityLabel = (state: string) => AVAILABILITY_LABEL[state] ?? state;

/** Add to the server cart + toast, shared by every card/button that adds a product. */
export function useAddToCart() {
  const add = useAddToCartMutation();
  const showToast = useUiStore((s) => s.showToast);
  return (product: Pick<Card, "id">, quantity = 1) =>
    add.mutate({ productId: product.id, quantity }, {
      onSuccess: () => showToast("Boom! Added to your cart."),
      onError: (error) => showToast(errorMessage(error)),
    });
}

export function useToggleWishlist() {
  const toggle = useSavedProductsStore((s) => s.toggle);
  const showToast = useUiStore((s) => s.showToast);
  return (product: Card) => showToast(toggle(product) ? "Saved to your wishlist." : "Removed from your wishlist.");
}

type ProductCardProps = { product: Card; badge?: string; showCatalogueDetails?: boolean };

export function ProductCard({ product, badge, showCatalogueDetails = false }: ProductCardProps) {
  const nav = useNav();
  const addToCart = useAddToCart();
  const toggleWishlist = useToggleWishlist();
  const saved = useSavedProductsStore((s) => s.items.some((p) => p.id === product.id));
  const { price, availability } = product;

  return (
    <article className="za-product-card">
      <button className="za-product-click" onClick={() => nav.product(product.slug)} aria-label={`View ${product.name}`}>
        <ProductVisual product={product} />
        <span className="za-card-badge">{badge ?? product.badges[0] ?? ""}</span>
      </button>
      <div className="za-product-copy">
        <small>{product.category.name} · {product.brand.name}</small>
        <h3>{product.name}</h3>
        <div className="za-rating"><Star size={12} /><strong>{product.rating.average}</strong><span>({product.rating.count})</span></div>
        {showCatalogueDetails && (
          <div className="za-catalog-card-details">
            <small className="za-catalog-sku">Model / SKU: {product.sku}</small>
            <div className="za-catalog-card-specs">
              {product.specHighlights.slice(0, 3).map((s) => <span key={s.key}><b>{s.label}:</b> {s.value}{s.unit ? ` ${s.unit}` : ""}</span>)}
            </div>
            <div className="za-catalog-stock">
              <Status>{availabilityLabel(availability.state)}</Status>
              <small>{availability.available > 0 ? `${availability.available} available` : availability.state === "pre_order" ? "Available to pre-order" : "Currently unavailable"}</small>
            </div>
          </div>
        )}
        <div className="za-product-foot">
          <div>
            <strong>{formatPaise(price.sellingPaise)}</strong>
            {price.mrpPaise && price.mrpPaise > price.sellingPaise && <small>Was {formatPaise(price.mrpPaise)} · {price.discountPercent}% off</small>}
          </div>
          <button className="za-mini-button" onClick={() => addToCart(product)} aria-label={`Add ${product.name} to cart`}><Plus size={14} /> Add</button>
        </div>
      </div>
      <button
        className={`za-heart${saved ? " saved" : ""}`}
        onClick={() => toggleWishlist(product)}
        aria-label={`${saved ? "Remove" : "Add"} ${product.name} ${saved ? "from" : "to"} wishlist`}
      >
        <Heart size={15} fill={saved ? "currentColor" : "none"} />
      </button>
    </article>
  );
}
