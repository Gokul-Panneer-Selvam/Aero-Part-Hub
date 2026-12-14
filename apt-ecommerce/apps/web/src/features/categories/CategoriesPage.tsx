"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, ChevronLeft, ChevronRight, Layers3 } from "lucide-react";
import { useNavigation } from "@aeroparthub/data";
import { PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

const PAGE_SIZE = 10;

export function CategoriesPage() {
  const nav = useNav();
  const { data: navigation = [] } = useNavigation();
  const categorySections = navigation.map((n) => ({
    name: n.name, slug: n.slug, image: n.image?.url ?? "", description: `Browse ${n.name.toLowerCase()} by type and use.`,
    items: n.subcategories.map((s) => ({ key: s.slug, subcategory: s.slug, group: s.group, label: s.label })),
  }));
  const [page, setPage] = useState(1);
  const [carousel, setCarousel] = useState<Record<string, { left: boolean; right: boolean }>>({});
  const contentRef = useRef<HTMLDivElement | null>(null);
  const pendingScroll = useRef(false);

  const pageCount = Math.max(1, Math.ceil(categorySections.length / PAGE_SIZE));
  const visible = categorySections.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  useEffect(() => setPage((p) => Math.min(p, pageCount)), [pageCount]);
  useEffect(() => {
    if (!pendingScroll.current) return;
    pendingScroll.current = false;
    contentRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [page]);

  // Track which carousels can scroll so arrows only show when useful.
  useEffect(() => {
    const tracks = [...document.querySelectorAll<HTMLElement>(".za-category-carousel")];
    const update = () => {
      const next = Object.fromEntries(tracks.map((t) => [t.id, { left: t.scrollLeft > 2, right: t.scrollLeft + t.clientWidth < t.scrollWidth - 2 }]));
      setCarousel((current) => {
        const keys = Object.keys(next);
        return keys.length === Object.keys(current).length && keys.every((k) => current[k]?.left === next[k].left && current[k]?.right === next[k].right) ? current : next;
      });
    };
    update();
    tracks.forEach((t) => t.addEventListener("scroll", update, { passive: true }));
    window.addEventListener("resize", update);
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    tracks.forEach((t) => observer?.observe(t));
    return () => {
      tracks.forEach((t) => t.removeEventListener("scroll", update));
      window.removeEventListener("resize", update);
      observer?.disconnect();
    };
  }, [page, categorySections]);

  const changePage = (next: number) => {
    if (next < 1 || next > pageCount || next === page) return;
    pendingScroll.current = true;
    setPage(next);
  };

  return (
    <>
      <nav className="za-search-breadcrumb" aria-label="Breadcrumb"><button type="button" onClick={() => nav.go(routes.home)}>Home</button><ChevronRight size={12} /><span>Categories</span></nav>
      <header className="za-category-overview-heading">
        <div className="za-eyebrow">Shop the right part, faster</div>
        <h1>Explore Categories</h1>
        <p>Browse by product family, platform and use-case.</p>
      </header>
      <div className="za-category-content" ref={contentRef}>
        {categorySections.length ? (
          <div className="za-category-section-list">
            {visible.map((section, index) => {
              const trackId = `za-category-track-${page}-${index}`;
              const number = (page - 1) * PAGE_SIZE + index + 1;
              const state = carousel[trackId];
                            return (
                <section className="za-category-section" key={section.name} aria-labelledby={`za-category-title-${number}`}>
                  <div className="za-category-feature">
                    <div className="za-category-feature-art">
                      <img src={section.image} alt={`${section.name} product selection`} loading="eager" />
                      <span>{String(number).padStart(2, "0")}</span>
                    </div>
                    <div className="za-category-feature-copy">
                      <span className="za-category-feature-kicker">Category {String(number).padStart(2, "0")}</span>
                      <h2 id={`za-category-title-${number}`}>{section.name}</h2>
                      <p>{section.description}</p>
                      <span className="za-category-feature-meta">{section.items.length} subcategories</span>
                      <button className="za-category-view-products" onClick={() => nav.category(section.slug)}>View All Products <ArrowRight size={13} /></button>
                    </div>
                  </div>
                  <div className={`za-category-carousel-wrap${state?.left || state?.right ? " has-scroll" : ""}`}>
                    <div className="za-category-carousel-heading"><strong>{"Subcategories & use-cases"}</strong><span>Scroll to explore</span></div>
                    {state?.left && <button type="button" className="za-category-carousel-arrow left" aria-label={`Scroll ${section.name} subcategories left`} onClick={() => document.getElementById(trackId)?.scrollBy({ left: -260, behavior: "smooth" })}><ChevronLeft size={15} /></button>}
                    <div className={`za-category-carousel${section.items.length <= 2 ? ` za-category-carousel-sparse-${section.items.length}` : ""}`} id={trackId} aria-label={`${section.name} subcategories and products`}>
                      {section.items.map((item) => (
                        <button type="button" className="za-category-carousel-card" key={item.key} onClick={() => nav.category(section.slug, item.subcategory)}>
                          <span className="za-category-carousel-image is-subcategory"><Layers3 size={17} /></span>
                          <span className="za-category-carousel-group">{item.group}</span>
                          <span className="za-category-carousel-label">{item.label}</span>
                        </button>
                      ))}
                    </div>
                    {state?.right && <button type="button" className="za-category-carousel-arrow right" aria-label={`Scroll ${section.name} subcategories right`} onClick={() => document.getElementById(trackId)?.scrollBy({ left: 260, behavior: "smooth" })}><ChevronRight size={15} /></button>}
                  </div>
                </section>
              );
            })}
          </div>
        ) : (
          <div className="za-category-empty">
            <Layers3 size={22} /><strong>No categories to show yet</strong><span>Categories will appear here when products are added to the catalogue.</span>
            <PageButton primary onClick={() => nav.go(routes.home)}>Return to shop</PageButton>
          </div>
        )}
        {pageCount > 1 && (
          <nav className="za-category-pagination" aria-label="Category pages">
            <button type="button" className="za-category-page-direction" disabled={page === 1} onClick={() => changePage(page - 1)}><ChevronLeft size={14} />Previous</button>
            <div className="za-category-page-numbers">
              {Array.from({ length: pageCount }, (_, i) => i + 1).map((n) => (
                <button type="button" key={n} aria-label={`Page ${n}`} aria-current={page === n ? "page" : undefined} className={page === n ? "active" : ""} onClick={() => changePage(n)}>{n}</button>
              ))}
            </div>
            <button type="button" className="za-category-page-direction" disabled={page === pageCount} onClick={() => changePage(page + 1)}>Next<ChevronRight size={14} /></button>
            <span className="za-category-page-status" aria-live="polite">Page {page} of {pageCount}</span>
          </nav>
        )}
      </div>
    </>
  );
}
