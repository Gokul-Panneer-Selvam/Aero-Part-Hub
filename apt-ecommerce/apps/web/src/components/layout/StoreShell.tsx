"use client";

import { useLayoutEffect, useRef, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Check } from "lucide-react";
import { useUiStore } from "@aeroparthub/store";
import { FloatingAssistant } from "@/features/assistant/FloatingAssistant";
import { CategoryNav } from "./CategoryNav";
import { StoreFooter } from "./StoreFooter";
import { StoreHeader, StoreUtilityBar } from "./StoreHeader";

const STICKY_VARS = ["--za-search-announcement-height", "--za-search-header-height", "--za-search-nav-height", "--za-search-sticky-top", "--za-search-workspace-height"];

/**
 * The catalog page pins its filter column under the header. The CSS needs the live header height,
 * so measure it (and keep it updated) while on /products.
 */
function useSearchStickyVars(rootRef: React.RefObject<HTMLDivElement | null>, enabled: boolean) {
  useLayoutEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    if (!enabled) {
      STICKY_VARS.forEach((name) => root.style.removeProperty(name));
      return;
    }
    const heightOf = (selector: string) => root.querySelector<HTMLElement>(selector)?.getBoundingClientRect().height ?? 0;
    const measure = () => {
      const announcement = heightOf(".za-store-utility");
      const header = heightOf(".za-topbar");
      const nav = heightOf(".za-store-category-nav");
      const stickyTop = announcement + header + nav + 8;
      const viewport = window.visualViewport?.height ?? window.innerHeight;
      root.style.setProperty("--za-search-announcement-height", `${announcement}px`);
      root.style.setProperty("--za-search-header-height", `${header}px`);
      root.style.setProperty("--za-search-nav-height", `${nav}px`);
      root.style.setProperty("--za-search-sticky-top", `${stickyTop}px`);
      root.style.setProperty("--za-search-workspace-height", `${Math.max(1, Math.floor(viewport - stickyTop))}px`);
    };
    measure();
    const observer = new ResizeObserver(measure);
    [".za-store-utility", ".za-topbar", ".za-store-category-nav"].forEach((selector) => {
      const el = root.querySelector<HTMLElement>(selector);
      if (el) observer.observe(el);
    });
    window.addEventListener("resize", measure);
    window.visualViewport?.addEventListener("resize", measure);
    const late = window.setTimeout(measure, 250); // category nav fills in once products load
    return () => {
      observer.disconnect();
      window.clearTimeout(late);
      window.removeEventListener("resize", measure);
      window.visualViewport?.removeEventListener("resize", measure);
    };
  }, [rootRef, enabled]);
}

export function StoreShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const rootRef = useRef<HTMLDivElement>(null);
  const toast = useUiStore((s) => s.toast);

  const isCatalog = pathname === "/products";
  const isProduct = /^\/products\/[^/]+/.test(pathname);
  useSearchStickyVars(rootRef, isCatalog);

  return (
    <div ref={rootRef} className={`za za-storefront-mode${isProduct ? " za-product-storefront" : ""}${isCatalog ? " za-search-results-page" : ""}`}>
      <StoreUtilityBar />
      <StoreHeader />
      <CategoryNav />
      <div className="za-app-grid za-app-grid-storefront">
        <main className="za-main">
          <div className="za-content">
            {children}
            <StoreFooter />
          </div>
        </main>
      </div>
      <FloatingAssistant />
      {toast && <div className="za-toast" role="status" aria-live="polite"><Check size={15} />{toast}</div>}
    </div>
  );
}
