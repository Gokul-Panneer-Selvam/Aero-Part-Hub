"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Bell, Boxes, Check, Plus } from "lucide-react";
import { useProducts, useUpdateStock } from "@aeroparthub/data";
import type { Product } from "@aeroparthub/types";
import { stockState } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, Modal, PageButton, Status, matches } from "@/components/ui";

function ThresholdForm({ product, onClose, onSave }: { product: Product; onClose: () => void; onSave: (stock: number, threshold: number) => void }) {
  const [stock, setStock] = useState(product.stock);
  const [threshold, setThreshold] = useState(product.threshold);
  const submit = (event: FormEvent) => { event.preventDefault(); onSave(stock, threshold); };
  return (
    <Modal title="Update stock threshold" onClose={onClose}>
      <form className="za-form-grid" onSubmit={submit}>
        <div className="za-field full"><label>Product</label><input readOnly value={product.name} /></div>
        <div className="za-field"><label>Current available</label><input type="number" min={0} value={stock} onChange={(e) => setStock(Number(e.target.value))} /></div>
        <div className="za-field"><label>Low-stock threshold</label><input type="number" min={1} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} /></div>
        <div className="za-field full"><PageButton primary>Save stock level <Check size={13} /></PageButton></div>
      </form>
    </Modal>
  );
}

export function Inventory() {
  const { data: products = [], isLoading } = useProducts();
  const update = useUpdateStock();
  const { toast, show } = useToast();
  const [editing, setEditing] = useState<Product | null>(null);
  const [query, setQuery] = useState("");
  const [state, setState] = useState("All");

  const lowest = products.filter((p) => stockState(p.stock, p.threshold) !== "Available").sort((a, b) => a.stock - b.stock)[0];
  const rows = products.filter((p) => matches(query, p.name, p.sku, p.brand) && (state === "All" || stockState(p.stock, p.threshold) === state));

  return (
    <>
      <Heading title="Stock levels" subtitle="Available stock and alert thresholds for every product. Changes apply to the storefront." actions={<Link className="adm-btn adm-btn-primary" href="/products?new=1"><Plus size={13} /> Add product</Link>} />
      {lowest && <div className="adm-banner"><Bell size={14} /><span>Low-stock alert: <strong>{lowest.name}</strong> has {lowest.stock} in stock, threshold {lowest.threshold}.</span><Link href="/alerts">Open alerts</Link></div>}
      <ListCard
        query={query} onQuery={setQuery} count={rows.length} loading={isLoading}
        filters={<select className="adm-select-sm" aria-label="Stock state" value={state} onChange={(e) => setState(e.target.value)}><option>All</option><option>Available</option><option>Low stock</option><option>Out of stock</option></select>}
      >
        <table>
          <thead><tr><th>Product</th><th>SKU</th><th>On hand</th><th>Threshold</th><th>State</th><th>Actions</th></tr></thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id}>
                <td><IconCell icon={<Boxes size={14} />} title={p.name} sub={p.brand} /></td>
                <td>{p.sku}</td>
                <td><strong>{p.stock}</strong> units</td>
                <td>{p.threshold}</td>
                <td><Status>{stockState(p.stock, p.threshold)}</Status></td>
                <td><div className="za-inline-actions">
                  <button className="adm-mini" onClick={() => update.mutate({ productId: p.id, stock: p.stock + 10 }, { onSuccess: () => show(`+10 units added to ${p.sku}.`) })}>+10</button>
                  <button className="adm-mini" onClick={() => setEditing(p)}>Edit threshold</button>
                </div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
      {editing && <ThresholdForm product={editing} onClose={() => setEditing(null)} onSave={(stock, threshold) => update.mutate({ productId: editing.id, stock, threshold }, { onSuccess: () => { setEditing(null); show("Stock level updated."); } })} />}
      {toast}
    </>
  );
}
