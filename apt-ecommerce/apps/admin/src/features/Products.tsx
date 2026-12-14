"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Check, ChevronLeft, Plus } from "lucide-react";
import { useProducts, useSaveProduct } from "@aeroparthub/data";
import { LEGACY_CATEGORY_ORDER } from "@aeroparthub/mock-data";
import type { Product, ProductType } from "@aeroparthub/types";
import { formatMoney, formatMoneyWithPaise, productPhotoFile, stockState } from "@aeroparthub/utils";
import { STORE_URL } from "@/lib/config";
import { useToast } from "@/lib/useToast";
import { Heading, ListCard, LoadingBlock, matches, Modal, PageButton, Status } from "@/components/ui";

const CATEGORIES = LEGACY_CATEGORY_ORDER.filter((c) => c !== "Life's Deals");
const TYPE_BY_CATEGORY: Record<string, ProductType> = { Drones: "drone", Batteries: "battery", Motors: "motor", Chargers: "charger", "Power Modules": "module", "Technical Toys": "toy" };

function ProductForm({ product, onClose, onSave }: { product: Product | null; onClose: () => void; onSave: (p: Product) => void }) {
  const gst0 = product?.gstRate ?? 18;
  const [name, setName] = useState(product?.name ?? "");
  const [sku, setSku] = useState(product?.sku ?? "");
  const [category, setCategory] = useState(product?.category ?? CATEGORIES[0]);
  const [base, setBase] = useState(product ? String(product.basePrice ?? Math.round((product.price / (1 + gst0 / 100)) * 100) / 100) : "");
  const [gst, setGst] = useState(String(gst0));
  const [stock, setStock] = useState(product?.stock ?? 15);
  const [description, setDescription] = useState(product?.description ?? "");
  const [specs, setSpecs] = useState(product?.specs.map(([l, v]) => `${l}: ${v}`).join("\n") ?? "");
  const [error, setError] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const basePrice = Number(base);
    const gstRate = Number(gst);
    const parsedSpecs = specs.split("\n").map((l) => l.trim()).filter(Boolean).map((line): [string, string] => {
      const i = line.indexOf(":");
      return i > 0 ? [line.slice(0, i).trim(), line.slice(i + 1).trim()] : ["Specification", line];
    });
    if (!name.trim() || !sku.trim() || !(basePrice > 0) || !Number.isFinite(gstRate) || gstRate < 0 || gstRate > 100 || !description.trim() || !parsedSpecs.length) {
      return setError("Complete the name, SKU, description, specifications, base price and a valid GST rate.");
    }
    const price = Math.round((basePrice * (1 + gstRate / 100) + Number.EPSILON) * 100) / 100;
    onSave({
      rating: 0, reviews: 0, threshold: 5, brand: "AeroPartHub Select",
      ...(product ?? {}),
      id: product?.id ?? 0, name: name.trim(), sku: sku.trim().toUpperCase(), category, basePrice, gstRate, price,
      description: description.trim(), stock, specs: parsedSpecs,
      type: TYPE_BY_CATEGORY[category] ?? product?.type ?? "module",
    });
  };

  return (
    <Modal title={product ? "Edit product" : "Add a product"} onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field full"><label>Product name<input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Product name" /></label></div>
        <div className="za-field"><label>SKU<input required value={sku} onChange={(e) => setSku(e.target.value)} placeholder="SKU-001" /></label></div>
        <div className="za-field"><label>Category<select value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></label></div>
        <div className="za-field"><label>Base price before GST · INR<input required type="number" min="0.01" step="0.01" value={base} onChange={(e) => setBase(e.target.value)} /></label></div>
        <div className="za-field"><label>GST rate · %<input required type="number" min="0" max="100" step="0.01" value={gst} onChange={(e) => setGst(e.target.value)} /></label></div>
        <div className="za-field"><label>Available stock<input required type="number" min={0} value={stock} onChange={(e) => setStock(Number(e.target.value))} /></label></div>
        <div className="za-field full"><label>Product description<textarea required value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Shown on the customer product page." /></label></div>
        <div className="za-field full"><label>Specifications · one per line<textarea required value={specs} onChange={(e) => setSpecs(e.target.value)} placeholder={"Frame: 5-inch carbon fibre\nMotor KV: 1750KV"} /></label><small>Use “Name: value” for each specification.</small></div>
        <div className="za-notice full">Customer price with GST: <strong>{formatMoneyWithPaise(Math.max(0, Number(base) || 0) * (1 + (Number(gst) || 0) / 100))}</strong></div>
        {error && <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
        <PageButton primary>{product ? "Save product" : "Add to catalogue"} <Check size={13} /></PageButton>
      </form>
    </Modal>
  );
}

