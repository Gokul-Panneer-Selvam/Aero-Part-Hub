import type { ReactNode } from "react";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { statusKind } from "@aeroparthub/utils";

/** Coloured status pill (delivered, in stock, failed…). Colour is derived from the text like the design. */
export function Status({ children }: { children: string }) {
  return (
    <span className={`za-pill za-pill-${statusKind(children)}`}>
      <span aria-hidden="true">●</span>
      {children}
    </span>
  );
}

export function Heading({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="adm-page-head">
      <div>
        <div className="adm-crumb">Workspace <span>/</span> {title}</div>
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="adm-head-actions">{actions}</div>}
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
};

/** With an onClick it is a plain button; without one it submits its parent form (as in the design). */
export function PageButton({ children, onClick, primary = false, soft = false, danger = false, icon }: PageButtonProps) {
  return (
    <button
      type={onClick ? "button" : "submit"}
      className={`za-btn${primary ? " za-btn-primary" : ""}${soft ? " za-btn-soft" : ""}${danger ? " za-btn-danger" : ""}`}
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
    <div className="za-product-visual">
      <img className="za-store-product-photo" src={`/images/${productPhotoFile(product)}`} alt={product.name} loading="lazy" />
    </div>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="za-modal-backdrop" onMouseDown={(event) => { if (event.currentTarget === event.target) onClose(); }}>
      <section className="za-modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div className="za-modal-head">
          <div><div className="za-eyebrow">AeroPartHub workspace</div><h2 id="modal-title">{title}</h2></div>
          <button className="za-icon-button" onClick={onClose} aria-label="Close dialog">✕</button>
        </div>
        {children}
      </section>
    </div>
  );
}

/* ───────────── List-page kit (design: heading → tabs → table card with search + pager) ───────────── */

export function Tabs<T extends string>({ tabs, value, onChange, counts }: { tabs: readonly T[]; value: T; onChange: (tab: T) => void; counts?: Partial<Record<T, number>> }) {
  return (
    <div className="adm-tabs" role="tablist">
      {tabs.map((tab) => (
        <button role="tab" aria-selected={value === tab} className={value === tab ? "active" : ""} key={tab} onClick={() => onChange(tab)}>
          {tab}{counts?.[tab] !== undefined && <span>{counts[tab]}</span>}
        </button>
      ))}
    </div>
  );
}

/** Table card: optional search box + extra filters on top, the table in the middle, a record-count pager below. */
export function ListCard({ query, onQuery, filters, count, loading, empty, children }: {
  query?: string; onQuery?: (value: string) => void; filters?: ReactNode; count: number; loading?: boolean; empty?: ReactNode; children: ReactNode;
}) {
  return (
    <section className="adm-card adm-table-card">
      {(onQuery || filters) && (
        <div className="adm-table-tools">
          {onQuery && <label className="adm-filter"><Search size={13} /><input placeholder="Search this list" aria-label="Search this list" value={query ?? ""} onChange={(e) => onQuery(e.target.value)} /></label>}
          {filters}
        </div>
      )}
      {loading ? <LoadingBlock /> : (
        <div className="adm-table-wrap">
          {children}
          {count === 0 && (empty ?? <div className="za-empty-state"><strong>No records match this view</strong></div>)}
        </div>
      )}
      <div className="adm-pager">
        <span>Showing {count ? `1–${count}` : "0"} of {count} records</span>
        <span><button aria-label="Previous page" disabled><ChevronLeft size={13} /></button><button aria-label="Next page" disabled><ChevronRight size={13} /></button></span>
      </div>
    </section>
  );
}

/** First-column cell with the design's tinted icon tile. */
export function IconCell({ icon, title, sub }: { icon: ReactNode; title: string; sub?: string }) {
  return <span className="adm-cust"><span className="adm-thumb">{icon}</span><span><b>{title}</b>{sub && <small className="adm-sub">{sub}</small>}</span></span>;
}

export const matches = (query: string, ...parts: (string | number | undefined)[]) => !query.trim() || parts.join(" ").toLowerCase().includes(query.trim().toLowerCase());
