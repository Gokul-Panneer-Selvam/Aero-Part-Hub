"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowDown,
  ArrowUp,
  Check,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Info,
  Package,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { useProducts, useSaveProduct } from "@aeroparthub/data";
import { LEGACY_CATEGORY_ORDER } from "@aeroparthub/mock-data";
import type { Product, ProductType } from "@aeroparthub/types";
import { formatMoney, formatMoneyWithPaise, productPhotoFile, stockState } from "@aeroparthub/utils";
import { STORE_URL } from "@/lib/config";
import { useToast } from "@/lib/useToast";
import { Heading, IconCell, ListCard, LoadingBlock, matches, PageButton, Status } from "@/components/ui";

const CATEGORIES = LEGACY_CATEGORY_ORDER.filter((c) => c !== "Life's Deals");
const TYPE_BY_CATEGORY: Record<string, ProductType> = {
  Drones: "drone",
  Batteries: "battery",
  Motors: "motor",
  Chargers: "charger",
  "Power Modules": "module",
  "Technical Toys": "toy",
};
const RELATED_PAGE_SIZE = 6;

function ProductEditor({
  product,
  allProducts,
  onClose,
  onSave,
}: {
  product: Product | null;
  allProducts: Product[];
  onClose: () => void;
  onSave: (p: Product) => void;
}) {
  const gst0 = product?.gstRate ?? 18;
  const [name, setName] = useState(product?.name ?? "");
  const [brand, setBrand] = useState(product?.brand ?? "AeroPartHub Select");
  const [sku, setSku] = useState(product?.sku ?? "");
  const [category, setCategory] = useState(product?.category ?? CATEGORIES[0]);
  const [subcategory, setSubcategory] = useState(product?.subcategory ?? "");
  const [base, setBase] = useState(
    product ? String(product.basePrice ?? Math.round((product.price / (1 + gst0 / 100)) * 100) / 100) : ""
  );
  const [mrp, setMrp] = useState(product?.original ? String(product.original) : "");
  const [gst, setGst] = useState(String(gst0));
  const [stock, setStock] = useState(product?.stock ?? 15);
  const [threshold, setThreshold] = useState(product?.threshold ?? 5);
  const [bestSeller, setBestSeller] = useState(Boolean(product?.bestSeller));
  const [preOrder, setPreOrder] = useState(Boolean(product?.preOrder));
  const [description, setDescription] = useState(product?.description ?? "");
  const [specs, setSpecs] = useState(product?.specs.map(([l, v]) => `${l}: ${v}`).join("\n") ?? "");
  const [images, setImages] = useState<string[]>(() => {
    const initial = product ? productPhotoFile(product) : "aeroparthub-drone-racing.webp";
    return [initial];
  });
  const [newImage, setNewImage] = useState("");
  const [relatedQuery, setRelatedQuery] = useState("");
  const [relatedPage, setRelatedPage] = useState(0);
  const [relatedIds, setRelatedIds] = useState<number[]>(() =>
    allProducts.filter((x) => x.id !== product?.id && x.category === (product?.category ?? CATEGORIES[0])).slice(0, 3).map((x) => x.id)
  );
  const [error, setError] = useState("");

  const previewBase = Math.max(0, Number(base) || 0);
  const previewRate = Number(gst) || 0;
  const previewTotal = previewBase * (1 + previewRate / 100);
  const previewGst = Math.max(0, previewTotal - previewBase);

  const candidateRelated = useMemo(
    () =>
      allProducts.filter(
        (x) => x.id !== product?.id && matches(relatedQuery, x.name, x.sku, x.category, x.brand)
      ),
    [allProducts, product?.id, relatedQuery]
  );
  const totalRelatedPages = Math.max(1, Math.ceil(candidateRelated.length / RELATED_PAGE_SIZE));
  const safeRelatedPage = Math.min(relatedPage, totalRelatedPages - 1);
  const pagedRelated = candidateRelated.slice(
    safeRelatedPage * RELATED_PAGE_SIZE,
    safeRelatedPage * RELATED_PAGE_SIZE + RELATED_PAGE_SIZE
  );

  const moveImage = (idx: number, dir: -1 | 1) => {
    const nextIdx = idx + dir;
    if (nextIdx < 0 || nextIdx >= images.length) return;
    const copy = [...images];
    [copy[idx], copy[nextIdx]] = [copy[nextIdx], copy[idx]];
    setImages(copy);
  };

  const handleSave = (forcePreOrder: boolean, e?: FormEvent) => {
    e?.preventDefault();
    const basePrice = Number(base);
    const gstRate = Number(gst);
    const parsedSpecs = specs
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean)
      .map((line): [string, string] => {
        const i = line.indexOf(":");
        return i > 0 ? [line.slice(0, i).trim(), line.slice(i + 1).trim()] : ["Specification", line];
      });
    if (
      !name.trim() ||
      !sku.trim() ||
      !(basePrice > 0) ||
      !Number.isFinite(gstRate) ||
      gstRate < 0 ||
      gstRate > 100 ||
      !description.trim() ||
      !parsedSpecs.length
    ) {
      setError("Complete Product name, SKU, base price, valid GST slab, description, and at least one specification.");
      return;
    }
    const price = Math.round((basePrice * (1 + gstRate / 100) + Number.EPSILON) * 100) / 100;
    const original = Number(mrp) > price ? Math.round(Number(mrp) * 100) / 100 : undefined;
    onSave({
      rating: 0,
      reviews: 0,
      ...(product ?? {}),
      id: product?.id ?? 0,
      name: name.trim(),
      brand: brand.trim() || "AeroPartHub Select",
      sku: sku.trim().toUpperCase(),
      category,
      subcategory: subcategory.trim() || product?.subcategory,
      basePrice,
      gstRate,
      price,
      original,
      bestSeller,
      preOrder: forcePreOrder,
      description: description.trim(),
      stock,
      threshold: Math.max(1, threshold),
      specs: parsedSpecs,
      type: TYPE_BY_CATEGORY[category] ?? product?.type ?? "module",
    });
  };

  return (
    <form className="za-form" onSubmit={(e) => handleSave(preOrder, e)}>
      <Heading
        group="Catalogue"
        title={product ? `Edit ${product.name}` : "Add a product"}
        subtitle="Configure catalogue details, GST pricing, technical specs, and storefront merchandising."
        actions={
          <PageButton type="button" onClick={onClose}>
            <ChevronLeft size={13} /> Back to products
          </PageButton>
        }
      />

      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Product basics</h2>
              <small>Identity, category placement, and customer copy</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-form-grid">
              <div className="za-field full">
                <label>
                  Product name
                  <input
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. AeroPartHub X6R 6S 4500mAh LiPo Pack"
                  />
                </label>
              </div>
              <div className="za-field">
                <label>
                  Brand
                  <input required value={brand} onChange={(e) => setBrand(e.target.value)} placeholder="Brand name" />
                </label>
              </div>
              <div className="za-field">
                <label>
                  SKU
                  <input required value={sku} onChange={(e) => setSku(e.target.value)} placeholder="APH-SKU-001" />
                </label>
              </div>
              <div className="za-field">
                <label>
                  Category
                  <select value={category} onChange={(e) => setCategory(e.target.value)}>
                    {CATEGORIES.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="za-field">
                <label>
                  Sub-category
                  <input
                    value={subcategory}
                    onChange={(e) => setSubcategory(e.target.value)}
                    placeholder="Optional sub-category"
                  />
                </label>
              </div>
              <div className="za-field full">
                <label>
                  Product description
                  <textarea
                    required
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Shown on the storefront product detail page."
                  />
                </label>
              </div>
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Price, tax &amp; stock</h2>
              <small>Exclusive base price + GST breakdown synced with checkout</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-form-grid">
              <div className="za-field">
                <label>
                  Base price before GST · INR
                  <input
                    required
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={base}
                    onChange={(e) => setBase(e.target.value)}
                    placeholder="2499.00"
                  />
                </label>
              </div>
              <div className="za-field">
                <label>
                  GST slab · %
                  <select value={gst} onChange={(e) => setGst(e.target.value)}>
                    {["0", "5", "12", "18", "28"].map((g) => (
                      <option key={g} value={g}>
                        {g}% GST
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="za-field">
                <label>
                  MRP (optional) · INR
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={mrp}
                    onChange={(e) => setMrp(e.target.value)}
                    placeholder="Leave blank if none"
                  />
                </label>
              </div>
              <div className="za-field">
                <label>
                  Available stock
                  <input
                    required
                    type="number"
                    min={0}
                    value={stock}
                    onChange={(e) => setStock(Number(e.target.value))}
                  />
                </label>
              </div>
              <div className="za-field">
                <label>
                  Low-stock threshold
                  <input
                    required
                    type="number"
                    min={1}
                    value={threshold}
                    onChange={(e) => setThreshold(Number(e.target.value))}
                  />
                </label>
              </div>
              <div className="za-field">
                <label>Merchandising options</label>
                <div className="za-role-checks" style={{ marginTop: 6 }}>
                  <label>
                    <input
                      type="checkbox"
                      checked={bestSeller}
                      onChange={(e) => setBestSeller(e.target.checked)}
                    />{" "}
                    Best seller
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={preOrder}
                      onChange={(e) => setPreOrder(e.target.checked)}
                    />{" "}
                    Pre-order
                  </label>
                </div>
              </div>
            </div>

            <div className="za-gst-summary">
              <div className="za-gst-summary-head">
                <div>
                  <b>Live GST calculation preview</b>
                  <small>Shown on customer invoice and cart</small>
                </div>
                <strong style={{ fontSize: 15, color: "#1764d7" }}>
                  {formatMoneyWithPaise(previewTotal)}
                </strong>
              </div>
              <div className="za-gst-regional">
                <div className="za-detail-item" style={{ background: "#fff", padding: 9, borderRadius: 8, border: "1px solid #e6ebf2" }}>
                  <span>Intra-state · CGST + SGST</span>
                  <b>
                    {formatMoneyWithPaise(previewGst / 2)} + {formatMoneyWithPaise(previewGst / 2)}
                  </b>
                </div>
                <div className="za-detail-item" style={{ background: "#fff", padding: 9, borderRadius: 8, border: "1px solid #e6ebf2" }}>
                  <span>Inter-state · IGST ({previewRate}%)</span>
                  <b>{formatMoneyWithPaise(previewGst)}</b>
                </div>
              </div>
              <p className="za-gst-note" style={{ margin: "8px 0 0" }}>
                Confirm applicable HSN classification before generating B2B tax invoices.
              </p>
            </div>
          </div>
        </section>
      </div>

      <section className="za-card" style={{ marginTop: 12 }}>
        <div className="za-card-head">
          <div>
            <h2>Images, merchandising &amp; specifications</h2>
            <small>Additional storefront details saved alongside the core record</small>
          </div>
        </div>
        <div className="za-card-body">
          <div className="za-extra-grid">
            <div className="za-extra-block">
              <b>Product gallery ({images.length}/5)</b>
              <small>The first image is used as the primary storefront card thumbnail.</small>
              <div>
                {images.map((img, idx) => (
                  <div key={`${img}-${idx}`} className="za-image-row">
                    <span>#{idx + 1}</span>
                    <span>
                      {img}
                      {idx === 0 && <em>Primary</em>}
                    </span>
                    <button
                      type="button"
                      className="za-mini"
                      aria-label="Move image up"
                      disabled={idx === 0}
                      onClick={() => moveImage(idx, -1)}
                    >
                      <ArrowUp size={11} />
                    </button>
                    <button
                      type="button"
                      className="za-mini"
                      aria-label="Move image down"
                      disabled={idx === images.length - 1}
                      onClick={() => moveImage(idx, 1)}
                    >
                      <ArrowDown size={11} />
                    </button>
                    <button
                      type="button"
                      className="za-mini"
                      aria-label="Remove image"
                      disabled={images.length <= 1}
                      onClick={() => setImages((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      <Trash2 size={11} />
                    </button>
                  </div>
                ))}
              </div>
              {images.length < 5 && (
                <div className="za-inline" style={{ marginTop: 10 }}>
                  <input
                    value={newImage}
                    onChange={(e) => setNewImage(e.target.value)}
                    placeholder="Image filename in /images/..."
                    style={{ flex: 1, minHeight: 34, padding: "0 10px", border: "1px solid #d5dee8", borderRadius: 8 }}
                  />
                  <button
                    type="button"
                    className="za-btn soft"
                    onClick={() => {
                      const clean = newImage.trim();
                      if (!clean) return;
                      setImages((prev) => [...prev, clean]);
                      setNewImage("");
                    }}
                  >
                    <Plus size={12} /> Add
                  </button>
                </div>
              )}
            </div>

            <div className="za-extra-block">
              <b>Technical specifications</b>
              <small>One specification per line using “Name: Value” format.</small>
              <div className="za-field">
                <textarea
                  required
                  style={{ minHeight: 140 }}
                  value={specs}
                  onChange={(e) => setSpecs(e.target.value)}
                  placeholder={"Frame: 5-inch carbon fibre\nKV Rating: 1750KV\nConnector: XT60"}
                />
              </div>
            </div>

            <div className="za-extra-block">
              <b>Related products ({relatedIds.length} selected)</b>
              <small>Displayed in “You may also like” on the product detail page.</small>
              <div className="za-field">
                <input
                  value={relatedQuery}
                  onChange={(e) => {
                    setRelatedQuery(e.target.value);
                    setRelatedPage(0);
                  }}
                  placeholder="Filter related SKUs or names..."
                />
              </div>
              <div className="za-related-product-list">
                {pagedRelated.map((item) => {
                  const checked = relatedIds.includes(item.id);
                  return (
                    <label key={item.id} className="za-check-row">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setRelatedIds((prev) =>
                            checked ? prev.filter((id) => id !== item.id) : [...prev, item.id]
                          )
                        }
                      />
                      <span>
                        <b>{item.name}</b>
                        <small>
                          {item.sku} · {formatMoney(item.price)}
                        </small>
                      </span>
                    </label>
                  );
                })}
              </div>
              <div className="za-related-list-navigation">
                <span>
                  Page {safeRelatedPage + 1} of {totalRelatedPages}
                </span>
                <div>
                  <button
                    type="button"
                    aria-label="Previous related page"
                    disabled={safeRelatedPage <= 0}
                    onClick={() => setRelatedPage((p) => Math.max(0, p - 1))}
                  >
                    <ChevronLeft size={13} />
                  </button>
                  <button
                    type="button"
                    aria-label="Next related page"
                    disabled={safeRelatedPage >= totalRelatedPages - 1}
                    onClick={() => setRelatedPage((p) => Math.min(totalRelatedPages - 1, p + 1))}
                  >
                    <ChevronRight size={13} />
                  </button>
                </div>
              </div>
            </div>

            <div className="za-extra-block">
              <b>Customer-facing service information</b>
              <small>Standard AeroPartHub fulfilment and safety notices rendered on web &amp; mobile.</small>
              <div className="za-detail-list" style={{ gridTemplateColumns: "1fr", gap: 8 }}>
                <div className="za-detail-item">
                  <span>Delivery promise</span>
                  <b>Delivery in 3–5 business days across India</b>
                </div>
                <div className="za-detail-item">
                  <span>Compliance &amp; safety</span>
                  <b>Verify airspace rules and voltage compatibility before flight</b>
                </div>
                <div className="za-detail-item">
                  <span>Replacement policy</span>
                  <b>7-day inspection &amp; replacement support for damaged transit items</b>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {error && (
        <div className="za-notice" role="alert" style={{ marginTop: 12, borderColor: "#f0d3d5", color: "#a0494b" }}>
          <Info size={14} /> <span>{error}</span>
        </div>
      )}

      <section className="za-card za-product-save-bar" style={{ marginTop: 12 }}>
        <div className="za-card-body">
          <div>
            <b>Ready to publish catalogue changes?</b>
            <small>
              {name.trim() || "Untitled product"} · SKU {sku.trim().toUpperCase() || "—"} · Customer price{" "}
              {formatMoneyWithPaise(previewTotal)}
            </small>
          </div>
          <div className="za-product-save-actions">
            <button type="button" className="za-btn soft" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="za-btn soft"
              onClick={() => handleSave(true)}
            >
              Save as pre-order
            </button>
            <button type="submit" className="za-btn primary">
              <Check size={13} /> {product ? "Save product" : "Save & start sale"}
            </button>
          </div>
        </div>
      </section>
    </form>
  );
}

export function Products() {
  const { data: products = [], isLoading } = useProducts();
  const save = useSaveProduct();
  const { toast, show } = useToast();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All categories");
  const [statusFilter, setStatusFilter] = useState("All status");
  const [editing, setEditing] = useState<Product | "new" | null>(null);
  const openNew = useSearchParams().get("new") === "1";

  useEffect(() => {
    if (openNew) setEditing("new");
  }, [openNew]);

  const filtered = useMemo(
    () =>
      products.filter((p) => {
        const matchText = matches(query, p.name, p.brand, p.sku, p.specs.flat().join(" "));
        const matchCat = category === "All categories" || p.category === category;
        const state = stockState(p.stock, p.threshold);
        const matchStatus =
          statusFilter === "All status" ||
          (statusFilter === "Pre-order" && p.preOrder) ||
          (statusFilter === "On sale" && !p.preOrder) ||
          state === statusFilter;
        return matchText && matchCat && matchStatus;
      }),
    [products, query, category, statusFilter]
  );

  if (editing !== null) {
    return (
      <>
        <ProductEditor
          product={editing === "new" ? null : editing}
          allProducts={products}
          onClose={() => setEditing(null)}
          onSave={(p) =>
            save.mutate(p, {
              onSuccess: () => {
                setEditing(null);
                show(p.id ? "Product updated in catalogue." : "Product added to catalogue.");
              },
            })
          }
        />
        {toast}
      </>
    );
  }

  return (
    <>
      <Heading
        group="Catalogue"
        title="Products"
        subtitle={`${products.length} product records · changes sync live to web and mobile`}
        actions={
          <PageButton primary onClick={() => setEditing("new")}>
            <Plus size={13} /> Add product
          </PageButton>
        }
      />

      <div className="za-notice">
        <Info size={14} />
        <span>
          Open catalogue products marked <b>On sale</b> are immediately searchable in the storefront and AI assistant.
        </span>
      </div>

      <ListCard
        query={query}
        onQuery={setQuery}
        count={filtered.length}
        loading={isLoading}
        filters={
          <>
            <select
              className="za-filter-input"
              style={{ flex: "0 0 auto", minWidth: 140, minHeight: 34, padding: "0 10px" }}
              aria-label="Filter by category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option>All categories</option>
              {[...new Set(products.map((p) => p.category))].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
            <select
              className="za-filter-input"
              style={{ flex: "0 0 auto", minWidth: 140, minHeight: 34, padding: "0 10px" }}
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option>All status</option>
              <option>On sale</option>
              <option>Pre-order</option>
              <option>Available</option>
              <option>Low stock</option>
              <option>Out of stock</option>
            </select>
          </>
        }
      >
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th>SKU / Category</th>
              <th>Price</th>
              <th>Stock</th>
              <th>Storefront</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((p) => (
              <tr key={p.id}>
                <td>
                  <Link href={`/products/${p.id}`} style={{ textDecoration: "none", color: "inherit" }}>
                    <IconCell
                      icon={
                        <img
                          src={`/images/${productPhotoFile(p)}`}
                          alt=""
                          style={{ width: "100%", height: "100%", objectFit: "cover", borderRadius: 8 }}
                        />
                      }
                      title={p.name}
                      sub={`${p.brand}${p.bestSeller ? " · Best seller" : ""}`}
                    />
                  </Link>
                </td>
                <td>
                  <div className="za-cell-main">{p.sku}</div>
                  <div className="za-cell-sub">{p.category}</div>
                </td>
                <td>
                  <div className="za-cell-main">{formatMoney(p.price)}</div>
                  {p.original && <div className="za-cell-sub">MRP {formatMoney(p.original)}</div>}
                </td>
                <td>
                  <Status>{stockState(p.stock, p.threshold)}</Status>
                  <div className="za-cell-sub" style={{ marginTop: 4 }}>
                    {p.stock} units
                  </div>
                </td>
                <td>
                  <Status>{p.preOrder ? "Pre-order" : "On sale"}</Status>
                </td>
                <td>
                  <div className="za-inline">
                    <button className="za-mini" onClick={() => setEditing(p)}>
                      <Pencil size={11} /> Edit
                    </button>
                    <button
                      className="za-mini"
                      onClick={() =>
                        save.mutate(
                          { ...p, preOrder: !p.preOrder },
                          {
                            onSuccess: () =>
                              show(p.preOrder ? `${p.sku} moved to On sale.` : `${p.sku} marked Pre-order.`),
                          }
                        )
                      }
                    >
                      {p.preOrder ? "Start sale" : "Set pre-order"}
                    </button>
                    <a
                      className="za-mini"
                      href={`${STORE_URL}/products/${p.id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Preview
                    </a>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListCard>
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
  if (!product) {
    return (
      <div className="za-empty">
        <strong>Product {productId} not found.</strong>
        <div style={{ marginTop: 12 }}>
          <Link className="za-btn soft" href="/products">
            Back to products
          </Link>
        </div>
      </div>
    );
  }

  if (editing) {
    return (
      <>
        <ProductEditor
          product={product}
          allProducts={products}
          onClose={() => setEditing(false)}
          onSave={(p) =>
            save.mutate(p, {
              onSuccess: () => {
                setEditing(false);
                show("Product updated in the catalogue.");
              },
            })
          }
        />
        {toast}
      </>
    );
  }

  const gstRate = product.gstRate ?? 18;
  const base = product.basePrice ?? Math.round((product.price / (1 + gstRate / 100)) * 100) / 100;
  const gst = Math.round((product.price - base) * 100) / 100;
  const state = stockState(product.stock, product.threshold);
  const related = products.filter((x) => x.category === product.category && x.id !== product.id).slice(0, 4);

  return (
    <div className="za-catalog-product-detail">
      <div className="za-detail-top">
        <Heading
          group="Catalogue"
          title="Product profile"
          subtitle="Live storefront specification, tax breakdown, and stock configuration."
        />
        <Link className="za-back-link" href="/products">
          <ChevronLeft size={14} /> Back to products
        </Link>
      </div>

      <section className="za-card za-catalog-product-hero">
        <div className="za-catalog-product-visual">
          <img
            src={`/images/${productPhotoFile(product)}`}
            alt={product.name}
            style={{ width: "100%", height: "100%", objectFit: "cover", borderRadius: 11 }}
          />
        </div>
        <div className="za-catalog-product-heading">
          <div className="za-catalog-product-tags">
            <span>{product.category}</span>
            <span>{product.brand}</span>
            {product.bestSeller && <span>Best seller</span>}
          </div>
          <h2>{product.name}</h2>
          <div className="za-catalog-product-identifiers">
            <span>
              SKU: <b>{product.sku}</b>
            </span>
            <span>
              Product ID: <b>#{product.id}</b>
            </span>
            <span>
              Stock status: <b>{state}</b>
            </span>
          </div>
        </div>
        <div className="za-catalog-product-actions">
          <Status>{product.preOrder ? "Pre-order" : "On sale"}</Status>
          <div className="za-inline">
            <PageButton soft onClick={() => setEditing(true)}>
              <Pencil size={13} /> Edit product
            </PageButton>
            <a
              className="za-btn primary"
              href={`${STORE_URL}/products/${product.id}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              <ExternalLink size={13} /> View in store
            </a>
          </div>
        </div>
      </section>

      <section className="za-card za-catalog-product-description">
        <div className="za-card-head">
          <div>
            <h2>Customer-facing product overview</h2>
            <small>Images, copy, and highlights shown on web &amp; mobile</small>
          </div>
          <Status>{state}</Status>
        </div>
        <div className="za-card-body">
          <div style={{ display: "grid", gridTemplateColumns: "minmax(180px, 240px) minmax(0, 1fr)", gap: 18, alignItems: "start" }}>
            <div style={{ border: "1px solid #e6ebf2", borderRadius: 10, padding: 12, background: "#f8fafd", textAlign: "center" }}>
              <img
                src={`/images/${productPhotoFile(product)}`}
                alt={product.name}
                style={{ width: "100%", maxHeight: 190, objectFit: "contain", borderRadius: 8 }}
              />
            </div>
            <div>
              <h3 style={{ margin: "0 0 8px", fontSize: 13 }}>Product description</h3>
              <p>{product.description}</p>
              <h3 style={{ margin: "14px 0 8px", fontSize: 13 }}>Key specifications</h3>
              <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 5, fontSize: 11, color: "#525c72" }}>
                {product.specs.slice(0, 5).map(([l, v]) => (
                  <li key={l}>
                    <b style={{ color: "#1c2c48" }}>{l}:</b> {v}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      <div className="za-catalog-product-detail-grid">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Price &amp; inventory</h2>
              <small>Active storefront price and stock alert thresholds</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-catalog-customer-price">
              <span>Customer price · incl. GST</span>
              <b>{formatMoneyWithPaise(product.price)}</b>
            </div>
            <div className="za-detail-list">
              <div className="za-detail-item">
                <span>Base price</span>
                <b>{formatMoneyWithPaise(base)}</b>
              </div>
              <div className="za-detail-item">
                <span>On-hand stock</span>
                <b>{product.stock} units</b>
              </div>
              <div className="za-detail-item">
                <span>Low-stock threshold</span>
                <b>{product.threshold} units</b>
              </div>
              <div className="za-detail-item">
                <span>Listing status</span>
                <b>{product.preOrder ? "Pre-order" : "On sale"}</b>
              </div>
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>GST breakdown</h2>
              <small>Tax split for domestic orders</small>
            </div>
            <span className="za-pill neutral">{gstRate}% GST</span>
          </div>
          <div className="za-card-body">
            <div className="za-detail-list">
              <div className="za-detail-item">
                <span>Base price · before tax</span>
                <b>{formatMoneyWithPaise(base)}</b>
              </div>
              <div className="za-detail-item">
                <span>Total GST · {gstRate}%</span>
                <b>{formatMoneyWithPaise(gst)}</b>
              </div>
              <div className="za-detail-item">
                <span>Intra-state · CGST + SGST</span>
                <b>
                  {formatMoneyWithPaise(gst / 2)} + {formatMoneyWithPaise(gst / 2)}
                </b>
              </div>
              <div className="za-detail-item">
                <span>Inter-state · IGST</span>
                <b>{formatMoneyWithPaise(gst)}</b>
              </div>
            </div>
            <p className="za-gst-note" style={{ margin: "12px 0 0" }}>
              Confirm applicable HSN and tax classification before generating B2B GST invoices.
            </p>
          </div>
        </section>
      </div>

      <section className="za-card">
        <div className="za-card-head">
          <div>
            <h2>Full technical specifications</h2>
            <small>Synced to storefront specification table and AI assistant KB</small>
          </div>
          <span className="za-pill neutral">{product.specs.length} specs</span>
        </div>
        <div className="za-table-wrap">
          <table className="za-customer-spec-table">
            <thead>
              <tr>
                <th>Specification</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {product.specs.map(([l, v]) => (
                <tr key={l}>
                  <th>{l}</th>
                  <td>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="za-catalog-product-detail-grid">
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Compliance, safety &amp; documentation</h2>
              <small>Customer advisory guidance</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-detail-list">
              <div className="za-detail-item full">
                <span>DGCA &amp; operating guidance</span>
                <b>Check current DGCA guidance, airspace restrictions and local permissions before flying.</b>
              </div>
              <div className="za-detail-item full">
                <span>Safety &amp; care</span>
                <b>Follow manufacturer instructions and verify component compatibility before assembly or use.</b>
              </div>
            </div>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>Delivery, warranty &amp; replacement</h2>
              <small>Standard shipping &amp; after-sales promise</small>
            </div>
          </div>
          <div className="za-card-body">
            <div className="za-detail-list">
              <div className="za-detail-item full">
                <span>Delivery</span>
                <b>Delivery in 3–5 business days across India. Shipping charges are confirmed at checkout.</b>
              </div>
              <div className="za-detail-item full">
                <span>Replacement support</span>
                <b>If an item arrives damaged or has a covered issue, contact support for guidance on the replacement process.</b>
              </div>
            </div>
          </div>
        </section>
      </div>

      {related.length > 0 && (
        <section className="za-card">
          <div className="za-card-head">
            <div>
              <h2>You may also like</h2>
              <small>Related items in {product.category}</small>
            </div>
          </div>
          <div className="za-card-body" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 10 }}>
            {related.map((item) => (
              <Link
                key={item.id}
                href={`/products/${item.id}`}
                style={{
                  display: "grid",
                  gap: 6,
                  padding: 12,
                  border: "1px solid #e6ebf2",
                  borderRadius: 10,
                  textDecoration: "none",
                  color: "inherit",
                  background: "#f8fafd",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Package size={14} color="#1764d7" />
                  <small style={{ color: "#768295", fontSize: 10 }}>{item.sku}</small>
                </div>
                <b style={{ fontSize: 12, color: "#1c2c48" }}>{item.name}</b>
                <span style={{ color: "#1764d7", fontWeight: 700, fontSize: 12 }}>{formatMoney(item.price)}</span>
              </Link>
            ))}
          </div>
        </section>
      )}
      {toast}
    </div>
  );
}
