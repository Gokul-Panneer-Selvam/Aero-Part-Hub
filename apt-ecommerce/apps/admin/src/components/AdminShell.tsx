"use client";

import { useEffect, useState, type CSSProperties, type MouseEvent as ReactMouseEvent, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Bell, Building2, ChevronDown, ExternalLink, Headphones, Layers3, LayoutDashboard, LogOut, Menu, Package, Search, Shield, ShieldAlert, Sparkles, TicketPercent, Users, Warehouse, type LucideIcon } from "lucide-react";
import { useAdminStore } from "@aeroparthub/store";
import { adminHomeFor, adminNavGroupsFor, adminSegment, canOpen, type AdminPageId } from "@aeroparthub/utils";
import { STORE_URL } from "@/lib/config";

const GROUP_ICONS: Record<string, LucideIcon> = {
  Storefront: Sparkles, Dashboard: LayoutDashboard, Catalogue: Layers3, Inventory: Warehouse, Orders: Package, Customers: Users,
  B2B: Building2, Marketing: TicketPercent, Support: Headphones, "Staff and settings": Shield,
};

/** "Add product" opens the product form on the Products page. */
const pathFor = (id: AdminPageId) => (id === "add-product" ? "/products?new=1" : `/${adminSegment(id)}`);
const narrow = () => typeof window !== "undefined" && window.innerWidth <= 900;
const pageOf = (pathname: string): AdminPageId => (pathname === "/" ? "dashboard" : (pathname.split("/")[1] as AdminPageId));

