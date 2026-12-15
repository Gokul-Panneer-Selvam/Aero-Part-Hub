"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  Check,
  ExternalLink,
  Filter,
  FolderTree,
  Layers3,
  Lock,
  Pencil,
  Plus,
  Search,
  SlidersHorizontal,
  Tag,
} from "lucide-react";
import { useCategoryEntries, useProducts, useSaveCategoryEntry, useStoreCatalog } from "@aeroparthub/data";
import { brandSummary, errorMessage } from "@aeroparthub/utils";
import { useToast } from "@/lib/useToast";
import { STORE_URL } from "@/lib/config";
import { Heading, IconCell, ListCard, LoadingBlock, matches, Modal, PageButton, Status } from "@/components/ui";

type EntryForm = { id?: string; parent: string | null; name: string; description: string; custom: boolean; locked: boolean };

type SchemaField = {
  id: string;
  label: string;
  key: string;
  unit: string;
  filterKey: string;
  filterable: boolean;
  inherited?: boolean;
};

function CategoryModal({
  initial,
  parents,
  onClose,
  onSave,
  saving,
  error,
}: {
  initial: EntryForm;
  parents: string[];
  onClose: () => void;
  onSave: (f: EntryForm) => void;
  saving: boolean;
  error: string;
}) {
  const [form, setForm] = useState(initial);
  const sub = form.parent !== null;
  return (
    <Modal
      title={
        initial.id
          ? `Edit ${sub ? "sub-category" : "category"}`
          : `Create ${sub ? "a sub-category" : "a category"}`
      }
      onClose={onClose}
    >
      <form
        className="za-form-grid"
        onSubmit={(e) => {
          e.preventDefault();
          onSave(form);
        }}
      >
        {sub && (
          <div className="za-field full">
            <label>
              Parent category
              <select
                value={form.parent ?? ""}
                disabled={!!initial.id}
                onChange={(e) => setForm({ ...form, parent: e.target.value })}
              >
                {parents.map((p) => (
                  <option key={p}>{p}</option>
                ))}
              </select>
            </label>
          </div>
        )}
        <div className="za-field full">
          <label>
            {sub ? "Sub-category name" : "Category name"}
            <input
              required
              maxLength={80}
              value={form.name}
              disabled={form.locked}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder={sub ? "e.g. Long-range 6S packs" : "e.g. Flight Controllers"}
            />
          </label>
          {form.locked && (
            <small>
              Built-in names are locked because storefront navigation and filter links depend on them. You can edit the customer-facing description.
            </small>
          )}
        </div>
        <div className="za-field full">
          <label>
            Description
            <textarea
              maxLength={500}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Shown on the category landing header and filter guidance."
            />
          </label>
          <small>{form.description.length}/500 characters</small>
        </div>
        {error && (
          <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>
            {error}
          </div>
        )}
        <div className="za-modal-actions">
          <PageButton type="button" onClick={onClose}>
            Cancel
          </PageButton>
          <PageButton primary>
            <Check size={13} /> {saving ? "Saving…" : initial.id ? "Save changes" : sub ? "Add sub-category" : "Add category"}
          </PageButton>
        </div>
      </form>
    </Modal>
  );
}

function deriveSchemaFields(products: { specs: [string, string][] }[], categoryName: string, isSub: boolean): SchemaField[] {
  const seen = new Map<string, string>();
  for (const p of products) {
    for (const [label, val] of p.specs) {
      if (!seen.has(label) && seen.size < 6) {
        seen.set(label, val);
      }
    }
  }
  const slug = categoryName.toLowerCase().replace(/[^a-z0-9]+/g, "_");
  const rows = [...seen.entries()].map(([label, sample], idx): SchemaField => {
    const key = label.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    const lower = sample.toLowerCase();
    const unit =
      lower.includes("mah")
        ? "mAh"
        : lower.includes("kv")
          ? "KV"
          : lower.includes("mm")
            ? "mm"
            : /\d+\s*v\b/.test(lower)
              ? "V"
              : /\d+\s*w\b/.test(lower)
                ? "W"
                : /\d+\s*a\b/.test(lower)
                  ? "A"
                  : /\d+\s*g\b/.test(lower)
                    ? "g"
                    : "Text";
    return {
      id: `${slug}-${key}-${idx}`,
      label,
      key,
      unit,
      filterKey: `${slug}.${key}`,
      filterable: idx < 4,
      inherited: isSub && idx < 2,
    };
  });
  if (rows.length === 0) {
    return [
      {
        id: `${slug}-brand`,
        label: "Manufacturer / Brand",
        key: "brand",
        unit: "Text",
        filterKey: `${slug}.brand`,
        filterable: true,
        inherited: isSub,
      },
      {
        id: `${slug}-compat`,
        label: "Platform compatibility",
        key: "compatibility",
        unit: "Spec",
        filterKey: `${slug}.compatibility`,
        filterable: true,
        inherited: isSub,
      },
    ];
  }
  return rows;
}

