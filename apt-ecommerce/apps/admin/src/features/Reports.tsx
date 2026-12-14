"use client";

import { useMemo, useState } from "react";
import { Download, Info, Layers3 } from "lucide-react";
import { useCustomers, useOrders, useProducts } from "@aeroparthub/data";
import { formatMoney, formatMoneyWithPaise, getOrderLines, getTopLevelCategory, gstReport, isB2bOrder } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, LoadingBlock, matches } from "@/components/ui";

function download(fileName: string, rows: string[][]) {
  const csv = rows.map((r) => r.map((c) => `"${String(c).replaceAll('"', '""')}"`).join(",")).join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(link.href);
}

/** Horizontal bar chart card used across the report pages. */
function BarCard({ title, subtitle, unit, rows }: { title: string; subtitle: string; unit: string; rows: { label: string; sub?: string; value: number; secondary?: number }[] }) {
  const max = Math.max(1, ...rows.flatMap((r) => [r.value, r.secondary ?? 0]));
  return (
    <section className="adm-card">
      <div className="adm-card-head"><div><h2>{title}</h2><small>{subtitle}</small></div><span className="adm-tag">{unit}</span></div>
      <div className="adm-card-body adm-hbars">
        {rows.length === 0 && <p className="adm-empty-line">No matching data</p>}
        {rows.map((r) => (
          <div className="adm-hbar" key={r.label}>
            <span className="adm-hbar-label"><b>{r.label}</b>{r.sub && <small>{r.sub}</small>}</span>
            <span className="adm-hbar-track">
              {r.secondary !== undefined && <i className="adm-hbar-fill alt" style={{ width: `${(r.secondary / max) * 100}%` }} />}
              <i className="adm-hbar-fill" style={{ width: `${(r.value / max) * 100}%` }} />
            </span>
            <strong>{r.value}{r.secondary !== undefined ? ` / ${r.secondary}` : ""}</strong>
          </div>
        ))}
      </div>
    </section>
  );
}

export function SalesInsights() {
  const { data: orders = [], isLoading } = useOrders();
  const { data: products = [] } = useProducts();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All categories");
  const [brand, setBrand] = useState("All brands");

  const rows = useMemo(() => {
    const live = orders.filter((o) => o.status !== "Cancelled");
    const sold = new Map<number, { units: number; orders: number }>();
    live.forEach((o) => getOrderLines(o, products).forEach((l) => {
      if (!l.product) return;
      const cur = sold.get(l.product.id) ?? { units: 0, orders: 0 };
      sold.set(l.product.id, { units: cur.units + l.quantity, orders: cur.orders + 1 });
    }));
    return products.map((p) => ({ product: p, category: getTopLevelCategory(p), units: sold.get(p.id)?.units ?? 0, orders: sold.get(p.id)?.orders ?? 0 }));
  }, [orders, products]);

  if (isLoading) return <LoadingBlock />;
  const categories = [...new Set(rows.map((r) => r.category))];
  const brands = [...new Set(rows.map((r) => r.product.brand))];
  const filtered = rows
    .filter((r) => (category === "All categories" || r.category === category) && (brand === "All brands" || r.product.brand === brand) && matches(query, r.product.name, r.product.sku, r.product.brand))
    .sort((a, b) => b.units - a.units);
  const group = (key: (r: (typeof rows)[number]) => string) => {
    const m = new Map<string, number>();
    filtered.forEach((r) => m.set(key(r), (m.get(key(r)) ?? 0) + r.units));
    return [...m.entries()].map(([label, value]) => ({ label, value })).filter((r) => r.value > 0).sort((a, b) => b.value - a.value);
  };
  const top = filtered.slice(0, 10);
  const exportCsv = () => {
    download("aeroparthub-sales-insights.csv", [["Product", "SKU", "Category", "Brand", "Units sold", "Orders", "Available stock"], ...filtered.map((r) => [r.product.name, r.product.sku, r.category, r.product.brand, String(r.units), String(r.orders), String(r.product.stock)])]);
    show("Sales insights exported.");
  };

  return (
    <>
      <Heading title="Sales insights" subtitle="Product-level quantity and fulfilment performance. No financial totals on this page." />
      <div className="adm-intro"><small>PRODUCT PERFORMANCE</small><h2>One product. One row. Quantities only.</h2><p>Order units are calculated from recorded orders in the local demo ledger.</p></div>
      <div className="adm-card adm-table-tools adm-filterbar">
        <label className="adm-filter"><input placeholder="Search product, SKU or MPN" aria-label="Search" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
        <select className="adm-select-sm" aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)}><option>All categories</option>{categories.map((c) => <option key={c}>{c}</option>)}</select>
        <select className="adm-select-sm" aria-label="Brand" value={brand} onChange={(e) => setBrand(e.target.value)}><option>All brands</option>{brands.map((b) => <option key={b}>{b}</option>)}</select>
        <button className="adm-btn" onClick={exportCsv} style={{ marginLeft: "auto" }}><Download size={13} /> CSV</button>
      </div>
      <div className="adm-grid-2 adm-equal" style={{ marginTop: 14 }}>
        <BarCard title="Top products by units sold" subtitle={`Top ${top.length} of ${filtered.length} matching products`} unit="Units" rows={top.map((r) => ({ label: r.product.name, sub: r.product.sku, value: r.units }))} />
        <BarCard title="Current stock vs units sold" subtitle="Available stock against sold units" unit="Units" rows={top.map((r) => ({ label: r.product.name, sub: r.product.sku, value: r.units, secondary: r.product.stock }))} />
        <BarCard title="Units by category" subtitle="Matching categories" unit="Units" rows={group((r) => r.category)} />
        <BarCard title="Units by brand" subtitle="Matching brands" unit="Units" rows={group((r) => r.product.brand)} />
      </div>
      <div style={{ marginTop: 14 }}>
        <ListCard count={filtered.length}>
          <table>
            <thead><tr><th>Product</th><th>SKU</th><th>Category</th><th>Brand</th><th>Units sold</th><th>Orders</th><th>Available stock</th></tr></thead>
            <tbody>{filtered.slice(0, 25).map((r) => (
              <tr key={r.product.id}>
                <td><IconCell icon={<Layers3 size={14} />} title={r.product.name} /></td><td>{r.product.sku}</td><td>{r.category}</td><td>{r.product.brand}</td>
                <td><b>{r.units}</b></td><td>{r.orders}</td><td>{r.product.stock}</td>
              </tr>
            ))}</tbody>
          </table>
        </ListCard>
      </div>
      {toast}
    </>
  );
}