/** Auth guard + the role-aware shell (topbar, grouped sidebar). Redirects to /login when there is no staff session. */
export function AdminShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const session = useAdminStore((s) => s.session);
  const signOut = useAdminStore((s) => s.signOut);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(true);
  const [width, setWidth] = useState(260);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});
  const [menuOpen, setMenuOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("apt-admin:shell") ?? "{}");
      if (typeof saved.width === "number") setWidth(saved.width);
      if (saved.groups) setOpenGroups(saved.groups);
      if (narrow()) setOpen(false); else if (typeof saved.open === "boolean") setOpen(saved.open);
    } catch { /* ignore corrupt preference */ }
  }, []);
  useEffect(() => { try { localStorage.setItem("apt-admin:shell", JSON.stringify({ width, open: narrow() ? true : open, groups: openGroups })); } catch { /* storage unavailable */ } }, [width, open, openGroups]);
  useEffect(() => {
    setHydrated(useAdminStore.persist.hasHydrated());
    return useAdminStore.persist.onFinishHydration(() => setHydrated(true));
  }, []);
  useEffect(() => {
    if (!hydrated) return;
    if (!session) router.replace("/login");
  }, [hydrated, session, router]);

  if (!hydrated || !session) return <div className="zep-admin" style={{ display: "grid", placeItems: "center", minHeight: "100dvh" }}><span className="za-subtle">Loading…</span></div>;

  const pageId = pageOf(pathname);
  const allowed = canOpen(session.role, pageId);

  const groups = adminNavGroupsFor(session.role);
  const initials = session.name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  const isActive = (id: AdminPageId) => {
    if (id === "add-product") return false;
    const base = pathFor(id).split("?")[0];
    return pathname === base || (id !== "dashboard" && pathname.startsWith(`${base}/`));
  };
  const matches = query.trim()
    ? groups.flatMap((g) => g.items.map((i) => ({ ...i, group: g.name }))).filter((i) => `${i.label} ${i.group}`.toLowerCase().includes(query.trim().toLowerCase())).slice(0, 6)
    : [];
  const go = (id: AdminPageId) => { setQuery(""); if (narrow()) setOpen(false); router.push(pathFor(id)); };
  const startResize = (event: ReactMouseEvent) => {
    event.preventDefault();
    const move = (e: MouseEvent) => setWidth(Math.min(420, Math.max(220, e.clientX)));
    const up = () => { window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };

  return (
    <div className="zep-admin za-shell">
      <header className="za-topbar">
        <button className="za-toggle" aria-label={open ? "Collapse menu" : "Expand menu"} onClick={() => setOpen(!open)}><Menu size={17} /></button>
        <div className="za-brand-group">
          <Link className="za-brand" href="/" aria-label="AeroPartHub admin home">
            <span className="za-logo">
              <img src="/assets/aeroparthub-logo.png" alt="AeroPartHub" />
            </span>
            <span className="za-store-tagline">Wholesale, unlocked for everyone.</span>
          </Link>
          <div className="za-brand-note"><b>Operations</b>Staff workspace</div>
        </div>
        <div className="za-search" role="search" style={{ position: "relative" }}>
          <Search size={14} />
          <input
            aria-label="Jump to a page" placeholder="Search orders, customers, product SKU…" value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && matches[0]) go(matches[0].id); if (e.key === "Escape") setQuery(""); }}
          />
          <kbd style={{ fontSize: 8, whiteSpace: "nowrap", color: "#91899d" }}>⌘ K</kbd>
          {query.trim() && (
            <div className="za-results">
              {matches.length ? matches.map((m, i) => (
                <Link key={m.id} href={pathFor(m.id)} className={i === 0 ? "is-first" : ""} onClick={() => setQuery("")}>{m.label}<small>{m.group}</small></Link>
              )) : <p>No matching page for your role.</p>}
            </div>
          )}
        </div>
        <div className="za-role-chips"><span className="za-role-chip">{session.role}</span></div>
        <div className="za-top-actions">
          <a className="za-top-link" href={STORE_URL} target="_blank" rel="noopener noreferrer" aria-label="View storefront">
            <ExternalLink size={14} /><span>View store</span>
          </a>
          {canOpen(session.role, "alerts") && (
            <Link className="za-top-icon" href="/alerts" aria-label="Stock alerts" title="View stock alerts">
              <Bell size={16} /><i className="za-dot" />
            </Link>
          )}
          <div style={{ position: "relative" }}>
            <button type="button" className="za-account" aria-label="Account menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((v) => !v)}>
              {initials}
            </button>
            {menuOpen && (
              <div className="za-modal" role="menu" style={{ position: "absolute", right: 0, top: 43, width: 224, padding: 8, zIndex: 80 }}>
                <div style={{ padding: "8px 10px", fontSize: 10 }}>
                  <b>{session.name}</b>
                  <div className="za-subtle" style={{ fontSize: 9 }}>{session.email} · {session.role}</div>
                </div>
                <a className="za-nav-item" style={{ width: "100%", display: "flex", alignItems: "center", gap: 8, textDecoration: "none" }} href={STORE_URL} target="_blank" rel="noopener noreferrer" onClick={() => setMenuOpen(false)}>
                  <ExternalLink size={13} /> Open storefront
                </a>
                <button type="button" className="za-nav-item" style={{ width: "100%", display: "flex", alignItems: "center", gap: 8 }} onClick={() => { setMenuOpen(false); signOut(); router.replace("/login"); }}>
                  <LogOut size={13} /> Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>
      <div className={`za-layout${open ? "" : " is-closed"}${open && narrow() ? " overlay-open" : ""}`} style={{ "--sidebar-width": `${width}px` } as CSSProperties}>
        <aside className="za-sidebar" aria-label="Admin navigation">
          <div className="za-sidebar-inner">
            <div className="za-side-head"><span>Workspace</span><button className="za-toggle" aria-label="Collapse menu" onClick={() => setOpen(false)}><Menu size={14} /></button></div>
            {groups.map((group) => {
              const Icon = GROUP_ICONS[group.name] ?? Shield;
              const active = group.items.some((i) => isActive(i.id));
              const expanded = active || (openGroups[group.name] ?? false);
              return (
                <section className="za-nav-group" key={group.name}>
                  <button className="za-group-toggle" aria-expanded={expanded} onClick={() => !active && setOpenGroups((p) => ({ ...p, [group.name]: !expanded }))}>
                    <span className="za-group-icon"><Icon size={15} /></span><span>{group.name}</span>
                    <ChevronDown size={13} className="za-group-count" style={{ transform: expanded ? "rotate(180deg)" : undefined }} />
                  </button>
                  {expanded && (
                    <div className="za-nav-items">
                      {group.items.map((item) => (
                        <Link key={item.id} href={pathFor(item.id)} className={`za-nav-item${isActive(item.id) ? " active" : ""}`} style={{ display: "flex", alignItems: "center" }} aria-current={isActive(item.id) ? "page" : undefined} onClick={() => narrow() && setOpen(false)}>{item.label}</Link>
                      ))}
                    </div>
                  )}
                </section>
              );
            })}
            <div className="za-side-foot"><span className="za-avatar">{initials}</span><span><b>{session.name}</b><small>{session.role}</small></span></div>
          </div>
          <div className="za-resize" role="separator" aria-label="Resize sidebar" aria-orientation="vertical" tabIndex={0} title="Drag to resize · double-click to reset"
            onMouseDown={startResize} onDoubleClick={() => setWidth(260)}
            onKeyDown={(e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); setWidth((w) => Math.min(420, Math.max(220, w + (e.key === "ArrowRight" ? 12 : -12)))); } }} />
        </aside>
        <div className={`za-overlay${open ? " show" : ""}`} onClick={() => setOpen(false)} />
        <main className="za-main">
          <div className="za-content">
            {allowed ? children : (
              <section className="za-card za-forbidden">
                <div>
                  <ShieldAlert size={34} />
                  <h2>403 · Access restricted for {session.role}</h2>
                  <p>This page is not enabled for your current workspace role. Return to your role’s home workspace.</p>
                  <Link className="za-btn primary" href={pathFor(adminHomeFor(session.role))}>Return to your workspace</Link>
                </div>
              </section>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
