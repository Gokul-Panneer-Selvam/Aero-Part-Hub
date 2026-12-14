"use client";

import type { Dispatch, ReactNode, SetStateAction } from "react";
import { ChevronDown } from "lucide-react";
import type { Facets, ProductQuery } from "@aeroparthub/types";
import { formatPaise } from "@aeroparthub/types";

type Props = {
  instance: "desktop" | "mobile";
  query: ProductQuery;
  facets: Facets | undefined;
  activeFilterCount: number;
  openGroups: Record<string, boolean>;
  setOpenGroups: Dispatch<SetStateAction<Record<string, boolean>>>;
  onChange: (patch: Partial<ProductQuery>) => void;
  onSelectCategory: (slug: string) => void;
  onClear: () => void;
};

const toggle = (list: string[] = [], value: string) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);
const AVAILABILITY_LABEL: Record<string, string> = { in_stock: "In stock", low_stock: "Low stock", out_of_stock: "Out of stock", pre_order: "Pre-order" };
const rupees = (paise?: number) => (paise === undefined ? "" : String(Math.round(paise / 100)));

export function FilterPanel({ instance, query, facets, activeFilterCount, openGroups, setOpenGroups, onChange, onSelectCategory, onClear }: Props) {
  const bounds = facets?.price;
  const minPaise = query.minPricePaise ?? bounds?.minPaise ?? 0;
  const maxPaise = query.maxPricePaise ?? bounds?.maxPaise ?? 0;

  const setRange = (key: string, edge: 0 | 1, value: string) => {
    const [lo = "", hi = ""] = (query.specRange?.[key] ?? "..").split("..");
    const next = edge === 0 ? [value, hi] : [lo, value];
    const range = { ...query.specRange };
    if (next[0] === "" && next[1] === "") delete range[key];
    else range[key] = `${next[0]}..${next[1]}`;
    onChange({ specRange: range });
  };

  const accordion = (key: string, title: string, content: ReactNode) => {
    const isOpen = openGroups[key] ?? false;
    return (
      <section className="za-filter-group" key={`${instance}-${key}`}>
        <button type="button" className="za-filter-group-toggle" aria-expanded={isOpen} aria-controls={`${instance}-facet-${key}`} onClick={() => setOpenGroups((c) => ({ ...c, [key]: !isOpen }))}>
          <span>{title}</span><ChevronDown size={14} className={isOpen ? "open" : ""} />
        </button>
        {isOpen && <div className="za-filter-group-content" id={`${instance}-facet-${key}`}>{content}</div>}
      </section>
    );
  };

  return (
    <div className="za-filter-panel">
      <div className="za-filter-panel-head">
        <div><span>FILTER PRODUCTS</span><small>{activeFilterCount ? `${activeFilterCount} selected` : "Refine your results"}</small></div>
        <button type="button" onClick={onClear}>Clear All</button>
      </div>
      <div className="za-filter-groups-scroll">
        {!!facets?.categories.length && accordion("category", "Category", (
          <div className="za-filter-options za-category-filter-options">
            {facets.categories.map((option) => (
              <div className="za-category-filter-item" key={option.id}>
                <button type="button" className={`za-category-option${query.category === option.slug ? " selected" : ""}`} aria-pressed={query.category === option.slug} onClick={() => onSelectCategory(option.slug)}>
                  <span>{option.value}</span><small>{option.count}</small>
                </button>
              </div>
            ))}
          </div>
        ))}

        {!!facets?.brands.length && accordion("brand", "Brand / Manufacturer", (
          <div className="za-brand-filter">
            <div className="za-filter-options">
              {facets.brands.map((b) => (
                <label className="za-filter-option" key={b.id}>
                  <input type="checkbox" checked={!!query.brand?.includes(b.id)} onChange={() => onChange({ brand: toggle(query.brand, b.id) })} /><span>{b.name}</span><small>{b.count}</small>
                </label>
              ))}
            </div>
          </div>
        ))}

        {bounds && bounds.maxPaise > bounds.minPaise && accordion("price", "Price Range", (
          <div className="za-price-filter">
            <div className="za-price-inputs">
              <label><span>Min price</span><div><b>₹</b>
                <input type="number" min={rupees(bounds.minPaise)} step={100} value={rupees(query.minPricePaise)} placeholder={rupees(bounds.minPaise)}
                  onChange={(e) => onChange({ minPricePaise: e.target.value === "" ? undefined : Number(e.target.value) * 100 })} />
              </div></label>
              <label><span>Max price</span><div><b>₹</b>
                <input type="number" max={rupees(bounds.maxPaise)} step={100} value={rupees(query.maxPricePaise)} placeholder={rupees(bounds.maxPaise)}
                  onChange={(e) => onChange({ maxPricePaise: e.target.value === "" ? undefined : Number(e.target.value) * 100 })} />
              </div></label>
            </div>
            <label className="za-price-range"><span>From {formatPaise(minPaise)}</span>
              <input type="range" min={bounds.minPaise} max={bounds.maxPaise} step={10000} value={Math.min(minPaise, maxPaise)} aria-label="Minimum price range"
                onChange={(e) => onChange({ minPricePaise: Math.min(Number(e.target.value), maxPaise) })} />
            </label>
            <label className="za-price-range"><span>Up to {formatPaise(maxPaise)}</span>
              <input type="range" min={bounds.minPaise} max={bounds.maxPaise} step={10000} value={Math.max(maxPaise, minPaise)} aria-label="Maximum price range"
                onChange={(e) => onChange({ maxPricePaise: Math.max(Number(e.target.value), minPaise) })} />
            </label>
          </div>
        ))}

        {!!facets?.availability.length && accordion("availability", "Availability", (
          <div className="za-filter-options">
            {facets.availability.map(({ value, count }) => (
              <label className="za-filter-option" key={value}>
                <input type="checkbox" checked={!!query.availability?.includes(value)} onChange={() => onChange({ availability: toggle(query.availability, value) })} /><span>{AVAILABILITY_LABEL[value] ?? value}</span><small>{count}</small>
              </label>
            ))}
          </div>
        ))}

        {(facets?.specs ?? []).map((filter) => {
          const [curLo = "", curHi = ""] = (query.specRange?.[filter.key] ?? "..").split("..");
          const numeric = filter.type === "number" || filter.type === "numeric" || (filter.min != null && filter.max != null);
          return accordion(`spec-${filter.key}`, filter.label, numeric ? (
            <div className="za-spec-range-filter">
              <div className="za-spec-range-summary"><span>{filter.label}</span><small>{filter.unit}</small></div>
              <div className="za-price-inputs">
                <label><span>Min {filter.unit}</span><div>
                  <input type="number" min={filter.min ?? undefined} max={filter.max ?? undefined} step="any" value={curLo} placeholder={`${filter.min ?? ""}`} onChange={(e) => setRange(filter.key, 0, e.target.value)} />
                </div></label>
                <label><span>Max {filter.unit}</span><div>
                  <input type="number" min={filter.min ?? undefined} max={filter.max ?? undefined} step="any" value={curHi} placeholder={`${filter.max ?? ""}`} onChange={(e) => setRange(filter.key, 1, e.target.value)} />
                </div></label>
              </div>
            </div>
          ) : (
            <div className="za-filter-options">
              {(filter.options ?? []).map(({ value, count }) => (
                <label className="za-filter-option" key={value}>
                  <input type="checkbox" checked={(query.spec?.[filter.key] ?? []).includes(value)}
                    onChange={() => onChange({ spec: { ...query.spec, [filter.key]: toggle(query.spec?.[filter.key], value) } })} />
                  <span>{value}</span><small>{count}</small>
                </label>
              ))}
            </div>
          ));
        })}
        <p className="za-filter-data-note">Only filters supported by this category’s product data are shown.</p>
      </div>
    </div>
  );
}
