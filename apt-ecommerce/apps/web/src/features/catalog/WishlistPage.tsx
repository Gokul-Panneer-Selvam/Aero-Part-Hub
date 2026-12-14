"use client";

import { ArrowRight, Heart } from "lucide-react";
import { useSavedProductsStore } from "@aeroparthub/store";
import { Heading, PageButton } from "@/components/common/ui";
import { ProductCard } from "@/components/common/ProductCard";
import { useNav } from "@/hooks/useNav";

export function WishlistPage() {
  const nav = useNav();
  const saved = useSavedProductsStore((s) => s.items);

  return (
    <>
      <Heading title="Your wishlist" subtitle="The gear you’ve saved for a future build." />
      {saved.length ? (
        <div className="za-product-grid">{saved.map((product) => <ProductCard key={product.id} product={product} />)}</div>
      ) : (
        <div className="za-empty">
          <Heart size={23} /><strong>No saved gear yet.</strong>Keep a useful part close by with the heart button.
          <PageButton primary onClick={() => nav.explore()}>Browse the workshop <ArrowRight size={13} /></PageButton>
        </div>
      )}
    </>
  );
}