export function Categories() {
  const { categorySections, isLoading } = useStoreCatalog();
  const { data: entries = [] } = useCategoryEntries();
  const saveEntry = useSaveCategoryEntry();
  const { toast, show } = useToast();
  const [activeName, setActiveName] = useState<string | null>(null);
  const [selectedSubId, setSelectedSubId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<EntryForm | null>(null);
  const [error, setError] = useState("");

  const byId = new Map(entries.map((e) => [e.id, e]));
  const catId = (name: string) => `cat:${name}`;
  const subId = (key: string) => `sub:${key}`;

  const sections = useMemo(() => {
    return [
      ...categorySections.map((s) => ({
        name: s.name,
        description: byId.get(catId(s.name))?.description ?? s.description,
        custom: false,
        id: catId(s.name),
        products: s.products,
        base: s.items
          .filter((i) => i.subcategory)
          .map((i) => ({
            id: subId(i.key),
            label: i.label,
            description: byId.get(subId(i.key))?.description ?? "",
            custom: false,
          })),
      })),
      ...entries
        .filter((e) => e.custom && e.parent === null)
        .map((e) => ({
          name: e.name,
          description: e.description,
          custom: true,
          id: e.id,
          products: [] as typeof categorySections[number]["products"],
          base: [] as { id: string; label: string; description: string; custom: boolean }[],
        })),
    ].map((s) => ({
      ...s,
      subs: [
        ...s.base,
        ...entries
          .filter((e) => e.custom && e.parent === s.name)
          .map((e) => ({ id: e.id, label: e.name, description: e.description, custom: true })),
      ],
    }));
  }, [categorySections, entries]);

  if (isLoading) return <LoadingBlock />;

  const active = sections.find((s) => s.name === activeName) ?? sections[0];
  const shown = sections.filter((s) => matches(query, s.name, ...s.subs.map((x) => x.label)));
  const parents = sections.map((s) => s.name);

  const selectedSub = active?.subs.find((s) => s.id === selectedSubId) ?? null;
  const activeProducts = selectedSub
    ? active.products.filter((p) => p.subcategory === selectedSub.label)
    : active?.products ?? [];

  const schemaFields = active
    ? deriveSchemaFields(activeProducts, selectedSub ? selectedSub.label : active.name, Boolean(selectedSub))
    : [];
  const filterableFields = schemaFields.filter((f) => f.filterable);

  const submit = (f: EntryForm) => {
    setError("");
    saveEntry.mutate(
      { id: f.id, parent: f.parent, name: f.name, description: f.description, custom: f.custom },
      {
        onSuccess: () => {
          setEditing(null);
          show(f.id ? "Category structure saved." : "Added to category tree.");
          if (!f.parent && !f.id) {
            setActiveName(f.name.trim());
            setSelectedSubId(null);
          }
        },
        onError: (e) => setError(errorMessage(e)),
      }
    );
  };

  const openModal = (form: EntryForm) => {
    setError("");
    setEditing(form);
  };

  return (
    <div className="cm-app cm-embedded">
      <Heading
        group="Catalogue"
        title="Categories & schema"
        subtitle="Organise product taxonomy, technical attribute inheritance, and storefront filter keys."
        actions={
          <div className="za-inline">
            <Link className="cm-button cm-button-secondary" href="/products">
              View products
            </Link>
            <button
              className="cm-button cm-button-primary"
              onClick={() => openModal({ parent: null, name: "", description: "", custom: true, locked: false })}
            >
              <Plus size={13} /> Add category
            </button>
          </div>
        }
      />

      <div className="cm-workspace">
        <aside className="cm-category-list-panel">
          <div className="cm-category-panel-heading">
            <div>
              <div className="cm-eyebrow">TAXONOMY TREE</div>
              <h2>Categories</h2>
            </div>
            <span className="cm-total-count">{sections.length}</span>
          </div>

          <label className="cm-category-search">
            <Search size={12} />
            <input
              placeholder="Search category or sub-category"
              aria-label="Search category"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>

          <div className="cm-category-list">
            {shown.map((s) => {
              const isSelectedCat = active?.name === s.name;
              return (
                <div key={s.id} className="cm-category-group">
                  <button
                    className={`cm-category-item${isSelectedCat && !selectedSubId ? " is-active" : ""}`}
                    onClick={() => {
                      setActiveName(s.name);
                      setSelectedSubId(null);
                    }}
                  >
                    <span className="cm-category-icon">
                      <FolderTree size={13} />
                    </span>
                    <span className="cm-category-name">
                      <b>{s.name}</b>
                      <small>
                        {s.products.length} products · {s.subs.length} sub
                      </small>
                    </span>
                  </button>

                  {isSelectedCat &&
                    s.subs.map((sub) => (
                      <button
                        key={sub.id}
                        className={`cm-subcategory-item${selectedSubId === sub.id ? " is-active" : ""}`}
                        onClick={() => setSelectedSubId(sub.id)}
                      >
                        <span className="cm-subtree-line" />
                        <span>{sub.label}</span>
                        <small>{s.products.filter((p) => p.subcategory === sub.label).length}</small>
                      </button>
                    ))}
                </div>
              );
            })}
            {shown.length === 0 && <div className="cm-no-results">No category matches “{query}”.</div>}
          </div>

          <button
            className="cm-add-category-link"
            onClick={() => openModal({ parent: null, name: "", description: "", custom: true, locked: false })}
          >
            <Plus size={12} /> Add new parent category
          </button>
        </aside>

        {active && (
          <main className="cm-detail-pane">
            <div className="cm-detail-heading">
              <div>
                <div className="cm-eyebrow">
                  {selectedSub ? `SUB-CATEGORY UNDER ${active.name.toUpperCase()}` : "PARENT CATEGORY"}
                </div>
                <h2>{selectedSub ? selectedSub.label : active.name}</h2>
                <p>
                  {(selectedSub ? selectedSub.description : active.description) ||
                    "No customer-facing category summary set yet."}
                </p>
              </div>
              <div className="cm-heading-actions">
                {selectedSub ? (
                  <>
                    <button className="cm-button" onClick={() => setSelectedSubId(null)}>
                      Back to {active.name}
                    </button>
                    <button
                      className="cm-button"
                      onClick={() =>
                        openModal({
                          id: selectedSub.id,
                          parent: active.name,
                          name: selectedSub.label,
                          description: selectedSub.description,
                          custom: selectedSub.custom,
                          locked: !selectedSub.custom,
                        })
                      }
                    >
                      <Pencil size={12} /> Edit sub-category
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      className="cm-button"
                      onClick={() =>
                        openModal({
                          id: active.id,
                          parent: null,
                          name: active.name,
                          description: active.description,
                          custom: active.custom,
                          locked: !active.custom,
                        })
                      }
                    >
                      <Pencil size={12} /> Edit category
                    </button>
                    <button
                      className="cm-button cm-button-primary"
                      onClick={() =>
                        openModal({
                          parent: active.name,
                          name: "",
                          description: "",
                          custom: true,
                          locked: false,
                        })
                      }
                    >
                      <Plus size={12} /> Add sub-category
                    </button>
                    {!active.custom && (
                      <a
                        className="cm-button"
                        href={`${STORE_URL}/products?source=category&category=${encodeURIComponent(
                          active.name === "Brushless Motors" ? "Motors" : active.name
                        )}`}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        <ExternalLink size={12} /> Storefront
                      </a>
                    )}
                  </>
                )}
              </div>
            </div>

            <div className="cm-stat-row">
              <div className="cm-stat-card">
                <span>Products listed</span>
                <strong>{activeProducts.length}</strong>
                <small>Synced with search &amp; AI KB</small>
              </div>
              <div className="cm-stat-card">
                <span>Sub-categories</span>
                <strong>{active.subs.length}</strong>
                <small>Storefront menu branches</small>
              </div>
              <div className="cm-stat-card">
                <span>Attribute fields</span>
                <strong>{schemaFields.length}</strong>
                <small>{filterableFields.length} filterable keys active</small>
              </div>
            </div>

            <section className="cm-panel">
              <div className="cm-panel-header">
                <div>
                  <div className="cm-eyebrow">TECHNICAL SCHEMA</div>
                  <h3>Specification attributes &amp; filter keys</h3>
                  <p>Fields derived from SKU specifications power product comparisons and faceted navigation.</p>
                </div>
                <SlidersHorizontal size={15} className="cm-panel-icon" />
              </div>

              <div className="cm-schema-head">
                <span>Attribute field</span>
                <span>Unit</span>
                <span>Storefront filter key</span>
              </div>
              <div className="cm-schema-list">
                {schemaFields.map((field) => (
                  <div key={field.id} className="cm-field-row">
                    <div className="cm-field-identity">
                      <span className="cm-field-mark">
                        <Tag size={12} />
                      </span>
                      <div>
                        <strong>{field.label}</strong>
                        <code>{field.key}</code>
                      </div>
                      {field.inherited && (
                        <span className="cm-inherited">
                          <Lock size={9} /> Inherited
                        </span>
                      )}
                    </div>
                    <div className="cm-field-metric">
                      <span className="cm-unit-pill">{field.unit}</span>
                    </div>
                    <div className="cm-field-filter">
                      {field.filterable ? (
                        <div className="cm-filter-key">
                          <Filter size={11} />
                          <span>
                            <b>{field.filterKey}</b>
                            <small>Active facet</small>
                          </span>
                        </div>
                      ) : (
                        <span className="cm-not-filterable">Display-only specification</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              {selectedSub && (
                <div className="cm-inheritance-note">
                  <Layers3 size={13} />
                  <span>
                    Sub-category <b>{selectedSub.label}</b> inherits parent attributes from <b>{active.name}</b>.
                  </span>
                </div>
              )}
            </section>

            <div className="cm-lower-grid">
              <section className="cm-panel">
                <div className="cm-panel-header compact">
                  <div>
                    <div className="cm-eyebrow">BRANCHES</div>
                    <h3>Sub-categories</h3>
                  </div>
                  <span className="cm-count-pill">{active.subs.length}</span>
                </div>
                <div className="cm-subcategory-list">
                  {active.subs.map((sub) => (
                    <button
                      key={sub.id}
                      className={`cm-subcategory-row${selectedSubId === sub.id ? " is-selected" : ""}`}
                      onClick={() => setSelectedSubId(sub.id)}
                    >
                      <span className="cm-subcategory-icon">
                        <Tag size={12} />
                      </span>
                      <span>
                        <b>{sub.label}</b>
                        <small>{sub.description || "Inspect schema & SKUs"}</small>
                      </span>
                      <span className="cm-product-count">
                        {active.products.filter((p) => p.subcategory === sub.label).length}
                      </span>
                    </button>
                  ))}
                  {active.subs.length === 0 && (
                    <div className="cm-empty-state">
                      <Layers3 size={18} />
                      <b>No sub-categories yet</b>
                      <span>Add a child branch to narrow down products inside {active.name}.</span>
                    </div>
                  )}
                </div>
              </section>

              <section className="cm-panel cm-filter-preview">
                <div className="cm-panel-header compact">
                  <div>
                    <div className="cm-eyebrow">STOREFRONT PREVIEW</div>
                    <h3>Active filter chips</h3>
                  </div>
                  <span className="cm-count-pill">{filterableFields.length}</span>
                </div>
                <p>Customers shopping in {selectedSub ? selectedSub.label : active.name} see these quick filter pills.</p>
                <div className="cm-filter-chip-list">
                  {filterableFields.map((f) => (
                    <span key={f.id} className="cm-filter-chip">
                      <span>{f.label}</span>
                      <small>{f.filterKey}</small>
                    </span>
                  ))}
                </div>
              </section>
            </div>

            <div className="cm-page-footer">
              <span>
                <span className="cm-status-dot" /> Synced with live AeroPartHub storefront taxonomy
              </span>
              <span>Built-in slugs remain stable across customer bookmarks &amp; SEO URLs</span>
            </div>
          </main>
        )}
      </div>

      {editing && (
        <CategoryModal
          initial={editing}
          parents={parents}
          onClose={() => setEditing(null)}
          onSave={submit}
          saving={saveEntry.isPending}
          error={error}
        />
      )}
      {toast}
    </div>
  );
}

export function Brands() {
  const { data: products = [], isLoading } = useProducts();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const [added, setAdded] = useState<string[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [brandName, setBrandName] = useState("");

  const summary = brandSummary(products);
  const customRows = added
    .filter((name) => !summary.some((b) => b.brand.toLowerCase() === name.toLowerCase()))
    .map((name) => ({ brand: name, products: 0, stock: 0, rating: 0, categories: [] as string[] }));
  const brands = [...summary, ...customRows].filter((b) => matches(query, b.brand, b.categories.join(" ")));

  return (
    <>
      <Heading
        group="Catalogue"
        title="Brands"
        subtitle="Manage manufacturer brands and storefront visibility across active SKUs."
        actions={
          <PageButton
            primary
            onClick={() => {
              setBrandName("");
              setEditing("new");
            }}
          >
            <Plus size={13} /> Add brand
          </PageButton>
        }
      />
      <ListCard query={query} onQuery={setQuery} count={brands.length} loading={isLoading}>
        <table>
          <thead>
            <tr>
              <th>Brand</th>
              <th>Products</th>
              <th>Units in stock</th>
              <th>Avg. rating</th>
              <th>Categories</th>
              <th>Store status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {brands.map((b) => (
              <tr key={b.brand}>
                <td>
                  <IconCell icon={<Tag size={14} />} title={b.brand} />
                </td>
                <td>{b.products}</td>
                <td>{b.stock}</td>
                <td>{b.rating ? `★ ${b.rating}` : "—"}</td>
                <td>
                  <div className="za-inline">
                    {b.categories.length ? (
                      b.categories.map((c) => (
                        <span className="za-pill neutral" key={c}>
                          {c}
                        </span>
                      ))
                    ) : (
                      <span className="za-cell-sub">No products yet</span>
                    )}
                  </div>
                </td>
                <td>
                  <Status>Active</Status>
                </td>
                <td>
                  <button
                    className="za-mini"
                    onClick={() => {
                      setBrandName(b.brand);
                      setEditing(b.brand);
                    }}
                  >
                    <Pencil size={11} /> Rename
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
      {editing && (
        <Modal title={editing === "new" ? "Add brand" : `Rename ${editing}`} onClose={() => setEditing(null)}>
          <form
            className="za-form-grid"
            onSubmit={(e) => {
              e.preventDefault();
              const clean = brandName.trim();
              if (!clean) return;
              if (!added.includes(clean)) setAdded((prev) => [...prev, clean]);
              setEditing(null);
              show(`Brand “${clean}” saved.`);
            }}
          >
            <div className="za-field full">
              <label>
                Brand name
                <input
                  required
                  autoFocus
                  value={brandName}
                  onChange={(e) => setBrandName(e.target.value)}
                  placeholder="e.g. T-Motor"
                />
              </label>
            </div>
            <div className="za-modal-actions">
              <PageButton type="button" onClick={() => setEditing(null)}>
                Cancel
              </PageButton>
              <PageButton primary>
                <Check size={13} /> Save brand
              </PageButton>
            </div>
          </form>
        </Modal>
      )}
      {toast}
    </>
  );
}
