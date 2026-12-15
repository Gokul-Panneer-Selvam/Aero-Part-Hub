import type { ReactNode } from "react";
import { ChevronLeft, ChevronRight, Search, X } from "lucide-react";

/** Coloured Replit status pill derived from the label text. */
export function Status({ children }: { children: string }) {
  const tone = /delivered|active|received|fulfilled|approved|completed|available|paid|resolved|on sale|published/i.test(children)
    ? "success"
    : /needs review|ordered|placed|processing|packed|waiting|expected|scheduled|retry|low|hold|draft|not for sale|info|pending|action needed/i.test(children)
      ? "warning"
      : /cancel|failed|out of stock|expired|stopped|deactivated/i.test(children)
        ? "danger"
        : "violet";
  return <span className={`za-pill ${tone}`}>{children}</span>;
}

export function Heading({ title, subtitle, actions, group }: { title: string; subtitle?: string; actions?: ReactNode; group?: string }) {
  return (
    <div className="za-heading">
      <div>
        <div className="za-crumb">Workspace <span>/</span> {group ? `${group} · ${title}` : title}</div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="za-actions">{actions}</div>}
    </div>
  );
}

type PageButtonProps = {
  children: ReactNode;
  onClick?: () => void;
  primary?: boolean;
  soft?: boolean;
  danger?: boolean;
  icon?: ReactNode;
  type?: "button" | "submit" | "reset";
  disabled?: boolean;
};

/** With an onClick it is a plain button; without one it submits its parent form (as in the design). */
export function PageButton({ children, onClick, primary = false, soft = false, danger = false, icon, type, disabled }: PageButtonProps) {
  return (
    <button
      type={type ?? (onClick ? "button" : "submit")}
      disabled={disabled}
      className={`za-btn${primary ? " primary" : ""}${soft ? " soft" : ""}${danger ? " danger" : ""}`}
      onClick={onClick}
    >
      {icon}
      {children}
    </button>
  );
}

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="za-empty" role="status" aria-live="polite">
      <strong>{label}</strong>
    </div>
  );
}

/* ───────────── Admin-only helpers ───────────── */

import type { Product } from "@aeroparthub/types";
import { productPhotoFile } from "@aeroparthub/utils";

export function ProductThumb({ product }: { product: Product }) {
  return (
    <span className="za-thumb">
      <img src={`/images/${productPhotoFile(product)}`} alt={product.name} loading="lazy" style={{ width: "100%", height: "100%", objectFit: "contain" }} />
    </span>
  );
}

export function Modal({ title, eyebrow = "AeroPartHub workspace", onClose, className = "", children }: { title: string; eyebrow?: string; onClose: () => void; className?: string; children: ReactNode }) {
  return (
    <div className="za-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.currentTarget === event.target) onClose(); }}>
      <section className={`za-modal ${className}`.trim()} role="dialog" aria-modal="true" aria-labelledby="modal-title" style={{ position: "relative", maxHeight: "min(88dvh, 780px)", overflow: "auto" }}>
        <button type="button" onClick={onClose} aria-label="Close dialog" style={{ position: "absolute", right: 14, top: 14, width: 30, height: 30, display: "grid", placeItems: "center", border: "1px solid var(--line)", borderRadius: 7, background: "#fff", color: "#647184" }}>
          <X size={15} />
        </button>
        <div className="za-eyebrow" style={{ fontSize: 8, fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "var(--violet)", marginBottom: 4 }}>{eyebrow}</div>
        <h2 id="modal-title" style={{ marginBottom: 12, paddingRight: 32 }}>{title}</h2>
        {children}
      </section>
    </div>
  );
}

/* ───────────── List-page kit (Replit: heading → tabs → .za-card with tools + table + pager) ───────────── */

export function Tabs<T extends string>({ tabs, value, onChange, counts }: { tabs: readonly T[]; value: T; onChange: (tab: T) => void; counts?: Partial<Record<T, number>> }) {
  return (
    <div className="za-tabs" role="tablist">
      {tabs.map((tab) => (
        <button role="tab" aria-selected={value === tab} className={`za-tab${value === tab ? " active" : ""}`} key={tab} onClick={() => onChange(tab)}>
          {tab}
          {counts?.[tab] !== undefined && (
            <span className={`za-pill ${value === tab ? "violet" : ""}`} style={{ marginLeft: 6 }}>{counts[tab]}</span>
          )}
        </button>
      ))}
    </div>
  );
}

/** Table card: search box + extra filters on top, `.za-table` in the middle, pager below. */
export function ListCard({ query, onQuery, filters, count, loading, empty, page, totalPages, onPage, children }: {
  query?: string; onQuery?: (value: string) => void; filters?: ReactNode; count: number; loading?: boolean; empty?: ReactNode;
  page?: number; totalPages?: number; onPage?: (next: number) => void; children: ReactNode;
}) {
  const curPage = page ?? 1;
  const maxPages = totalPages ?? 1;
  return (
    <section className="za-card">
      {(onQuery || filters) && (
        <div className="za-table-tools">
          {onQuery && (
            <label className="za-filter-input">
              <Search size={13} />
              <input placeholder="Search this list" aria-label="Search this list" value={query ?? ""} onChange={(e) => onQuery(e.target.value)} />
            </label>
          )}
          {filters}
        </div>
      )}
      {loading ? <LoadingBlock /> : (
        <div className="za-table-wrap">
          {children}
          {count === 0 && (empty ?? <div className="za-empty"><strong>No matching records</strong><p>Try adjusting your search or filter selection.</p></div>)}
        </div>
      )}
      <div className="za-pager">
        <span>Showing {count ? `1–${count}` : "0"} of {count} records</span>
        <div style={{ display: "flex", gap: 6 }}>
          <button type="button" aria-label="Previous page" disabled={!onPage || curPage <= 1} onClick={() => onPage?.(curPage - 1)}><ChevronLeft size={13} /></button>
          <button type="button" aria-label="Next page" disabled={!onPage || curPage >= maxPages} onClick={() => onPage?.(curPage + 1)}><ChevronRight size={13} /></button>
        </div>
      </div>
    </section>
  );
}

/** First-column cell matching Replit's `.za-item` + `.za-thumb` + `.za-item-copy`. */
export function IconCell({ icon, title, sub }: { icon: ReactNode; title: string; sub?: string }) {
  return (
    <div className="za-item">
      <span className="za-thumb">{icon}</span>
      <span className="za-item-copy">
        <b title={title}>{title}</b>
        {sub && <small>{sub}</small>}
      </span>
    </div>
  );
}

export const matches = (query: string, ...parts: (string | number | undefined)[]) => !query.trim() || parts.join(" ").toLowerCase().includes(query.trim().toLowerCase());
