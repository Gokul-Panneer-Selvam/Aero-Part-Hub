"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Check, Download, Layers3, Plus, Truck, Upload } from "lucide-react";
import { useImportProducts, useIncomingStock, useProducts, useRecordIncomingStock } from "@aeroparthub/data";
import { BULK_CSV_SAMPLE, demandReport, parseProductCsv, stockState } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, Modal, PageButton, Status, Tabs, matches } from "@/components/ui";

export function BulkUpload() {
  const { data: products = [] } = useProducts();
  const importer = useImportProducts();
  const { toast, show } = useToast();
  const [text, setText] = useState("");
  const [result, setResult] = useState<ReturnType<typeof parseProductCsv> | null>(null);
  const validate = () => setResult(parseProductCsv(text, products.map((p) => p.sku)));
  return (
    <>
      <Heading
        title="Bulk upload" subtitle="Import products from a CSV file. Rows are validated before anything is imported."
        actions={<button className="adm-btn" onClick={() => { setText(BULK_CSV_SAMPLE); setResult(null); }}><Download size={13} /> CSV template</button>}
      />
      <section className="adm-card">
        <div className="adm-card-head"><div><h2>1 · Catalogue file</h2><small>Columns: name, sku, category, basePrice, gstRate, stock, description, specs (separate specs with |)</small></div><span className="adm-tag">CSV</span></div>
        <div className="adm-card-body">
          <div className="za-field"><label>Product CSV</label><textarea style={{ minHeight: 170, fontFamily: "monospace", fontSize: 11 }} value={text} onChange={(e) => { setText(e.target.value); setResult(null); }} placeholder="name,sku,category,basePrice,gstRate,stock,description,specs" /></div>
          <div className="za-inline-actions" style={{ marginTop: 12 }}>
            <PageButton onClick={() => { setText(BULK_CSV_SAMPLE); setResult(null); }} icon={<Upload size={13} />}>Load sample</PageButton>
            <PageButton primary onClick={validate}>Validate rows</PageButton>
          </div>
        </div>
      </section>
      {result && (
        <section className="adm-card" style={{ marginTop: 14 }}>
          <div className="adm-card-head"><div><h2>Validation report</h2><small>{result.rows.length} valid row(s), {result.errors.length} error(s)</small></div><span className={`adm-chip ${result.errors.length ? "warn" : ""}`}>{result.errors.length ? "Needs fixes" : "Ready to import"}</span></div>
          <div className="adm-card-body">
            {result.errors.length > 0 && <ul style={{ color: "#a0494b", fontSize: 12, listStyle: "disc", paddingLeft: 18 }}>{result.errors.map((e) => <li key={e}>{e}</li>)}</ul>}
            {result.rows.length > 0 && result.errors.length === 0 && (
              <PageButton primary onClick={() => importer.mutate(result.rows, { onSuccess: (n) => { show(`${n} products imported.`); setText(""); setResult(null); } })}>Import {result.rows.length} products</PageButton>
            )}
          </div>
        </section>
      )}
      {toast}
    </>
  );
}

