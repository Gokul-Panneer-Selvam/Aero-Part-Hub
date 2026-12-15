"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, ChevronLeft, ChevronRight, Download, FileText, Layers3, RefreshCw, Search, Settings2, X } from "lucide-react";
import { useCustomers, useOrders, useProducts, useReplacements } from "@aeroparthub/data";
import { formatMoneyWithPaise, getOrderLines, getProductSubcategory, getTopLevelCategory, gstReport, isB2bOrder } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, LoadingBlock, Status, matches } from "@/components/ui";

function downloadBlob(fileName: string, content: string, mime: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([content], { type: mime }));
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(link.href);
}

type ChartRow = { label: string; detail?: string; value: number | null; secondary?: number };

function SalesBarChart({ title, subtitle, unit, rows, grouped = false, emptyLabel = "No matching products" }: {
  title: string; subtitle: string; unit: string; rows: ChartRow[]; grouped?: boolean; emptyLabel?: string;
}) {
  const [expanded, setExpanded] = useState<string | null>(null);
  const dataMax = Math.max(0, ...rows.flatMap((r) => [r.value ?? 0, r.secondary ?? 0]));
  const axisMax = unit === "%" ? Math.max(100, Math.ceil(dataMax / 10) * 10) : dataMax;
  const scale = Math.max(1, axisMax);

  return (
    <section className="za-card za-quantity-chart">
      <div className="za-card-head">
        <div><h2>{title}</h2><small>{subtitle}</small></div>
        <span className="za-chart-unit">{unit}</span>
      </div>
      {rows.length === 0 ? (
        <div className="za-chart-empty"><Search size={17} /><span>{emptyLabel}</span></div>
      ) : (
        <>
          {grouped && <div className="za-chart-legend"><span><i className="za-legend-stock" />Current stock</span><span><i className="za-legend-sold" />Units sold</span></div>}
          <div className="za-bars-axis" aria-hidden="true"><span>0</span><span>{axisMax.toLocaleString("en-IN")}{unit === "%" ? "%" : ""}</span></div>
          <div className="za-quantity-bars">
            {rows.map((item, idx) => {
              const key = `${item.label}-${idx}`;
              return (
                <div
                  key={key}
                  className="za-quantity-row"
                  tabIndex={0}
                  role="button"
                  aria-expanded={expanded === key}
                  onClick={() => setExpanded(expanded === key ? null : key)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setExpanded(expanded === key ? null : key); } }}
                >
                  <span className="za-quantity-label"><b>{item.label}</b>{item.detail && <small>{item.detail}</small>}</span>
                  <span className={`za-quantity-track${grouped ? " za-grouped-track" : ""}`}>
                    {grouped ? (
                      <>
                        <i className="za-bar-stock" style={{ width: `${((item.secondary ?? 0) / scale) * 100}%` }} />
                        <i className="za-bar-sold" style={{ width: `${((item.value ?? 0) / scale) * 100}%` }} />
                      </>
                    ) : item.value !== null ? (
                      <i className="za-bar-value" style={{ width: `${(item.value / scale) * 100}%` }} />
                    ) : null}
                  </span>
                  <b className="za-quantity-value">
                    {grouped ? <>{item.secondary ?? 0}<small> / {item.value ?? 0}</small></> : item.value === null ? "N/A" : `${item.value.toLocaleString("en-IN")}${unit === "%" ? "%" : ""}`}
                  </b>
                  {expanded === key && (
                    <span className="za-chart-row-detail">
                      {item.label}{item.detail ? ` · ${item.detail}` : ""} — {grouped
                        ? `Current stock: ${item.secondary ?? 0} units · Units sold: ${item.value ?? 0}`
                        : item.value === null ? "N/A: zero units sold" : `${item.value.toLocaleString("en-IN")} ${unit.toLowerCase()}`}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}

const SALES_COLS = [
  ["Product", "name"],
  ["SKU / MPN", "sku"],
  ["Category", "category"],
  ["Subcategory", "subcategory"],
  ["Brand", "brand"],
  ["Units sold", "units"],
  ["Orders", "orders"],
  ["Replacements", "replacements"],
  ["Available stock", "stock"],
] as const;
type SalesColKey = (typeof SALES_COLS)[number][1];

export function SalesInsights() {
  const { data: orders = [], isLoading } = useOrders();
  const { data: products = [] } = useProducts();
  const { data: replacements = [] } = useReplacements();
  const { toast, show } = useToast();

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All categories");
  const [subcategory, setSubcategory] = useState("All subcategories");
  const [brand, setBrand] = useState("All brands");
  const [period, setPeriod] = useState<"All" | "Daily" | "Weekly" | "Monthly" | "Custom">("All");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [sortBy, setSortBy] = useState<SalesColKey>("units");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [visibleCols, setVisibleCols] = useState<SalesColKey[]>(SALES_COLS.map(([, k]) => k));
  const [colMenuOpen, setColMenuOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(8);
  const [inspectingId, setInspectingId] = useState<number | null>(null);

  const rows = useMemo(() => {
    const live = orders
      .filter((o) => o.status !== "Cancelled")
      .filter((o) => (!fromDate || o.date >= fromDate) && (!toDate || o.date <= toDate));
    const sold = new Map<number, { units: number; orders: number }>();
    live.forEach((o) => getOrderLines(o, products).forEach((l) => {
      if (!l.product) return;
      const cur = sold.get(l.product.id) ?? { units: 0, orders: 0 };
      sold.set(l.product.id, { units: cur.units + l.quantity, orders: cur.orders + 1 });
    }));
    const repByName = new Map<string, number>();
    replacements.forEach((r) => repByName.set(r.product, (repByName.get(r.product) ?? 0) + 1));
    return products.map((p) => {
      const units = sold.get(p.id)?.units ?? 0;
      const orderCount = sold.get(p.id)?.orders ?? 0;
      const repCount = repByName.get(p.name) ?? 0;
      return {
        id: p.id,
        product: p,
        name: p.name,
        sku: p.sku,
        category: getTopLevelCategory(p),
        subcategory: getProductSubcategory(p) || "General",
        brand: p.brand,
        units,
        orders: orderCount,
        replacements: repCount,
        stock: p.stock,
      };
    });
  }, [orders, products, replacements, fromDate, toDate]);

  if (isLoading) return <LoadingBlock />;

  const categories = [...new Set(rows.map((r) => r.category))];
  const subcategories = [...new Set(rows.filter((r) => category === "All categories" || r.category === category).map((r) => r.subcategory))];
  const brands = [...new Set(rows.map((r) => r.brand))];

  const filtered = rows
    .filter((r) => (category === "All categories" || r.category === category) && (subcategory === "All subcategories" || r.subcategory === subcategory) && (brand === "All brands" || r.brand === brand) && matches(query, r.name, r.sku, r.brand))
    .sort((a, b) => {
      const av = a[sortBy];
      const bv = b[sortBy];
      const cmp = typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv));
      return sortDir === "asc" ? cmp : -cmp;
    });

  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, pageCount);
  const pageRows = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);

  const groupUnits = (keyFn: (r: (typeof rows)[number]) => string): ChartRow[] => {
    const m = new Map<string, number>();
    filtered.forEach((r) => m.set(keyFn(r), (m.get(keyFn(r)) ?? 0) + r.units));
    return [...m.entries()].map(([label, value]) => ({ label, value })).filter((r) => r.value > 0).sort((a, b) => b.value - a.value);
  };

  const top = [...filtered].sort((a, b) => b.units - a.units).slice(0, 10);
  const replacementRates: ChartRow[] = filtered.map((r) => ({
    label: r.name,
    detail: r.sku,
    value: r.units > 0 ? Number(((r.replacements / r.units) * 100).toFixed(1)) : null,
  })).sort((a, b) => (b.value ?? -1) - (a.value ?? -1));

  const inspected = rows.find((r) => r.id === inspectingId) ?? null;

  const exportFile = (fmt: "csv" | "xls") => {
    const cols = SALES_COLS.filter(([, k]) => visibleCols.includes(k));
    if (fmt === "csv") {
      const lines = [cols.map(([l]) => `"${l}"`).join(","), ...filtered.map((r) => cols.map(([, k]) => `"${String(r[k]).replaceAll('"', '""')}"`).join(","))];
      downloadBlob("aeroparthub-sales-insights.csv", "\uFEFF" + lines.join("\r\n"), "text/csv;charset=utf-8");
    } else {
      const html = `<html><head><meta charset="utf-8"></head><body><table><thead><tr>${cols.map(([l]) => `<th>${l}</th>`).join("")}</tr></thead><tbody>${filtered.map((r) => `<tr>${cols.map(([, k]) => `<td>${r[k]}</td>`).join("")}</tr>`).join("")}</tbody></table></body></html>`;
      downloadBlob("aeroparthub-sales-insights.xls", html, "application/vnd.ms-excel;charset=utf-8");
    }
    show(`Sales insights exported as ${fmt.toUpperCase()}.`);
  };

  return (
    <>
      <Heading group="Dashboard" title="Sales insights" subtitle="Product-level quantity and fulfilment performance. No financial totals on this page." />

      <div className="za-insight-intro">
        <div>
          <span className="za-insight-kicker">PRODUCT PERFORMANCE</span>
          <h2>One product. One row. Quantities only.</h2>
          <p>Order units and replacement activity are reported separately from the local order ledger.</p>
        </div>
        <span className="za-demo-stamp"><Activity size={13} /> DEMO DATA · NOT LIVE</span>
      </div>

      <section className="za-card za-sales-filter-card">
        <div className="za-sales-controls">
          <label className="za-filter-input za-sales-search">
            <Search size={14} />
            <input placeholder="Search product, SKU or MPN" aria-label="Search products" value={query} onChange={(e) => { setQuery(e.target.value); setPage(1); }} />
          </label>
          <select className="za-select" aria-label="Category filter" value={category} onChange={(e) => { setCategory(e.target.value); setSubcategory("All subcategories"); setPage(1); }}>
            <option>All categories</option>{categories.map((c) => <option key={c}>{c}</option>)}
          </select>
          <select className="za-select" aria-label="Subcategory filter" value={subcategory} onChange={(e) => { setSubcategory(e.target.value); setPage(1); }}>
            <option>All subcategories</option>{subcategories.map((s) => <option key={s}>{s}</option>)}
          </select>
          <select className="za-select" aria-label="Brand filter" value={brand} onChange={(e) => { setBrand(e.target.value); setPage(1); }}>
            <option>All brands</option>{brands.map((b) => <option key={b}>{b}</option>)}
          </select>
          <div className="za-sales-date">
            <span>Date range</span>
            <select className="za-select" aria-label="Sales period" value={period} onChange={(e) => setPeriod(e.target.value as typeof period)}>
              <option>All</option><option>Daily</option><option>Weekly</option><option>Monthly</option><option>Custom</option>
            </select>
          </div>
          {period === "Custom" && (
            <div className="za-sales-custom">
              <input type="date" aria-label="Start date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
              <span>to</span>
              <input type="date" aria-label="End date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
            </div>
          )}
          <div className="za-columns-wrap">
            <button type="button" className="za-btn" onClick={() => setColMenuOpen((v) => !v)}><Settings2 size={14} /> Columns</button>
            {colMenuOpen && (
              <div className="za-columns-menu">
                {SALES_COLS.map(([lbl, key]) => (
                  <label key={key}>
                    <input type="checkbox" checked={visibleCols.includes(key)} onChange={(e) => setVisibleCols((cur) => (e.target.checked ? [...cur, key] : cur.filter((k) => k !== key)))} />
                    {lbl}
                  </label>
                ))}
              </div>
            )}
          </div>
          <button type="button" className="za-btn" onClick={() => exportFile("csv")}><Download size={14} /> CSV</button>
          <button type="button" className="za-btn" onClick={() => exportFile("xls")}><Download size={14} /> Excel</button>
        </div>
      </section>

      <div className="za-sales-chart-grid">
        <SalesBarChart title="Top products by units sold" subtitle={`Top ${top.length} of ${filtered.length} matching products`} unit="UNITS" rows={top.map((r) => ({ label: r.name, detail: r.sku, value: r.units }))} />
        <SalesBarChart title="Current stock vs units sold" subtitle="Available stock against sold units · all matching products" unit="UNITS" grouped rows={top.map((r) => ({ label: r.name, detail: r.sku, value: r.units, secondary: r.stock }))} />
        <SalesBarChart title="Replacement rate by product" subtitle="Replacements ÷ units sold × 100 · zero-sales are N/A" unit="%" rows={replacementRates.slice(0, 10)} />
        <SalesBarChart title="Units by category" subtitle="All matching categories" unit="UNITS" rows={groupUnits((r) => r.category)} />
        <SalesBarChart title="Units by brand" subtitle="All matching brands" unit="UNITS" rows={groupUnits((r) => r.brand)} />
      </div>

      <div className="za-sales-chart-note">
        <Activity size={14} />
        <span><b>Reading replacement rate:</b> products with zero units sold show N/A and are excluded from rate comparisons.</span>
      </div>

      <section className="za-card za-sales-table-card">
        <div className="za-table-wrap za-sales-table-wrap">
          <table className="za-table za-sales-table">
            <thead>
              <tr>
                {SALES_COLS.filter(([, k]) => visibleCols.includes(k)).map(([lbl, key]) => (
                  <th key={key}>
                    <button type="button" className="za-sort-button" onClick={() => { if (sortBy === key) setSortDir((d) => (d === "asc" ? "desc" : "asc")); else { setSortBy(key); setSortDir("desc"); } }}>
                      {lbl}<span>{sortBy === key ? (sortDir === "asc" ? "↑" : "↓") : "↕"}</span>
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pageRows.map((r) => (
                <tr key={r.id} className="click-row" onClick={() => setInspectingId(r.id)}>
                  {SALES_COLS.filter(([, k]) => visibleCols.includes(k)).map(([lbl, key]) => (
                    <td key={key} data-label={lbl}>
                      {key === "name" ? (
                        <div className="za-item">
                          <span className="za-thumb"><Layers3 size={14} /></span>
                          <span className="za-item-copy"><b>{r.name}</b><small>{r.sku}</small></span>
                        </div>
                      ) : key === "units" || key === "orders" ? (
                        <b className="za-sales-number">{r[key]}</b>
                      ) : (
                        <span>{String(r[key])}</span>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {filtered.length === 0 && (
            <div className="za-empty">
              <Search size={20} /><strong>No products match these filters</strong><p>Adjust your search or clear filters to inspect products.</p>
              <button type="button" className="za-btn" onClick={() => { setQuery(""); setCategory("All categories"); setSubcategory("All subcategories"); setBrand("All brands"); }}>Clear filters</button>
            </div>
          )}
        </div>
        <div className="za-sales-pager">
          <span>Showing {filtered.length ? (safePage - 1) * pageSize + 1 : 0}–{Math.min(safePage * pageSize, filtered.length)} of {filtered.length} products</span>
          <label>
            Rows
            <select className="za-select" value={pageSize} onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}>
              <option value={8}>8</option><option value={12}>12</option><option value={20}>20</option>
            </select>
          </label>
          <div>
            <button type="button" aria-label="Previous page" disabled={safePage <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}><ChevronLeft size={14} /></button>
            <span>Page {safePage} of {pageCount}</span>
            <button type="button" aria-label="Next page" disabled={safePage >= pageCount} onClick={() => setPage((p) => Math.min(pageCount, p + 1))}><ChevronRight size={14} /></button>
          </div>
        </div>
      </section>

      {inspected && (
        <div className="za-modal-backdrop" role="presentation" onClick={() => setInspectingId(null)}>
          <section className="za-modal za-sales-detail" role="dialog" aria-modal="true" aria-labelledby="sales-detail-title" onClick={(e) => e.stopPropagation()}>
            <button type="button" className="za-sales-close" aria-label="Close product detail" onClick={() => setInspectingId(null)}><X size={16} /></button>
            <span className="za-insight-kicker">PRODUCT DRILL-DOWN</span>
            <h2 id="sales-detail-title">{inspected.name}</h2>
            <p>{inspected.brand} · {inspected.category} / {inspected.subcategory}</p>
            <div className="za-detail-list">
              <div><span>SKU / MPN</span><b>{inspected.sku}</b></div>
              <div><span>Available stock</span><b>{inspected.stock} units</b></div>
              <div><span>Units sold</span><b>{inspected.units} units</b></div>
              <div><span>Orders</span><b>{inspected.orders} unique orders</b></div>
              <div><span>Replacements</span><b>{inspected.replacements} cases</b></div>
            </div>
            <div className="za-demo-note"><Activity size={14} /> Based on recorded workspace orders.</div>
            <div className="za-modal-actions">
              <button type="button" className="za-btn" onClick={() => setInspectingId(null)}>Close detail</button>
              <Link className="za-btn primary" href={`/products/${inspected.id}`}>Open catalogue record</Link>
            </div>
          </section>
        </div>
      )}
      {toast}
    </>
  );
}

export function GstReports() {
  const { data: orders = [], isLoading } = useOrders();
  const { data: customers = [] } = useCustomers();
  const { data: products = [] } = useProducts();
  const { toast, show } = useToast();

  const [period, setPeriod] = useState<"Monthly" | "Quarterly" | "Annual" | "Custom Date Range">("Monthly");
  const [financialYear, setFinancialYear] = useState("2026-27");
  const [month, setMonth] = useState("2026-10");
  const [quarter, setQuarter] = useState("2026-Q3");
  const [customStart, setCustomStart] = useState("2026-10-01");
  const [customEnd, setCustomEnd] = useState("2026-11-30");
  const [query, setQuery] = useState("");
  const [type, setType] = useState("All");
  const [hsnFilter, setHsnFilter] = useState("All");
  const [rateFilter, setRateFilter] = useState("All");
  const [sortKey, setSortKey] = useState<"date" | "id" | "customer" | "taxable" | "total">("date");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [generating, setGenerating] = useState(false);
  const [reportStamp, setReportStamp] = useState("");
  const [selectedOrder, setSelectedOrder] = useState<string | null>(null);

  if (isLoading) return <LoadingBlock />;

  const g = gstReport(orders);
  const enriched = g.rows.map((r) => {
    const order = orders.find((o) => o.id === r.id);
    const kind: "B2B" | "B2C" = order && isB2bOrder(order, customers) ? "B2B" : "B2C";
    const lines = order ? getOrderLines(order, products) : [];
    const firstProd = lines[0]?.product;
    const hsnCode = firstProd?.type === "drone" ? "8806" : firstProd?.type === "battery" ? "8507" : "8501";
    return {
      ...r,
      invoiceNumber: `INV-${r.id}`,
      kind,
      hsnCode,
      gstRate: firstProd?.gstRate ?? g.rate,
      description: order?.item ?? "AeroPartHub item",
      qty: Math.max(1, lines.reduce((s, l) => s + l.quantity, 0)),
      totalTax: r.igst,
    };
  });

  const rows = enriched
    .filter((r) => (type === "All" || r.kind === type) && (hsnFilter === "All" || r.hsnCode === hsnFilter) && (rateFilter === "All" || String(r.gstRate) === rateFilter))
    .filter((r) => period !== "Custom Date Range" || ((!customStart || r.date >= customStart) && (!customEnd || r.date <= customEnd)))
    .filter((r) => matches(query, r.invoiceNumber, r.id, r.customer))
    .sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      const cmp = typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv));
      return sortDir === "asc" ? cmp : -cmp;
    });

  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(page, pageCount);
  const visibleRows = rows.slice((safePage - 1) * pageSize, safePage * pageSize);
  const sum = (key: "taxable" | "cgst" | "sgst" | "igst" | "totalTax" | "total") => rows.reduce((s, r) => s + r[key], 0);
  const activePreview = enriched.find((r) => r.id === selectedOrder) ?? null;

  const generateReport = () => {
    setGenerating(true);
    setTimeout(() => {
      setGenerating(false);
      setReportStamp(new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" }).format(new Date()) + " IST");
      show("GST report refreshed.");
    }, 220);
  };

  const exportCsv = () => {
    const csvLines = [
      ["Invoice", "Date", "Order ID", "Customer", "Type", "HSN", "Description", "Qty", "Taxable", "Rate", "CGST", "SGST", "IGST (alt.)", "Total"],
      ...rows.map((r) => [r.invoiceNumber, r.date, r.id, r.customer, r.kind, r.hsnCode, r.description, r.qty, r.taxable, `${r.gstRate}%`, r.cgst, r.sgst, r.igst, r.total]),
    ].map((line) => line.map((c) => `"${String(c).replaceAll('"', '""')}"`).join(","));
    downloadBlob("aeroparthub-gst-report.csv", "\uFEFF" + csvLines.join("\r\n"), "text/csv;charset=utf-8");
    show("GST report exported.");
  };

  const fyStart = Number(financialYear.slice(0, 4));

  return (
    <div className="za-gst-page">
      <div className="za-gst-print-head"><h1>AeroPartHub · GST Report</h1><p>Computed from recorded orders</p></div>
      <Heading
        group="Dashboard"
        title="GST reports"
        subtitle="View and export line-level GST reports for accounting. Working estimates based on recorded orders."
      />

      <section className="za-gst-controls za-card" aria-label="GST report controls">
        <div className="za-gst-control-row">
          <label className="za-field">Reporting period
            <select className="za-select" value={period} onChange={(e) => { setPeriod(e.target.value as typeof period); setPage(1); }}>
              <option>Monthly</option><option>Quarterly</option><option>Annual</option><option>Custom Date Range</option>
            </select>
          </label>
          {period !== "Custom Date Range" && (
            <label className="za-field">Financial year
              <select className="za-select" value={financialYear} onChange={(e) => setFinancialYear(e.target.value)}>
                <option value="2025-26">FY 2025-26</option><option value="2026-27">FY 2026-27</option><option value="2027-28">FY 2027-28</option>
              </select>
            </label>
          )}
          {period === "Monthly" && (
            <label className="za-field">Month
              <select className="za-select" value={month} onChange={(e) => setMonth(e.target.value)}>
                {["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"].map((m, idx) => {
                  const mm = ((idx + 3) % 12) + 1;
                  const yyyy = idx < 9 ? fyStart : fyStart + 1;
                  return <option key={m} value={`${yyyy}-${String(mm).padStart(2, "0")}`}>{m} {yyyy}</option>;
                })}
              </select>
            </label>
          )}
          {period === "Quarterly" && (
            <label className="za-field">Quarter
              <select className="za-select" value={quarter} onChange={(e) => setQuarter(e.target.value)}>
                <option value={`${fyStart}-Q1`}>Q1 · Apr–Jun</option><option value={`${fyStart}-Q2`}>Q2 · Jul–Sep</option>
                <option value={`${fyStart}-Q3`}>Q3 · Oct–Dec</option><option value={`${fyStart}-Q4`}>Q4 · Jan–Mar</option>
              </select>
            </label>
          )}
          {period === "Custom Date Range" && (
            <>
              <label className="za-field">Start date<input type="date" value={customStart} onChange={(e) => setCustomStart(e.target.value)} /></label>
              <label className="za-field">End date<input type="date" value={customEnd} onChange={(e) => setCustomEnd(e.target.value)} /></label>
            </>
          )}
          <button type="button" className="za-btn primary za-gst-generate" onClick={generateReport} disabled={generating}>
            {generating ? <RefreshCw size={13} className="za-gst-spin" /> : <FileText size={13} />} {generating ? "Generating…" : "Generate report"}
          </button>
          <button type="button" className="za-btn" onClick={exportCsv}><Download size={13} /> Export CSV</button>
          <button type="button" className="za-btn" onClick={() => window.print()}><Download size={13} /> Export PDF</button>
        </div>
        <div className="za-gst-period-line">
          <span>Period · {period} · FY {financialYear}</span>
          <span>{reportStamp ? `Report generated · ${reportStamp}` : "Select filters, then generate report"}</span>
        </div>
      </section>

      <div className="za-notice za-gst-notice">
        <AlertTriangle size={14} />
        <span><b>Computed from recorded orders.</b> These figures are working estimates based on catalogue tax slabs; reconcile against your issued invoice ledger before GST filing.</span>
      </div>

      <section className="za-card za-gst-report-card">
        <div className="za-card-head">
          <div><h2>GST report · line items</h2><small>{rows.length} line items · FY {financialYear}</small></div>
          <span className="za-pill violet">INR · line-level</span>
        </div>
        <div className="za-gst-filterbar">
          <label className="za-filter-input"><Search size={13} /><input aria-label="Search invoice, order or customer" placeholder="Invoice, order or customer" value={query} onChange={(e) => { setQuery(e.target.value); setPage(1); }} /></label>
          <select className="za-select" aria-label="Customer type" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}><option value="All">All customer types</option><option>B2B</option><option>B2C</option></select>
          <select className="za-select" aria-label="HSN code" value={hsnFilter} onChange={(e) => { setHsnFilter(e.target.value); setPage(1); }}><option value="All">All HSN codes</option>{[...new Set(enriched.map((r) => r.hsnCode))].sort().map((h) => <option key={h}>{h}</option>)}</select>
          <select className="za-select" aria-label="GST rate" value={rateFilter} onChange={(e) => { setRateFilter(e.target.value); setPage(1); }}><option value="All">All GST rates</option>{[...new Set(enriched.map((r) => r.gstRate))].sort((a, b) => a - b).map((rate) => <option key={rate} value={String(rate)}>{rate}%</option>)}</select>
        </div>
        <div className="za-table-wrap za-gst-table-wrap">
          <table className="za-table za-gst-table">
            <thead>
              <tr>
                <th>Invoice</th>
                <th><button type="button" className="za-gst-sort" onClick={() => { setSortKey("date"); setSortDir((d) => (d === "asc" ? "desc" : "asc")); }}>Date <span>{sortKey === "date" ? (sortDir === "asc" ? "↑" : "↓") : "↕"}</span></button></th>
                <th><button type="button" className="za-gst-sort" onClick={() => { setSortKey("id"); setSortDir((d) => (d === "asc" ? "desc" : "asc")); }}>Order ID <span>{sortKey === "id" ? (sortDir === "asc" ? "↑" : "↓") : "↕"}</span></button></th>
                <th><button type="button" className="za-gst-sort" onClick={() => { setSortKey("customer"); setSortDir((d) => (d === "asc" ? "desc" : "asc")); }}>Customer <span>{sortKey === "customer" ? (sortDir === "asc" ? "↑" : "↓") : "↕"}</span></button></th>
                <th>Type</th><th>HSN</th><th>Product summary</th><th className="is-numeric">Qty</th>
                <th className="is-numeric"><button type="button" className="za-gst-sort" onClick={() => { setSortKey("taxable"); setSortDir((d) => (d === "asc" ? "desc" : "asc")); }}>Taxable <span>{sortKey === "taxable" ? (sortDir === "asc" ? "↑" : "↓") : "↕"}</span></button></th>
                <th>Rate</th>
                <th className="is-numeric za-gst-cgst">CGST</th>
                <th className="is-numeric za-gst-sgst">SGST</th>
                <th className="is-numeric za-gst-igst">IGST (alt.)</th>
                <th className="is-numeric"><button type="button" className="za-gst-sort" onClick={() => { setSortKey("total"); setSortDir((d) => (d === "asc" ? "desc" : "asc")); }}>Invoice total <span>{sortKey === "total" ? (sortDir === "asc" ? "↑" : "↓") : "↕"}</span></button></th>
              </tr>
            </thead>
            <tbody>
              {visibleRows.map((r) => (
                <tr key={r.id}>
                  <td><button type="button" className="za-link za-gst-invoice-link" onClick={() => setSelectedOrder(r.id)}>{r.invoiceNumber}</button></td>
                  <td>{r.date}</td>
                  <td><Link className="za-link" href={`/orders/${r.id}`}>{r.id}</Link></td>
                  <td>{r.customer}</td>
                  <td><Status>{r.kind}</Status></td>
                  <td>{r.hsnCode}</td>
                  <td>{r.description}</td>
                  <td className="is-numeric">{r.qty}</td>
                  <td className="is-numeric">{formatMoneyWithPaise(r.taxable)}</td>
                  <td>{r.gstRate}%</td>
                  <td className="is-numeric za-gst-cgst">{formatMoneyWithPaise(r.cgst)}</td>
                  <td className="is-numeric za-gst-sgst">{formatMoneyWithPaise(r.sgst)}</td>
                  <td className="is-numeric za-gst-igst">{formatMoneyWithPaise(r.igst)}</td>
                  <td className="is-numeric"><b>{formatMoneyWithPaise(r.total)}</b></td>
                </tr>
              ))}
            </tbody>
            {rows.length > 0 && (
              <tfoot>
                <tr>
                  <th colSpan={8}>Grand total · filtered lines</th>
                  <td className="is-numeric"><b>{formatMoneyWithPaise(sum("taxable"))}</b></td>
                  <td></td>
                  <td className="is-numeric za-gst-cgst"><b>{formatMoneyWithPaise(sum("cgst"))}</b></td>
                  <td className="is-numeric za-gst-sgst"><b>{formatMoneyWithPaise(sum("sgst"))}</b></td>
                  <td className="is-numeric za-gst-igst"><b>{formatMoneyWithPaise(sum("igst"))}</b></td>
                  <td className="is-numeric"><b>{formatMoneyWithPaise(sum("total"))}</b></td>
                </tr>
              </tfoot>
            )}
          </table>
        </div>
        <div className="za-gst-pager">
          <span>Showing {rows.length ? (safePage - 1) * pageSize + 1 : 0}–{Math.min(safePage * pageSize, rows.length)} of {rows.length} line items</span>
          <label>Rows
            <select className="za-select" value={pageSize} onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}>
              <option value={10}>10</option><option value={25}>25</option><option value={50}>50</option>
            </select>
          </label>
          <div>
            <button type="button" className="za-mini" aria-label="Previous GST page" disabled={safePage <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}><ChevronLeft size={14} /></button>
            <span>Page {safePage} of {pageCount}</span>
            <button type="button" className="za-mini" aria-label="Next GST page" disabled={safePage >= pageCount} onClick={() => setPage((p) => Math.min(pageCount, p + 1))}><ChevronRight size={14} /></button>
          </div>
        </div>
      </section>

      {activePreview && (
        <div className="za-modal-backdrop" role="presentation" onClick={() => setSelectedOrder(null)}>
          <section className="za-modal za-gst-invoice-modal" role="dialog" aria-modal="true" aria-labelledby="za-gst-invoice-title" onClick={(e) => e.stopPropagation()}>
            <div style={{ fontSize: 8, fontWeight: 700, letterSpacing: "0.14em", color: "var(--violet)", marginBottom: 4 }}>INVOICE TAX PREVIEW</div>
            <h2 id="za-gst-invoice-title">{activePreview.invoiceNumber}</h2>
            <p>Calculated GST split for order {activePreview.id}.</p>
            <div className="za-detail-list">
              <div><span>Order reference</span><b>{activePreview.id}</b></div>
              <div><span>Invoice date</span><b>{activePreview.date}</b></div>
              <div><span>Customer</span><b>{activePreview.customer}</b></div>
              <div><span>Customer type</span><b>{activePreview.kind}</b></div>
              <div><span>HSN / Tax rate</span><b>{activePreview.hsnCode} · {activePreview.gstRate}%</b></div>
              <div><span>Invoice total</span><b>{formatMoneyWithPaise(activePreview.total)}</b></div>
            </div>
            <div className="za-modal-actions">
              <button type="button" className="za-btn" onClick={() => setSelectedOrder(null)}>Close preview</button>
              <Link className="za-btn primary" href={`/orders/${activePreview.id}`}>Open order detail</Link>
            </div>
          </section>
        </div>
      )}
      {toast}
    </div>
  );
}
