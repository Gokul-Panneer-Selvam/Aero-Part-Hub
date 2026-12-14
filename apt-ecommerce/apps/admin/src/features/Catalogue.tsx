"use client";

import { useState } from "react";
import Link from "next/link";
import { ExternalLink, Layers3, Pencil, Plus, Tag } from "lucide-react";
import { useCategoryEntries, useProducts, useSaveCategoryEntry, useStoreCatalog } from "@aeroparthub/data";
import { brandSummary, errorMessage } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { STORE_URL } from "@/lib/config";
import { Heading, IconCell, ListCard, LoadingBlock, matches, Modal, PageButton } from "@/components/ui";

type EntryForm = { id?: string; parent: string | null; name: string; description: string; custom: boolean; locked: boolean };

function CategoryModal({ initial, parents, onClose, onSave, saving, error }: { initial: EntryForm; parents: string[]; onClose: () => void; onSave: (f: EntryForm) => void; saving: boolean; error: string }) {
  const [form, setForm] = useState(initial);
  const sub = form.parent !== null;
  return (
    <Modal title={initial.id ? `Edit ${sub ? "sub-category" : "category"}` : `Add ${sub ? "a sub-category" : "a category"}`} onClose={onClose}>
      <form className="za-form-grid" onSubmit={(e) => { e.preventDefault(); onSave(form); }}>
        {sub && (
          <div className="za-field full"><label>Parent category<select value={form.parent ?? ""} disabled={!!initial.id} onChange={(e) => setForm({ ...form, parent: e.target.value })}>{parents.map((p) => <option key={p}>{p}</option>)}</select></label></div>
        )}
        <div className="za-field full">
          <label>{sub ? "Sub-category name" : "Category name"}<input required maxLength={80} value={form.name} disabled={form.locked} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          {form.locked && <small>Built-in names are fixed because storefront links and filters use them. You can still change the description.</small>}
        </div>
        <div className="za-field full">
          <label>Description<textarea maxLength={500} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Shown to customers on the category page and used to help them choose." /></label>
          <small>{form.description.length}/500 characters</small>
        </div>
        {error && <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
        <PageButton primary>{saving ? "Saving…" : initial.id ? "Save changes" : sub ? "Add sub-category" : "Add category"}</PageButton>
      </form>
    </Modal>
  );
}

export function Categories() {
  const { categorySections, isLoading } = useStoreCatalog();
  const { data: entries = [] } = useCategoryEntries();
  const saveEntry = useSaveCategoryEntry();
  const { toast, show } = useToast();
  const [activeName, setActiveName] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<EntryForm | null>(null);
  const [error, setError] = useState("");
  if (isLoading) return <LoadingBlock />;

  const byId = new Map(entries.map((e) => [e.id, e]));
  const catId = (name: string) => `cat:${name}`;
  const subId = (key: string) => `sub:${key}`; // item.key is unique even when two groups share a label
  // built-in categories, with any description staff have edited, then the ones staff added
  const sections = [
    ...categorySections.map((s) => ({ name: s.name, description: byId.get(catId(s.name))?.description ?? s.description, custom: false, id: catId(s.name), products: s.products, base: s.items.filter((i) => i.subcategory).map((i) => ({ id: subId(i.key), label: i.label, description: byId.get(subId(i.key))?.description ?? "", custom: false })) })),
    ...entries.filter((e) => e.custom && e.parent === null).map((e) => ({ name: e.name, description: e.description, custom: true, id: e.id, products: [] as typeof categorySections[number]["products"], base: [] as { id: string; label: string; description: string; custom: boolean }[] })),
  ].map((s) => ({ ...s, subs: [...s.base, ...entries.filter((e) => e.custom && e.parent === s.name).map((e) => ({ id: e.id, label: e.name, description: e.description, custom: true }))] }));

  const active = sections.find((s) => s.name === activeName) ?? sections[0];
  const shown = sections.filter((s) => matches(query, s.name, ...s.subs.map((x) => x.label)));
  const parents = sections.map((s) => s.name);

  const submit = (f: EntryForm) => {
    setError("");
    saveEntry.mutate({ id: f.id, parent: f.parent, name: f.name, description: f.description, custom: f.custom }, {
      onSuccess: () => { setEditing(null); show(f.id ? "Saved." : "Added."); if (!f.parent && !f.id) setActiveName(f.name.trim()); },
      onError: (e) => setError(errorMessage(e)),
    });
  };
  const open = (form: EntryForm) => { setError(""); setEditing(form); };

  return (
    <>
      <Heading
        title="Categories & sub-categories"
        subtitle="Category templates drive what customers see in the storefront navigation."
        actions={<><Link className="adm-btn" href="/products">Products</Link><button className="adm-btn adm-btn-primary" onClick={() => open({ parent: null, name: "", description: "", custom: true, locked: false })}><Plus size={13} /> Add category</button></>}
      />
      <div className="adm-split">
        <aside className="adm-card adm-cat-list">
          <div className="adm-card-head"><div><small>CATALOGUE STRUCTURE</small><h2>Product categories</h2></div></div>
          <div className="adm-table-tools"><label className="adm-filter" style={{ minWidth: 0, width: "100%" }}><input placeholder="Find a category" aria-label="Find a category" value={query} onChange={(e) => setQuery(e.target.value)} /></label></div>
          <ul>
            {shown.map((s) => (
              <li key={s.id}>
                <button className={active?.name === s.name ? "active" : ""} onClick={() => setActiveName(s.name)}>
                  <span className="adm-thumb"><Layers3 size={14} /></span>
                  <span><b>{s.name}</b><small className="adm-sub">{s.products.length} products · {s.subs.length} sub-categories</small></span>
                </button>
              </li>
            ))}
            {shown.length === 0 && <li className="adm-empty-line">No category matches “{query}”.</li>}
          </ul>
        </aside>
        {active && (
          <section className="adm-cat-detail">
            <div className="adm-card">
              <div className="adm-card-head">
                <div><small>CATEGORY</small><h2>{active.name}</h2><small>{active.description || "No description yet."}</small></div>
                <span className="adm-head-actions">
                  <button className="adm-btn" onClick={() => open({ id: active.id, parent: null, name: active.name, description: active.description, custom: active.custom, locked: !active.custom })}><Pencil size={13} /> Edit</button>
                  {!active.custom && <a className="adm-btn" href={`${STORE_URL}/products?source=category&category=${encodeURIComponent(active.name === "Brushless Motors" ? "Motors" : active.name)}`} target="_blank" rel="noopener noreferrer"><ExternalLink size={13} /> View in store</a>}
                </span>
              </div>
              <div className="adm-stat-row">
                <div><small>Products listed</small><strong>{active.products.length}</strong></div>
                <div><small>Sub-categories</small><strong>{active.subs.length}</strong></div>
                <div><small>Brands</small><strong>{new Set(active.products.map((p) => p.brand)).size}</strong></div>
              </div>
            </div>
            <section className="adm-card adm-table-card">
              <div className="adm-card-head"><div><h2>Sub-categories</h2></div><button className="adm-btn" onClick={() => open({ parent: active.name, name: "", description: "", custom: true, locked: false })}><Plus size={13} /> Add sub-category</button></div>
              <div className="adm-table-wrap">
                <table>
                  <thead><tr><th>Sub-category</th><th>Description</th><th>Products</th><th>Actions</th></tr></thead>
                  <tbody>
                    {active.subs.map((s) => (
                      <tr key={s.id}>
                        <td><IconCell icon={<Tag size={14} />} title={s.label} /></td>
                        <td className="adm-desc">{s.description || <span className="adm-sub">—</span>}</td>
                        <td>{active.products.filter((p) => p.subcategory === s.label).length}</td>
                        <td><button className="adm-mini" onClick={() => open({ id: s.id, parent: active.name, name: s.label, description: s.description, custom: s.custom, locked: !s.custom })}>Edit</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {active.subs.length === 0 && <div className="za-empty-state"><strong>No sub-categories yet</strong></div>}
              </div>
            </section>
          </section>
        )}
      </div>
      {editing && <CategoryModal initial={editing} parents={parents} onClose={() => setEditing(null)} onSave={submit} saving={saveEntry.isPending} error={error} />}
      {toast}
    </>
  );
}

export function Brands() {
  const { data: products = [], isLoading } = useProducts();
  const [query, setQuery] = useState("");
  const brands = brandSummary(products).filter((b) => matches(query, b.brand, b.categories.join(" ")));
  return (
    <>
      <Heading title="Brands" subtitle="Manage brand names and product links that are available in the store." />
      <ListCard query={query} onQuery={setQuery} count={brands.length} loading={isLoading}>
        <table>
          <thead><tr><th>Brand</th><th>Products</th><th>Units in stock</th><th>Avg. rating</th><th>Categories</th></tr></thead>
          <tbody>{brands.map((b) => (
            <tr key={b.brand}>
              <td><IconCell icon={<Tag size={14} />} title={b.brand} /></td>
              <td>{b.products}</td><td>{b.stock}</td><td>★ {b.rating}</td>
              <td>{b.categories.map((c) => <span className="adm-type" key={c} style={{ marginRight: 4 }}>{c}</span>)}</td>
            </tr>
          ))}</tbody>
        </table>
      </ListCard>
    </>
  );
}
