"use client";

import { useCallback, useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { parseProductQuery, productQueryString } from "@aeroparthub/api-client";
import type { ProductQuery } from "@aeroparthub/types";

/**
 * Catalogue state lives in the URL, using the backend's own query parameter names, so every filter combination is shareable and
 * survives refresh/back. Updates replace the history entry. Paging is by cursor and is not part of the URL.
 */
export function useCatalogParams() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const raw = searchParams.toString();
  const query = useMemo(() => parseProductQuery(new URLSearchParams(raw)), [raw]);

  const set = useCallback((next: ProductQuery) => router.replace(`${pathname}${productQueryString(next)}`, { scroll: false }), [router, pathname]);
  const update = useCallback((patch: Partial<ProductQuery>) => set({ ...query, ...patch }), [query, set]);
  return { query, update, set };
}
