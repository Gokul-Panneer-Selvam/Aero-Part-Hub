"use client";

import { Fragment, useMemo, useState } from "react";
import { ChevronRight, Search, ShieldCheck, SlidersHorizontal, X } from "lucide-react";
import type { ProductSortKey } from "@aeroparthub/types";
import { formatPaise } from "@aeroparthub/types";
import { useProductList } from "@aeroparthub/data";
import { errorMessage } from "@aeroparthub/utils";
import { LoadingBlock, PageButton } from "@/components/common/ui";
import { ProductCard } from "@/components/common/ProductCard";
import { useCatalogParams } from "@/hooks/useCatalogParams";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";
import { FilterPanel } from "./FilterPanel";

const SORTS: { value: ProductSortKey; label: string }[] = [
  { value: "relevance", label: "Relevance" },
  { value: "popularity", label: "Popularity – High to Low" },
  { value: "newest", label: "Newest First" },
  { value: "price_asc", label: "Price – Low to High" },
  { value: "price_desc", label: "Price – High to Low" },
  { value: "rating", label: "Top rated" },
];

export function CatalogPage() {
  const nav = useNav();
  const { query, update, set } = useCatalogParams();
  const list = useProductList(query);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({ category: true, brand: true, price: true, availability: true });

  const pages = list.data?.pages ?? [];
  const products = useMemo(() => pages.flatMap((p) => p.items), [pages]);
  const first = pages[0];
  const facets = first?.facets;
  const total = first?.pagination?.total ?? products.length;

  const activeFilterCount =
    (query.category ? 1 : 0) + (query.subcategory ? 1 : 0) + (query.brand?.length ?? 0) + (query.availability?.length ?? 0) +
    (query.minPricePaise !== undefined ? 1 : 0) + (query.maxPricePaise !== undefined ? 1 : 0) +
    Object.values(query.spec ?? {}).reduce((n, v) => n + v.length, 0) + Object.keys(query.specRange ?? {}).length + (query.deal ? 1 : 0);
  const chipCount = activeFilterCount + (query.q ? 1 : 0);
  const categoryName = facets?.categories.find((c) => c.slug === query.category)?.value ?? query.category;
  const title = query.q ? `Search results for “${query.q}”` : query.deal ? "Deals" : categoryName ?? "All gear";

  const selectCategory = (slug: string) => update({ category: slug, subcategory: undefined, spec: {}, specRange: {} });
  const clearAll = () => set({ q: query.q, sort: query.sort });

  const panel = (instance: "desktop" | "mobile") => (
    <FilterPanel
      instance={instance} query={query} facets={facets} activeFilterCount={activeFilterCount} openGroups={openGroups} setOpenGroups={setOpenGroups}
      onChange={update} onSelectCategory={selectCategory} onClear={clearAll}
    />
  );

  return (
    <>
      <nav className="za-search-breadcrumb" aria-label="Breadcrumb">
        <button type="button" onClick={() => nav.go(routes.home)}>Home</button>
        <ChevronRight size={12} /><span>{title}</span>
      </nav>

      <div className="za-search-heading-row">
        <div className="za-search-page-heading">
          <h1>{title}</h1>
          <p>{list.isLoading ? "Loading…" : `${total}${first?.pagination?.totalIsEstimate ? "+" : ""} ${total === 1 ? "product" : "products"} found`}</p>
        </div>
        <div className="za-search-sort-row">
          <button type="button" className="za-open-filters" onClick={() => setDrawerOpen(true)}>
            <SlidersHorizontal size={14} /> Filters{activeFilterCount > 0 && <span>{activeFilterCount}</span>}
          </button>
          <label className="za-sort-control">
            <span>Sort by</span>
            <select className="za-sort" aria-label="Sort products" value={query.sort ?? "relevance"} onChange={(e) => update({ sort: e.target.value as ProductSortKey })}>
              {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </label>
        </div>
      </div>

      <div className="za-catalog-layout">
        <aside className="za-filter-sidebar">{panel("desktop")}</aside>
        <section className="za-catalog-results" aria-label="Product search results">
          {chipCount > 0 && (
            <div className="za-active-filter-chips" aria-label="Active filters">
              {query.category && <button type="button" onClick={() => update({ category: undefined, subcategory: undefined, spec: {}, specRange: {} })}>{categoryName}<X size={12} /></button>}
              {query.q && <button type="button" onClick={() => update({ q: undefined })}>Search: {query.q}<X size={12} /></button>}
              {query.brand?.map((id) => <button type="button" key={id} onClick={() => update({ brand: query.brand?.filter((b) => b !== id) })}>{facets?.brands.find((b) => b.id === id)?.name ?? id}<X size={12} /></button>)}
              {query.availability?.map((a) => <button type="button" key={a} onClick={() => update({ availability: query.availability?.filter((v) => v !== a) })}>{a.replace("_", " ")}<X size={12} /></button>)}
              {query.minPricePaise !== undefined && <button type="button" onClick={() => update({ minPricePaise: undefined })}>From {formatPaise(query.minPricePaise)}<X size={12} /></button>}
              {query.maxPricePaise !== undefined && <button type="button" onClick={() => update({ maxPricePaise: undefined })}>Up to {formatPaise(query.maxPricePaise)}<X size={12} /></button>}
              {Object.entries(query.spec ?? {}).flatMap(([key, values]) => values.map((value) => (
                <button type="button" key={`${key}-${value}`} onClick={() => update({ spec: { ...query.spec, [key]: values.filter((v) => v !== value) } })}>{key}: {value}<X size={12} /></button>
              )))}
              {Object.entries(query.specRange ?? {}).map(([key, range]) => (
                <button type="button" key={key} onClick={() => { const next = { ...query.specRange }; delete next[key]; update({ specRange: next }); }}>{key}: {range}<X size={12} /></button>
              ))}
              <button type="button" className="za-clear-all-inline" onClick={clearAll}>Clear All</button>
            </div>
          )}

          {list.isLoading ? <LoadingBlock label="Loading products…" /> : list.error ? (
            <div className="za-empty za-catalog-empty"><strong>We could not load products.</strong>{errorMessage(list.error)}<PageButton onClick={() => list.refetch()}>Try again</PageButton></div>
          ) : (
            <div className="za-product-grid za-catalog-product-grid">
              {products.length ? products.map((product) => <ProductCard key={product.id} product={product} showCatalogueDetails />) : (
                <div className="za-empty za-catalog-empty">
                  <Search size={24} /><strong>No products match these filters.</strong>
                  Try clearing one or more filters, or search by a model, brand, or specification.
                  {first?.noResults?.suggestedProducts.length ? <span>Popular right now: {first.noResults.suggestedProducts.slice(0, 3).map((p) => p.name).join(", ")}</span> : null}
                  <PageButton onClick={() => nav.explore()}>Clear filters and search</PageButton>
                </div>
              )}
            </div>
          )}

          <div className="za-table-note"><ShieldCheck size={14} /> Product specs, stock status, and prices are shown from the available catalogue data.</div>

          {!!products.length && (
            <nav className="za-search-pagination" aria-label="Search result pages">
              <div className="za-search-pagination-count"><strong>{products.length}</strong><span>of {total} products shown</span></div>
              {list.hasNextPage && (
                <div className="za-search-pagination-controls">
                  <button type="button" disabled={list.isFetchingNextPage} onClick={() => list.fetchNextPage()}><span>{list.isFetchingNextPage ? "Loading…" : "Load more"}</span></button>
                </div>
              )}
            </nav>
          )}
        </section>
      </div>

      {drawerOpen && (
        <div className="za-filter-drawer-backdrop" role="presentation" onClick={() => setDrawerOpen(false)}>
          <aside className="za-filter-drawer" role="dialog" aria-modal="true" aria-label="Product filters" onClick={(e) => e.stopPropagation()}>
            <div className="za-filter-drawer-head">
              <strong>Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ""}</strong>
              <button type="button" aria-label="Close filters" onClick={() => setDrawerOpen(false)}><X size={18} /></button>
            </div>
            {panel("mobile")}
            <div className="za-filter-drawer-actions">
              <button type="button" onClick={clearAll}>Clear All</button>
              <PageButton primary onClick={() => setDrawerOpen(false)}>Show {total} results</PageButton>
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