export function GstReports() {
  const { data: orders = [], isLoading } = useOrders();
  const { data: customers = [] } = useCustomers();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const [type, setType] = useState("All customer types");
  if (isLoading) return <LoadingBlock />;
  const g = gstReport(orders);
  const typed = g.rows.map((r) => ({ ...r, kind: isB2bOrder(orders.find((o) => o.id === r.id)!, customers) ? "B2B" : "B2C" }));
  const rows = typed.filter((r) => matches(query, r.id, r.customer) && (type === "All customer types" || r.kind === type));
  const sum = (key: "taxable" | "cgst" | "sgst" | "igst" | "total") => rows.reduce((s, r) => s + r[key], 0);
  const exportCsv = () => {
    download("aeroparthub-gst-report.csv", [["Order", "Customer", "Type", "Date", "Taxable value", "CGST", "SGST", "IGST (alt.)", "Invoice total"], ...rows.map((r) => [r.id, r.customer, r.kind, r.date, String(r.taxable), String(r.cgst), String(r.sgst), String(r.igst), String(r.total)])]);
    show("GST report exported.");
  };
  return (
    <>
      <Heading
        title="GST reports"
        subtitle={`Order totals are GST-inclusive at ${g.rate}%. CGST + SGST apply to intra-state supply; IGST is the inter-state alternative.`}
        actions={<button className="adm-btn adm-btn-primary" onClick={exportCsv}><Download size={13} /> Export CSV</button>}
      />
      <div className="adm-banner" style={{ background: "#fbf3fb", borderColor: "#ecd5ee", color: "#7a3b7f" }}><Info size={14} /><span><b>Computed from recorded orders.</b> This is a working estimate, not issued-invoice data; do not use these values for filing without checking them against your invoice ledger.</span></div>
      <ListCard
        query={query} onQuery={setQuery} count={rows.length}
        filters={<select className="adm-select-sm" aria-label="Customer type" value={type} onChange={(e) => setType(e.target.value)}><option>All customer types</option><option>B2B</option><option>B2C</option></select>}
      >
        <table>
          <thead><tr><th>Order</th><th>Date</th><th>Customer</th><th>Type</th><th>Taxable</th><th>CGST</th><th>SGST</th><th>IGST (alt.)</th><th>Invoice total</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td><span className="adm-order-link">{r.id}</span></td><td>{r.date}</td><td>{r.customer}</td><td><span className="adm-type">{r.kind}</span></td>
                <td>{formatMoneyWithPaise(r.taxable)}</td><td>{formatMoneyWithPaise(r.cgst)}</td><td>{formatMoneyWithPaise(r.sgst)}</td><td>{formatMoneyWithPaise(r.igst)}</td><td><b>{formatMoneyWithPaise(r.total)}</b></td>
              </tr>
            ))}
            {rows.length > 0 && (
              <tr className="adm-total-row"><td colSpan={4}>GRAND TOTAL · FILTERED ORDERS</td><td>{formatMoneyWithPaise(sum("taxable"))}</td><td>{formatMoneyWithPaise(sum("cgst"))}</td><td>{formatMoneyWithPaise(sum("sgst"))}</td><td>{formatMoneyWithPaise(sum("igst"))}</td><td>{formatMoney(sum("total"))}</td></tr>
            )}
          </tbody>
        </table>
      </ListCard>
      {toast}
    </>
  );
}