export function Products() {
  const { data: products = [], isLoading } = useProducts();
  const save = useSaveProduct();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All categories");
  const [editing, setEditing] = useState<Product | "new" | null>(null);
  const openNew = useSearchParams().get("new") === "1";
  useEffect(() => { if (openNew) setEditing("new"); }, [openNew]);

  const filtered = useMemo(() => products.filter((p) =>
    matches(query, p.name, p.brand, p.sku, p.specs.flat().join(" ")) && (category === "All categories" || p.category === category)
  ), [products, query, category]);

  return (
    <>
      <Heading title="Products" subtitle={`${products.length} product records · changes appear in the storefront`} actions={<button className="adm-btn adm-btn-primary" onClick={() => setEditing("new")}><Plus size={13} /> Add product</button>} />
      <ListCard
        query={query} onQuery={setQuery} count={filtered.length} loading={isLoading}
        filters={<select className="adm-select-sm" aria-label="Filter by category" value={category} onChange={(e) => setCategory(e.target.value)}><option>All categories</option>{[...new Set(products.map((p) => p.category))].map((c) => <option key={c}>{c}</option>)}</select>}
      >
        <table>
          <thead><tr><th>Product</th><th>SKU / category</th><th>Price</th><th>Stock</th><th>Storefront</th><th>Actions</th></tr></thead>
          <tbody>
            {filtered.map((p) => (
              <tr key={p.id}>
                <td><span className="adm-cust"><span className="adm-thumb adm-photo"><img src={`/images/${productPhotoFile(p)}`} alt="" /></span><span><Link href={`/products/${p.id}`}><b>{p.name}</b></Link><small className="adm-sub">{p.brand}{p.bestSeller ? " · Best seller" : ""}</small></span></span></td>
                <td><b>{p.sku}</b><small className="adm-sub">{p.category}</small></td>
                <td>{formatMoney(p.price)}{p.original && <small className="adm-sub">Was {formatMoney(p.original)}</small>}</td>
                <td><Status>{stockState(p.stock, p.threshold)}</Status><small className="adm-sub">{p.stock} units</small></td>
                <td><Status>{p.preOrder ? "Pre-order" : "Published"}</Status></td>
                <td><span className="adm-head-actions"><button className="adm-mini" onClick={() => setEditing(p)}>Edit</button><a className="adm-mini" href={`${STORE_URL}/products/${p.id}`} target="_blank" rel="noopener noreferrer">Preview</a></span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
      {editing && (
        <ProductForm
          product={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSave={(p) => save.mutate(p, { onSuccess: () => { setEditing(null); show(p.id ? "Product updated in the catalogue." : "Product added to the catalogue."); } })}
        />
      )}
      {toast}
    </>
  );
}

export function ProductDetail({ productId }: { productId: string }) {
  const { data: products = [], isLoading } = useProducts();
  const save = useSaveProduct();
  const { toast, show } = useToast();
  const [editing, setEditing] = useState(false);
  const product = products.find((p) => String(p.id) === productId);
  if (isLoading) return <LoadingBlock />;
  if (!product) return <div className="za-empty"><strong>Product {productId} not found.</strong><div style={{ marginTop: 12 }}><Link className="adm-btn" href="/products">Back to products</Link></div></div>;

  const gstRate = product.gstRate ?? 18;
  const base = product.basePrice ?? Math.round((product.price / (1 + gstRate / 100)) * 100) / 100;
  const gst = Math.round((product.price - base) * 100) / 100;
  const state = stockState(product.stock, product.threshold);
  const Field = ({ label, children }: { label: string; children: React.ReactNode }) => <div><small>{label}</small><b>{children}</b></div>;

  return (
    <>
      <Heading title="Products" subtitle="Every product record, including drafts not yet listed for sale." />
      <Link className="za-back-link" href="/products"><ChevronLeft size={14} /> Back to products</Link>

      <section className="adm-card adm-prod-head">
        <span className="adm-prod-photo"><img src={`/images/${productPhotoFile(product)}`} alt="" /></span>
        <div>
          <div className="adm-chips"><span className="adm-chip">{product.category}</span><span className="adm-chip">{product.brand}</span></div>
          <h2>{product.name}</h2>
          <small>SKU {product.sku} · Product ID {product.id}</small>
        </div>
        <div className="adm-head-actions">
          <Status>{product.preOrder ? "Pre-order" : "On sale"}</Status>
          <button className="adm-btn" onClick={() => setEditing(true)}>Edit product</button>
          <a className="adm-btn" href={`${STORE_URL}/products/${product.id}`} target="_blank" rel="noopener noreferrer">Preview</a>
        </div>
      </section>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Product images &amp; overview</h2><small>Customer-facing product content</small></div></div>
        <div className="adm-card-body adm-prod-overview">
          <div className="adm-prod-gallery"><img src={`/images/${productPhotoFile(product)}`} alt={product.name} /></div>
          <div>
            <Status>{state}</Status>
            <h3>Product description</h3>
            <p>{product.description}</p>
            <h3>Key features</h3>
            <ul>{product.specs.slice(0, 4).map(([l, v]) => <li key={l}><b>{l}:</b> {v}</li>)}</ul>
          </div>
        </div>
      </section>

      <div className="adm-grid-2 adm-equal" style={{ marginTop: 14 }}>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Price &amp; inventory</h2><small>Current product and stock values</small></div></div>
          <div className="adm-card-body">
            <div className="adm-price-tile"><small>Customer price · including GST</small><strong>{formatMoneyWithPaise(product.price)}</strong></div>
            <div className="adm-kv" style={{ marginTop: 14 }}>
              <Field label="Base price">{formatMoneyWithPaise(base)}</Field><Field label="On-hand stock">{product.stock} units</Field>
              <Field label="Low-stock threshold">{product.threshold} units</Field><Field label="Sale status">{product.preOrder ? "Pre-order" : "On sale"}</Field>
            </div>
          </div>
        </section>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>GST breakdown</h2><small>Tax split for catalogue pricing</small></div><span className="adm-chip">{gstRate}% demo rate</span></div>
          <div className="adm-card-body adm-kv">
            <Field label="Base price · before tax">{formatMoneyWithPaise(base)}</Field><Field label={`Total GST · ${gstRate}%`}>{formatMoneyWithPaise(gst)}</Field>
            <Field label="Intra-state · CGST + SGST">{formatMoneyWithPaise(gst / 2)} + {formatMoneyWithPaise(gst / 2)}</Field><Field label="Inter-state · IGST">{formatMoneyWithPaise(gst)}</Field>
            <div style={{ gridColumn: "1 / -1" }}><small>Illustrative rate used for this demo — confirm the applicable HSN and rate before invoicing.</small></div>
          </div>
        </section>
      </div>

      <section className="adm-card adm-table-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Specifications</h2><small>Technical attributes saved with this product</small></div></div>
        <div className="adm-table-wrap"><table>
          <thead><tr><th>Specification</th><th>Value</th></tr></thead>
          <tbody>{product.specs.map(([l, v]) => <tr key={l}><td>{l}</td><td>{v}</td></tr>)}</tbody>
        </table></div>
      </section>

      <div className="adm-grid-2 adm-equal" style={{ marginTop: 14 }}>
        <section className="adm-card"><div className="adm-card-head"><div><h2>Compliance, safety &amp; documentation</h2><small>Customer guidance, not a certification of regulatory approval</small></div></div>
          <div className="adm-card-body adm-kv"><Field label="DGCA &amp; operating guidance">Check current DGCA guidance, airspace restrictions and local permissions before flying.</Field><Field label="Safety &amp; care">Follow manufacturer instructions and verify component compatibility before assembly or use.</Field></div></section>
        <section className="adm-card"><div className="adm-card-head"><div><h2>Delivery, warranty &amp; replacement</h2><small>Customer-facing service information</small></div></div>
          <div className="adm-card-body adm-kv"><Field label="Delivery">Standard DTDC shipping across serviceable Indian pincodes.</Field><Field label="Replacement support">If an item arrives damaged or has a covered issue, contact support for guidance on the replacement process.</Field></div></section>
      </div>

      {editing && <ProductForm product={product} onClose={() => setEditing(false)} onSave={(p) => save.mutate(p, { onSuccess: () => { setEditing(false); show("Product updated in the catalogue."); } })} />}
      {toast}
    </>
  );
}
