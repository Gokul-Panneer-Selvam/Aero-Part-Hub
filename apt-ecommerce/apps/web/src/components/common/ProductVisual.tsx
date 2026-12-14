import type { ProductCard } from "@aeroparthub/types";

/** The product photo (served from the CDN by the backend) with its brand and SKU. */
export function ProductVisual({ product, large = false }: { product: Pick<ProductCard, "name" | "sku" | "brand" | "primaryImage">; large?: boolean }) {
  return (
    <div className={`za-product-visual${large ? " large" : ""}`}>
      <img className="za-store-product-photo" src={product.primaryImage.url} alt={product.primaryImage.alt || product.name} loading={large ? "eager" : "lazy"} />
      <span>{product.brand.name} · {product.sku}</span>
    </div>
  );
}
