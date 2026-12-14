"use client";

import { useEffect, useRef, useState, type WheelEvent } from "react";
import { usePathname } from "next/navigation";
import { ArrowRight, ChevronDown, ChevronLeft, ChevronRight, Home } from "lucide-react";
import { useNavigation } from "@aeroparthub/data";
import { useScrollEdges } from "@/hooks/useMeasuredScroll";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

export function CategoryNav() {
  const nav = useNav();
  const pathname = usePathname();
  const { data: navigationItems = [] } = useNavigation();
  const navRef = useRef<HTMLElement | null>(null);
  const [active, setActive] = useState<string | null>(null);
  const [menuLeft, setMenuLeft] = useState(12);
  const edges = useScrollEdges(navRef, [navigationItems.length, pathname]);

  // Close the mega menu on route change and on outside click.
  useEffect(() => setActive(null), [pathname]);
  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (event.target instanceof Element && !event.target.closest(".za-store-navigation-shell")) setActive(null);
    };
    document.addEventListener("click", close, true);
    return () => document.removeEventListener("click", close, true);
  }, []);

  const openMenu = (name: string, target: HTMLElement) => {
    const shell = target.closest<HTMLElement>(".za-store-navigation-shell");
    if (!shell) return;
    const shellRect = shell.getBoundingClientRect();
    const triggerRect = target.getBoundingClientRect();
    const menuWidth = Math.min(480, Math.max(240, shellRect.width - 24));
    setMenuLeft(Math.max(12, Math.min(triggerRect.left - shellRect.left, shellRect.width - menuWidth - 12)));
    setActive(name);
  };
  const toggleMenu = (name: string, target: HTMLElement) => (active === name ? setActive(null) : openMenu(name, target));
  const scrollNav = (direction: -1 | 1) => {
    const el = navRef.current;
    if (el) el.scrollBy({ left: direction * Math.min(el.clientWidth * 0.7, 360), behavior: "smooth" });
  };
  const onWheel = (event: WheelEvent<HTMLElement>) => {
    const el = event.currentTarget;
    if (el.scrollWidth > el.clientWidth + 2 && Math.abs(event.deltaY) > Math.abs(event.deltaX)) el.scrollLeft += event.deltaY;
  };

  const activeItem = navigationItems.find((item) => item.name === active);
  const isMobileNav = () => window.matchMedia("(max-width: 850px)").matches;

  return (
    <div
      className="za-store-navigation-shell"
      onMouseLeave={() => setActive(null)}
      onKeyDown={(event) => { if (event.key === "Escape") setActive(null); }}
      onBlurCapture={(event) => {
        if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setActive(null);
      }}
    >
      <div className="za-category-scroll-container">
        {edges.left && <button type="button" className="za-category-nav-scroll-button left" aria-label="Scroll categories left" onClick={() => scrollNav(-1)}><ChevronLeft size={14} /></button>}
        <nav ref={navRef} className="za-store-category-nav" aria-label="Shop categories" onWheel={onWheel}>
          <button type="button" className={`za-nav-home${pathname === "/" ? " active" : ""}`} aria-label="Go to shop home" title="Home" onClick={() => { setActive(null); nav.go(routes.home); }}><Home size={16} /></button>
          {navigationItems.map((item) => {
            return (
              <div
                className={`za-nav-category${active === item.name ? " active" : ""}`}
                key={item.slug}
                onMouseEnter={(event) => { if (!isMobileNav()) openMenu(item.name, event.currentTarget.querySelector("button") ?? event.currentTarget); }}
              >
                <button
                  className="za-nav-category-link"
                  onFocus={(event) => { if (!isMobileNav()) openMenu(item.name, event.currentTarget); }}
                  onClick={() => nav.category(item.slug)}
                >
                  {item.image && <img className="za-header-category-image" src={item.image.url} alt="" />}{item.name}
                </button>
                <button type="button" className="za-nav-category-toggle" aria-label={`Show ${item.name} subcategories`} aria-haspopup="true" aria-expanded={active === item.name} onClick={(event) => toggleMenu(item.name, event.currentTarget)}><ChevronDown size={11} /></button>
              </div>
            );
          })}
          <button className="za-store-static-link" onClick={() => nav.go(routes.quotes)}>Business</button>
          <button className="za-store-static-link" onClick={() => nav.go(routes.support)}>Support</button>
        </nav>
        {edges.right && <button type="button" className="za-category-nav-scroll-button right" aria-label="Scroll categories right" onClick={() => scrollNav(1)}><ChevronRight size={14} /></button>}
      </div>
      {activeItem && (
        <div className="za-category-mega-menu" style={{ left: menuLeft }} role="region" aria-label={`${activeItem.name} subcategories`}>
          <div className="za-category-menu-heading"><strong>{activeItem.name}</strong><span>Subcategories</span></div>
          {activeItem.subcategories.length
            ? activeItem.subcategories.map((child) => (
              <button className="za-category-menu-child" key={child.slug} onClick={() => nav.category(activeItem.slug, child.slug)}>{child.label}<ArrowRight size={12} /></button>
            ))
            : <p className="za-category-menu-empty">No subcategories are listed for this category yet.</p>}
        </div>
      )}
    </div>
  );
}
