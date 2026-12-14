"use client";

import { useRouter } from "next/navigation";
import { useMemo } from "react";
import type { ProductQuery } from "@aeroparthub/types";
import { catalogHref, routes } from "@/lib/routes";

/** Imperative navigation helpers. */
export function useNav() {
  const router = useRouter();
  return useMemo(
    () => ({
      router,
      go: (path: string) => router.push(path),
      /** Open the catalogue with these filters (category / subcategory are slugs). */
      explore: (query: ProductQuery = {}) => router.push(catalogHref(query)),
      category: (slug: string, subcategory?: string) => router.push(catalogHref({ category: slug, subcategory })),
      product: (slugOrId: string) => router.push(routes.product(slugOrId)),
    }),
    [router],
  );
}