export function IncomingStock() {
  const { data: products = [] } = useProducts();
  const { data: history = [], isLoading } = useIncomingStock();
  const record = useRecordIncomingStock();
  const { toast, show } = useToast();
  const [adding, setAdding] = useState(false);
  const [query, setQuery] = useState("");
  const [productId, setProductId] = useState(0);
  const [quantity, setQuantity] = useState("10");
  const [supplier, setSupplier] = useState("");
  const rows = history.filter((h) => matches(query, h.productName, h.supplier));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const id = productId || products[0]?.id;
    if (!id || !(Number(quantity) > 0) || !supplier.trim()) return show("Choose a product, a quantity above zero and a supplier.");
    record.mutate({ productId: id, quantity: Number(quantity), supplier: supplier.trim() }, { onSuccess: (r) => { show(`${r.quantity} units added to ${r.productName}.`); setSupplier(""); setAdding(false); } });
  };
  return (
    <>
      <Heading title="Incoming stock" subtitle="Record deliveries from suppliers. Stock levels update immediately." actions={<button className="adm-btn adm-btn-primary" onClick={() => setAdding(true)}><Plus size={13} /> Add incoming stock</button>} />
      <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
        <table>
          <thead><tr><th>Date</th><th>Product</th><th>Supplier</th><th>Quantity</th><th>Status</th></tr></thead>
          <tbody>{rows.map((h) => <tr key={h.id}><td>{h.at}</td><td><IconCell icon={<Truck size={14} />} title={h.productName} /></td><td>{h.supplier}</td><td><b>+{h.quantity}</b></td><td><Status>Received</Status></td></tr>)}</tbody>
        </table>
      </ListCard>
      {adding && (
        <Modal title="Add incoming stock" onClose={() => setAdding(false)}>
          <form className="za-form-grid" onSubmit={submit}>
            <div className="za-field full"><label>Product</label><select value={productId || products[0]?.id || 0} onChange={(e) => setProductId(Number(e.target.value))}>{products.map((p) => <option key={p.id} value={p.id}>{p.name} · {p.stock} on hand</option>)}</select></div>
            <div className="za-field"><label>Quantity received</label><input type="number" min={1} value={quantity} onChange={(e) => setQuantity(e.target.value)} /></div>
            <div className="za-field"><label>Supplier</label><input value={supplier} onChange={(e) => setSupplier(e.target.value)} placeholder="Supplier name" /></div>
            <div className="za-field full"><PageButton primary>Record incoming stock <Check size={13} /></PageButton></div>
          </form>
        </Modal>
      )}
      {toast}
    </>
  );
}

const ALERT_TABS = ["Action needed", "Acknowledged"] as const;

export function Alerts() {
  const { data: products = [], isLoading } = useProducts();
  const [acknowledged, setAcknowledged] = useState<number[]>([]);
  const [tab, setTab] = useState<(typeof ALERT_TABS)[number]>("Action needed");
  const [query, setQuery] = useState("");
  const { toast, show } = useToast();
  const alerts = products.filter((p) => stockState(p.stock, p.threshold) !== "Available").sort((a, b) => a.stock - b.stock);
  const open = alerts.filter((a) => !acknowledged.includes(a.id));
  const done = alerts.filter((a) => acknowledged.includes(a.id));
  const rows = (tab === "Action needed" ? open : done).filter((p) => matches(query, p.name, p.sku));
  return (
    <>
      <Heading title="Alerts" subtitle="Low-stock and out-of-stock products that need a decision." />
      <Tabs tabs={ALERT_TABS} value={tab} onChange={setTab} counts={{ "Action needed": open.length, Acknowledged: done.length }} />
      <div style={{ marginTop: 12 }}>
        <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
          <table>
            <thead><tr><th>Product</th><th>On hand</th><th>Threshold</th><th>State</th><th>Actions</th></tr></thead>
            <tbody>{rows.map((p) => (
              <tr key={p.id}>
                <td><IconCell icon={<Layers3 size={14} />} title={p.name} sub={p.sku} /></td><td>{p.stock}</td><td>{p.threshold}</td><td><Status>{stockState(p.stock, p.threshold)}</Status></td>
                <td><div className="za-inline-actions"><Link className="adm-mini" href="/incoming-stock">Record stock</Link>{tab === "Action needed" && <button className="adm-mini" onClick={() => { setAcknowledged((a) => [...a, p.id]); show(`Alert for ${p.sku} acknowledged.`); }}>Acknowledge</button>}</div></td>
              </tr>
            ))}</tbody>
          </table>
        </ListCard>
      </div>
      {toast}
    </>
  );
}

export function Demand() {
  const { data: products = [], isLoading } = useProducts();
  const [query, setQuery] = useState("");
  const rows = demandReport(products).filter((r) => matches(query, r.product.name, r.product.sku)).slice(0, 30);
  return (
    <>
      <Heading title="Demand" subtitle="Estimated sales velocity, days of cover and reorder suggestions (modelled from popularity until live sales data exists)." />
      <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
        <table>
          <thead><tr><th>Product</th><th>On hand</th><th>Velocity / day</th><th>Days of cover</th><th>Reorder suggestion</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.product.id}><td><IconCell icon={<Layers3 size={14} />} title={r.product.name} sub={r.product.sku} /></td><td>{r.product.stock}</td><td>{r.velocity}</td><td>{r.daysOfCover}</td><td>{r.reorder > 0 ? <Status>{`Order ${r.reorder}`}</Status> : "—"}</td></tr>)}</tbody>
        </table>
      </ListCard>
    </>
  );
}
