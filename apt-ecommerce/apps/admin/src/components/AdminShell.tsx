"use client";

import { useEffect, useState, type CSSProperties, type MouseEvent as ReactMouseEvent, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Bell, Building2, ChevronDown, Headphones, Layers3, LayoutDashboard, LogOut, Menu, Package, Search, Shield, ShieldCheck, Sparkles, TicketPercent, Users, Warehouse, type LucideIcon } from "lucide-react";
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
  const [hydrated, setHydrated] = useState(() => useAdminStore.persist.hasHydrated());

  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("apt-admin:shell") ?? "{}");
      if (typeof saved.width === "number") setWidth(saved.width);
      if (saved.groups) setOpenGroups(saved.groups);
      if (narrow()) setOpen(false); else if (typeof saved.open === "boolean") setOpen(saved.open);
    } catch { /* ignore corrupt preference */ }
  }, []);
  useEffect(() => { try { localStorage.setItem("apt-admin:shell", JSON.stringify({ width, open: narrow() ? true : open, groups: openGroups })); } catch { /* storage unavailable */ } }, [width, open, openGroups]);
  useEffect(() => useAdminStore.persist.onFinishHydration(() => setHydrated(true)), []);
  useEffect(() => {
    if (!hydrated) return;
    if (!session) router.replace("/login");
    else if (!canOpen(session.role, pageOf(pathname))) router.replace(pathFor(adminHomeFor(session.role)));
  }, [hydrated, session, pathname, router]);

  if (!hydrated || !session) return <div className="za" style={{ display: "grid", placeItems: "center", minHeight: "100dvh" }}><span className="za-subtle">Loading…</span></div>;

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
    <div className="adm">
      <header className="adm-topbar">
        <button className="adm-toggle" aria-label={open ? "Collapse menu" : "Expand menu"} onClick={() => setOpen(!open)}><Menu size={17} /></button>
        <Link className="adm-brand" href="/" aria-label="AeroPartHub admin home">
          <img src="/assets/aeroparthub-logo.png" alt="AeroPartHub" />
          <div className="adm-brand-note"><b>Operations</b>Staff workspace</div>
        </Link>
        <div className="adm-search" role="search">
          <Search size={14} />
          <input
            aria-label="Jump to a page" placeholder="Jump to a page — orders, stock, coupons…" value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && matches[0]) go(matches[0].id); if (e.key === "Escape") setQuery(""); }}
          />
          <kbd>Enter ↵</kbd>
          {query.trim() && (
            <div className="adm-results">
              {matches.length ? matches.map((m, i) => (
                <Link key={m.id} href={pathFor(m.id)} className={i === 0 ? "is-first" : ""} onClick={() => setQuery("")}>{m.label}<small>{m.group}</small></Link>
              )) : <p>No matching page for your role.</p>}
            </div>
          )}
        </div>
        <span className="adm-role-chip">{session.role}</span>
        <div className="adm-top-actions">
          <a className="adm-top-link" href={STORE_URL} target="_blank" rel="noopener noreferrer"><span>View store</span></a>
          <button className="adm-top-link" onClick={() => { signOut(); router.replace("/login"); }}><LogOut size={15} /><span>Sign out</span></button>
          <span className="adm-account" aria-label={session.name}>{initials}</span>
        </div>
      </header>
      <div className={`adm-layout${open ? "" : " is-closed"}${open ? " overlay-open" : ""}`} style={{ "--sidebar-width": `${width}px` } as CSSProperties}>
        <aside className="adm-sidebar" aria-label="Admin navigation">
          <div className="adm-sidebar-inner">
            <div className="adm-side-head"><span>Workspace</span><button className="adm-toggle" aria-label="Collapse menu" onClick={() => setOpen(false)}><Menu size={14} /></button></div>
            {groups.map((group) => {
              const Icon = GROUP_ICONS[group.name] ?? Shield;
              const active = group.items.some((i) => isActive(i.id));
              const expanded = active || (openGroups[group.name] ?? false);
              return (
                <section className="adm-group" key={group.name}>
                  <button className={`adm-group-toggle${active ? " is-active" : ""}`} aria-expanded={expanded} onClick={() => !active && setOpenGroups((p) => ({ ...p, [group.name]: !expanded }))}>
                    <span className="adm-group-icon"><Icon size={15} /></span><span className="adm-group-label">{group.name}</span>
                    <ChevronDown size={13} className={`adm-chevron${expanded ? " open" : ""}`} />
                  </button>
                  {expanded && (
                    <div className="adm-items">
                      {group.items.map((item) => (
                        <Link key={item.id} href={pathFor(item.id)} className={`adm-item${isActive(item.id) ? " active" : ""}`} aria-current={isActive(item.id) ? "page" : undefined} onClick={() => narrow() && setOpen(false)}>{item.label}</Link>
                      ))}
                    </div>
                  )}
                </section>
              );
            })}
            <div className="adm-side-foot"><span className="adm-avatar">{initials}</span><span><b>{session.name}</b><small>{session.role}</small></span></div>
          </div>
          <div className="adm-resize" role="separator" aria-label="Resize sidebar" aria-orientation="vertical" tabIndex={0} title="Drag to resize · double-click to reset"
            onMouseDown={startResize} onDoubleClick={() => setWidth(260)}
            onKeyDown={(e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); setWidth((w) => Math.min(420, Math.max(220, w + (e.key === "ArrowRight" ? 12 : -12)))); } }} />
        </aside>
        <div className={`adm-overlay${open ? " show" : ""}`} onClick={() => setOpen(false)} />
        <main className="adm-main">
          <div className="adm-content za" style={{ background: "transparent", minHeight: 0 }}>
            {children}
            <footer className="za-footer"><span><ShieldCheck size={12} /> Staff only · demo data</span><span>AeroPartHub E-Commerce Platform</span></footer>
          </div>
        </main>
      </div>
    </div>
  );
}
