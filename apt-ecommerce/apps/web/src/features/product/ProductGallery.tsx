"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight, Heart, Maximize2, X } from "lucide-react";
import type { ProductCard, ProductDetail } from "@aeroparthub/types";
import { useSavedProductsStore } from "@aeroparthub/store";
import { useToggleWishlist } from "@/components/common/ProductCard";

export function ProductGallery({ product }: { product: ProductDetail }) {
  const images = product.images.length ? product.images : [product.primaryImage];
  const [selected, setSelected] = useState(0);
  const [zoom, setZoom] = useState({ x: 50, y: 50 });
  const [fullscreen, setFullscreen] = useState(false);
  const saved = useSavedProductsStore((s) => s.items.some((p) => p.id === product.id));
  const toggleWishlist = useToggleWishlist();
  const current = images[selected] ?? images[0];
  const card = product as unknown as ProductCard;

  return (
    <>
      <section className="za-product-gallery">
        <div className="za-product-gallery-layout">
          <div className="za-gallery-thumbs" aria-label="Product image gallery">
            {images.map((image, i) => (
              <button key={image.id} className={selected === i ? "selected" : ""} aria-label={`Show product image ${i + 1}`} onClick={() => setSelected(i)}>
                <img className="za-gallery-thumb-image" src={image.url} alt="" />
              </button>
            ))}
          </div>
          <div
            className="za-product-large" tabIndex={0} aria-label={`Product image for ${product.name}`}
            onMouseMove={(event) => {
              const b = event.currentTarget.getBoundingClientRect();
              setZoom({ x: Math.max(0, Math.min(100, ((event.clientX - b.left) / b.width) * 100)), y: Math.max(0, Math.min(100, ((event.clientY - b.top) / b.height) * 100)) });
            }}
          >
            <img className="za-detail-product-photo" src={current.url} alt={current.alt || product.name} />
            <button className="za-gallery-wishlist" aria-label={saved ? "Remove from wishlist" : "Add to wishlist"} onClick={() => toggleWishlist(card)}><Heart size={17} fill={saved ? "currentColor" : "none"} /></button>
            <button className="za-gallery-expand" aria-label="View image full screen" onClick={() => setFullscreen(true)}><Maximize2 size={16} /></button>
            <div className="za-image-zoom-popup" aria-hidden="true">
              <div className="za-image-zoom-content" style={{ left: `${50 - zoom.x * 2}%`, top: `${50 - zoom.y * 2}%` }}><img className="za-detail-product-photo" src={current.url} alt="" /></div>
            </div>
          </div>
        </div>
      </section>

      {fullscreen && (
        <div className="za-gallery-lightbox" role="dialog" aria-modal="true" aria-label={`${product.name} image viewer`} tabIndex={-1} ref={(el) => el?.focus()}
          onClick={() => setFullscreen(false)} onKeyDown={(e) => { if (e.key === "Escape") setFullscreen(false); }}>
          <button className="za-gallery-lightbox-close" aria-label="Close image viewer" onClick={() => setFullscreen(false)}><X size={21} /></button>
          <button className="za-gallery-lightbox-prev" aria-label="Previous product image" onClick={(e) => { e.stopPropagation(); setSelected((i) => (i + images.length - 1) % images.length); }}><ChevronLeft size={22} /></button>
          <img className="za-gallery-lightbox-image" src={current.url} alt={current.alt || product.name} onClick={(e) => e.stopPropagation()} />
          <button className="za-gallery-lightbox-next" aria-label="Next product image" onClick={(e) => { e.stopPropagation(); setSelected((i) => (i + 1) % images.length); }}><ChevronRight size={22} /></button>
        </div>
      )}
    </>
  );
}
