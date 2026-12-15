"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Bell, Boxes, Check, Plus } from "lucide-react";
import { useProducts, useUpdateStock } from "@aeroparthub/data";
import type { Product } from "@aeroparthub/types";
import { stockState } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, Modal, PageButton, Status, matches } from "@/components/ui";

function ThresholdForm({
  product,
  onClose,
  onSave,
}: {
  product: Product;
  onClose: () => void;
  onSave: (stock: number, threshold: number) => void;
}) {
  const [stock, setStock] = useState(String(product.stock));
  const [threshold, setThreshold] = useState(String(product.threshold));
  const [error, setError] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const s = Number(stock);
    const t = Number(threshold);
    if (!Number.isFinite(s) || s < 0 || !Number.isFinite(t) || t < 1) {
      setError("Enter a non-negative stock quantity and threshold of at least 1.");
      return;
    }
    onSave(s, t);
  };

  return (
    <Modal title="Update stock threshold" onClose={onClose} className="za-stock-modal">
      <p>
        Review stock count and alert threshold for <strong>{product.name}</strong> ({product.sku}).
      </p>
      <form className="za-form" onSubmit={submit}>
        <div className="za-field">
          <label>
            On-hand stock
            <input
              type="number"
              min={0}
              aria-invalid={Boolean(error)}
              value={stock}
              onChange={(e) => {
                setStock(e.target.value);
                setError("");
              }}
            />
          </label>
        </div>
        <div className="za-field">
          <label>
            Low-stock alert threshold
            <input
              type="number"
              min={1}
              aria-invalid={Boolean(error)}
              value={threshold}
              onChange={(e) => {
                setThreshold(e.target.value);
                setError("");
              }}
            />
          </label>
        </div>
        <small className="za-subtle">Changes apply immediately to storefront availability.</small>
        {error && <p className="za-stock-error">{error}</p>}
        <div className="za-modal-actions">
          <PageButton type="button" onClick={onClose}>
            Cancel
          </PageButton>
          <PageButton primary>
            <Check size={13} /> Save stock level
          </PageButton>
        </div>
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

  const lowest = products
    .filter((p) => stockState(p.stock, p.threshold) !== "Available")
    .sort((a, b) => a.stock - b.stock)[0];
  const rows = products.filter(
    (p) => matches(query, p.name, p.sku, p.brand) && (state === "All" || stockState(p.stock, p.threshold) === state)
  );

  return (
    <>
      <Heading
        group="Inventory"
        title="Stock levels"
        subtitle="Available warehouse units and alert thresholds across every SKU."
        actions={
          <Link className="za-btn primary" href="/products?new=1">
            <Plus size={13} /> Add product
          </Link>
        }
      />

      {lowest && (
        <div className="za-notice">
          <Bell size={14} />
          <span>
            Low-stock alert: <strong>{lowest.name}</strong> has {lowest.stock} units remaining (threshold {lowest.threshold}).{" "}
            <Link className="za-link" href="/alerts" style={{ marginLeft: 6 }}>
              Open alerts
            </Link>
          </span>
        </div>
      )}

      <ListCard
        query={query}
        onQuery={setQuery}
        count={rows.length}
        loading={isLoading}
        filters={
          <select
            className="za-filter-input"
            style={{ flex: "0 0 auto", minWidth: 140, minHeight: 34, padding: "0 10px" }}
            aria-label="Stock state"
            value={state}
            onChange={(e) => setState(e.target.value)}
          >
            <option>All</option>
            <option>Available</option>
            <option>Low stock</option>
            <option>Out of stock</option>
          </select>
        }
      >
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th>SKU</th>
              <th>On hand</th>
              <th>Reserved</th>
              <th>Available</th>
              <th>Threshold</th>
              <th>State</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id}>
                <td>
                  <IconCell icon={<Boxes size={14} />} title={p.name} sub={p.brand} />
                </td>
                <td>
                  <b>{p.sku}</b>
                </td>
                <td>
                  <strong>{p.stock}</strong> units
                </td>
                <td>0</td>
                <td>
                  <b>{p.stock}</b> units
                </td>
                <td>{p.threshold}</td>
                <td>
                  <Status>{stockState(p.stock, p.threshold)}</Status>
                </td>
                <td>
                  <div className="za-inline">
                    <button
                      className="za-mini"
                      onClick={() =>
                        update.mutate(
                          { productId: p.id, stock: p.stock + 10 },
                          { onSuccess: () => show(`+10 units added to ${p.sku}.`) }
                        )
                      }
                    >
                      +10
                    </button>
                    <button className="za-mini" onClick={() => setEditing(p)}>
                      Update stock
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>

      {editing && (
        <ThresholdForm
          product={editing}
          onClose={() => setEditing(null)}
          onSave={(stock, threshold) =>
            update.mutate(
              { productId: editing.id, stock, threshold },
              {
                onSuccess: () => {
                  setEditing(null);
                  show("Stock level updated.");
                },
              }
            )
          }
        />
      )}
      {toast}
    </>
  );
}
