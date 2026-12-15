"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Check, Download, Info, Layers3, Plus, Search, Truck, Upload } from "lucide-react";
import { useImportProducts, useIncomingStock, useProducts, useRecordIncomingStock } from "@aeroparthub/data";
import type { Product } from "@aeroparthub/types";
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
        group="Inventory"
        title="Bulk upload"
        subtitle="Import products from CSV. Every row is validated for SKU uniqueness, GST slab, and schema before saving."
        actions={
          <PageButton
            soft
            onClick={() => {
              setText(BULK_CSV_SAMPLE);
              setResult(null);
            }}
          >
            <Download size={13} /> CSV template
          </PageButton>
        }
      />

      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>1 · Catalogue sheet</h2>
              <small>Columns: name, sku, category, basePrice, gstRate, stock, description, specs (separate specs with |)</small>
            </div>
            <span className="za-pill neutral">CSV / Excel</span>
          </div>
          <div className="za-card-body">
            <div className="za-field">
              <label>
                Product CSV payload
                <textarea
                  style={{ minHeight: 175, fontFamily: "ui-monospace, monospace", fontSize: 11 }}
                  value={text}
                  onChange={(e) => {
                    setText(e.target.value);
                    setResult(null);
                  }}
                  placeholder="name,sku,category,basePrice,gstRate,stock,description,specs"
                />
              </label>
            </div>
            <div className="za-inline" style={{ marginTop: 12 }}>
              <PageButton
                soft
                onClick={() => {
                  setText(BULK_CSV_SAMPLE);
                  setResult(null);
                }}
              >
                <Upload size={13} /> Load sample
              </PageButton>
              <PageButton primary onClick={validate}>
                Validate rows
              </PageButton>
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>2 · Product images archive</h2>
              <small>Optional ZIP bundle matched automatically by SKU filename</small>
            </div>
            <span className="za-pill neutral">ZIP</span>
          </div>
          <div className="za-card-body">
            <div className="za-upload-drop">
              <Upload size={20} color="#1764d7" />
              <strong>Upload images ZIP bundle</strong>
              <small>
                Name JPEG, PNG, or WebP files by SKU (e.g. APH-BAT-6S.webp). Matched automatically during import.
              </small>
              <input type="file" accept=".zip,image/*" aria-label="Upload product images archive" />
            </div>
          </div>
        </section>
      </div>

      {result && (
        <section className="za-card" style={{ marginTop: 14 }}>
          <div className="za-card-head">
            <div>
              <h2>Validation report</h2>
              <small>
                {result.rows.length} valid row(s) · {result.errors.length} error(s)
              </small>
            </div>
            <span className={`za-pill ${result.errors.length ? "warn" : "good"}`}>
              {result.errors.length ? "Needs fixes" : "Ready to import"}
            </span>
          </div>
          <div className="za-card-body">
            {result.errors.length > 0 && (
              <ul style={{ color: "#a0494b", fontSize: 11, listStyle: "disc", paddingLeft: 18, margin: "0 0 12px" }}>
                {result.errors.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            )}
            {result.rows.length > 0 && result.errors.length === 0 && (
              <PageButton
                primary
                onClick={() =>
                  importer.mutate(result.rows, {
                    onSuccess: (n) => {
                      show(`${n} products imported.`);
                      setText("");
                      setResult(null);
                    },
                  })
                }
              >
                <Check size={13} /> Import {result.rows.length} valid row(s)
              </PageButton>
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
  const [pickerQuery, setPickerQuery] = useState("");
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [query, setQuery] = useState("");
  const [quantity, setQuantity] = useState("10");
  const [supplier, setSupplier] = useState("");

  const rows = history.filter((h) => matches(query, h.productName, h.supplier));
  const candidateProducts = products.filter((p) => matches(pickerQuery, p.name, p.sku, p.brand)).slice(0, 12);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const target = selectedProduct ?? products[0];
    if (!target || !(Number(quantity) > 0) || !supplier.trim()) {
      return show("Select a product, quantity above zero, and supplier.");
    }
    record.mutate(
      { productId: target.id, quantity: Number(quantity), supplier: supplier.trim() },
      {
        onSuccess: (r) => {
          show(`${r.quantity} units added to ${r.productName}.`);
          setSupplier("");
          setAdding(false);
        },
      }
    );
  };

  return (
    <>
      <Heading
        group="Inventory"
        title="Incoming stock"
        subtitle="Record inbound supplier shipments. Warehouse stock counts update on receipt."
        actions={
          <PageButton
            primary
            onClick={() => {
              setSelectedProduct(products[0] ?? null);
              setPickerQuery("");
              setAdding(true);
            }}
          >
            <Plus size={13} /> Add incoming stock
          </PageButton>
        }
      />

      <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
        <table>
          <thead>
            <tr>
              <th>Received date</th>
              <th>Product</th>
              <th>Supplier</th>
              <th>Quantity</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((h) => (
              <tr key={h.id}>
                <td>{h.at}</td>
                <td>
                  <IconCell icon={<Truck size={14} />} title={h.productName} />
                </td>
                <td>{h.supplier}</td>
                <td>
                  <b>+{h.quantity} units</b>
                </td>
                <td>
                  <Status>Received</Status>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>

      {adding && (
        <Modal title="Record incoming shipment" onClose={() => setAdding(false)} className="za-incoming-picker">
          <form className="za-form" onSubmit={submit}>
            <div className="za-field">
              <label>
                Search catalogue product
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <Search size={13} color="#768295" />
                  <input
                    value={pickerQuery}
                    onChange={(e) => setPickerQuery(e.target.value)}
                    placeholder="Type SKU or product name..."
                  />
                </div>
              </label>
            </div>
            <div className="za-incoming-picker-results">
              {candidateProducts.map((p) => {
                const active = selectedProduct?.id === p.id;
                return (
                  <button
                    type="button"
                    key={p.id}
                    onClick={() => setSelectedProduct(p)}
                    style={active ? { borderColor: "#1764d7", background: "#f2f7ff" } : undefined}
                  >
                    <span>
                      <b style={{ display: "block", fontSize: 11 }}>{p.name}</b>
                      <small style={{ color: "#768295", fontSize: 10 }}>
                        {p.sku} · {p.stock} on hand
                      </small>
                    </span>
                    <Status>{stockState(p.stock, p.threshold)}</Status>
                  </button>
                );
              })}
            </div>
            <div className="za-form-grid" style={{ marginTop: 12 }}>
              <div className="za-field">
                <label>
                  Quantity received
                  <input type="number" min={1} value={quantity} onChange={(e) => setQuantity(e.target.value)} />
                </label>
              </div>
              <div className="za-field">
                <label>
                  Supplier
                  <input
                    required
                    value={supplier}
                    onChange={(e) => setSupplier(e.target.value)}
                    placeholder="Supplier name"
                  />
                </label>
              </div>
            </div>
            <div className="za-modal-actions">
              <PageButton type="button" onClick={() => setAdding(false)}>
                Cancel
              </PageButton>
              <PageButton primary>
                <Check size={13} /> Mark received
              </PageButton>
            </div>
          </form>
        </Modal>
      )}
      {toast}
    </>
  );
}

const ALERT_TABS = ["Action needed", "Incoming order created", "Fulfilled"] as const;

export function Alerts() {
  const { data: products = [], isLoading } = useProducts();
  const [incomingOrders, setIncomingOrders] = useState<Record<number, { quantity: number; expected: string }>>({});
  const [fulfilledIds, setFulfilledIds] = useState<number[]>([]);
  const [draftProduct, setDraftProduct] = useState<Product | null>(null);
  const [poQty, setPoQty] = useState("20");
  const [poExpected, setPoExpected] = useState(new Date(Date.now() + 5 * 86_400_000).toISOString().slice(0, 10));
  const [tab, setTab] = useState<(typeof ALERT_TABS)[number]>("Action needed");
  const [query, setQuery] = useState("");
  const { toast, show } = useToast();

  const alerts = products
    .filter((p) => stockState(p.stock, p.threshold) !== "Available")
    .sort((a, b) => a.stock - b.stock);
  const open = alerts.filter((a) => !incomingOrders[a.id] && !fulfilledIds.includes(a.id));
  const ordered = alerts.filter((a) => incomingOrders[a.id] && !fulfilledIds.includes(a.id));
  const done = alerts.filter((a) => fulfilledIds.includes(a.id));
  const rows = (tab === "Action needed" ? open : tab === "Incoming order created" ? ordered : done).filter((p) =>
    matches(query, p.name, p.sku)
  );

  return (
    <>
      <Heading
        group="Inventory"
        title="Stock alerts"
        subtitle="Low-stock and out-of-stock SKUs requiring purchase orders or replenishment."
      />
      <div className="za-card" style={{ marginBottom: 14, padding: "12px 16px" }}>
        <Tabs
          tabs={ALERT_TABS}
          value={tab}
          onChange={setTab}
          counts={{
            "Action needed": open.length,
            "Incoming order created": ordered.length,
            Fulfilled: done.length,
          }}
        />
      </div>

      <ListCard query={query} onQuery={setQuery} count={rows.length} loading={isLoading}>
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th>On hand</th>
              <th>Reserved</th>
              <th>Available</th>
              <th>Threshold</th>
              <th>Incoming order</th>
              <th>State</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => {
              const incoming = incomingOrders[p.id];
              return (
                <tr key={p.id}>
                  <td>
                    <IconCell icon={<Layers3 size={14} />} title={p.name} sub={p.sku} />
                  </td>
                  <td>{p.stock}</td>
                  <td>0</td>
                  <td>{p.stock}</td>
                  <td>{p.threshold}</td>
                  <td>
                    {incoming ? (
                      <span>
                        <b>+{incoming.quantity}</b> due {incoming.expected}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>
                    <Status>{stockState(p.stock, p.threshold)}</Status>
                  </td>
                  <td>
                    <div className="za-inline">
                      {tab === "Action needed" && (
                        <button
                          className="za-mini"
                          onClick={() => {
                            setDraftProduct(p);
                            setPoQty(String(Math.max(10, p.threshold * 3)));
                          }}
                        >
                          Create incoming order
                        </button>
                      )}
                      {tab === "Incoming order created" && (
                        <button
                          className="za-mini"
                          onClick={() => {
                            setFulfilledIds((ids) => [...ids, p.id]);
                            show(`Incoming stock order for ${p.sku} marked fulfilled.`);
                          }}
                        >
                          Mark fulfilled
                        </button>
                      )}
                      <Link className="za-mini" href="/incoming-stock">
                        Incoming stock
                      </Link>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </ListCard>

      {draftProduct && (
        <Modal title="Create incoming purchase order" onClose={() => setDraftProduct(null)}>
          <form
            className="za-form-grid"
            onSubmit={(e) => {
              e.preventDefault();
              const q = Number(poQty);
              if (!(q > 0)) return;
              setIncomingOrders((prev) => ({
                ...prev,
                [draftProduct.id]: { quantity: q, expected: poExpected },
              }));
              show(`Incoming purchase order created for ${draftProduct.sku} (${q} units).`);
              setDraftProduct(null);
            }}
          >
            <div className="za-field full">
              <label>
                Product
                <input readOnly value={`${draftProduct.name} · ${draftProduct.sku}`} />
              </label>
            </div>
            <div className="za-field">
              <label>
                Order quantity
                <input type="number" min={1} required value={poQty} onChange={(e) => setPoQty(e.target.value)} />
              </label>
            </div>
            <div className="za-field">
              <label>
                Expected arrival
                <input
                  type="date"
                  required
                  value={poExpected}
                  onChange={(e) => setPoExpected(e.target.value)}
                />
              </label>
            </div>
            <div className="za-modal-actions">
              <PageButton type="button" onClick={() => setDraftProduct(null)}>
                Cancel
              </PageButton>
              <PageButton primary>
                <Check size={13} /> Create incoming order
              </PageButton>
            </div>
          </form>
        </Modal>
      )}
      {toast}
    </>
  );
}

export function Demand() {
  const { data: products = [], isLoading } = useProducts();
  const [query, setQuery] = useState("");
  const report = demandReport(products).filter((r) => matches(query, r.product.name, r.product.sku));
  const fastest = [...report].sort((a, b) => b.velocity - a.velocity).slice(0, 8);
  const topRated = [...products]
    .filter((p) => matches(query, p.name, p.sku))
    .sort((a, b) => b.reviews - a.reviews)
    .slice(0, 8);
  const preSales = products.filter((p) => p.preOrder && matches(query, p.name, p.sku));

  return (
    <div className="za-demand-sections">
      <Heading
        group="Inventory"
        title="Demand intelligence"
        subtitle="Sales velocity, stock cover runway, customer watchlists, and active pre-sale demand."
      />

      <div className="za-notice">
        <Info size={14} />
        <span>
          Reorder recommendations combine rolling daily unit velocity with current warehouse stock cover.
        </span>
      </div>

      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Highest sales velocity</h2>
              <small>Units per day &amp; estimated stock cover</small>
            </div>
          </div>
          <div className="za-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th>On hand</th>
                  <th>Velocity/day</th>
                  <th>Cover</th>
                  <th>Reorder</th>
                </tr>
              </thead>
              <tbody>
                {fastest.map((r) => (
                  <tr key={r.product.id}>
                    <td>
                      <IconCell icon={<Layers3 size={14} />} title={r.product.name} sub={r.product.sku} />
                    </td>
                    <td>{r.product.stock}</td>
                    <td>{r.velocity}</td>
                    <td>{r.daysOfCover}d</td>
                    <td>{r.reorder > 0 ? <Status>{`Order ${r.reorder}`}</Status> : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Most reviewed &amp; wishlisted</h2>
              <small>High customer demand signals</small>
            </div>
          </div>
          <div className="za-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Reviews</th>
                  <th>Rating</th>
                  <th>Stock</th>
                </tr>
              </thead>
              <tbody>
                {topRated.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <IconCell icon={<Layers3 size={14} />} title={p.name} sub={p.sku} />
                    </td>
                    <td>{p.reviews}</td>
                    <td>★ {p.rating}</td>
                    <td>{p.stock}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <ListCard
        query={query}
        onQuery={setQuery}
        count={preSales.length}
        loading={isLoading}
        empty={
          <div className="za-empty">
            <strong>No active pre-sale products</strong>
            <small>Products marked Pre-order appear here with target inventory cover.</small>
          </div>
        }
      >
        <table>
          <thead>
            <tr>
              <th>Pre-sale product</th>
              <th>Category</th>
              <th>On hand</th>
              <th>Threshold</th>
            </tr>
          </thead>
          <tbody>
            {preSales.map((p) => (
              <tr key={p.id}>
                <td>
                  <IconCell icon={<Layers3 size={14} />} title={p.name} sub={p.sku} />
                </td>
                <td>{p.category}</td>
                <td>{p.stock}</td>
                <td>{p.threshold}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
    </div>
  );
}
