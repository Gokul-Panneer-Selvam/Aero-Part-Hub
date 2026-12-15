"use client";

import { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  Check,
  Eye,
  EyeOff,
  ExternalLink,
  Info,
  Monitor,
  Plus,
  Smartphone,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useHero, useHomeCategories, useSaveHero, useSaveHomeCategories } from "@aeroparthub/data";
import type { HeroCardTemplate, HeroContent, HomeCategory } from "@aeroparthub/types";
import { useToast } from "@/lib/useToast";
import { STORE_URL } from "@/lib/config";
import { LoadingBlock } from "@/components/ui";

const HERO_IMAGES = [
  "aeroparthub-hero.jpg",
  "aeroparthub-drone-racing.webp",
  "aeroparthub-battery-6s.webp",
  "aeroparthub-brushless-motor.webp",
];
const DESTINATIONS = ["All products", "Deals", "Drones", "Batteries", "Motors", "Chargers", "Power Modules"];

const LAYOUTS: { id: HeroCardTemplate; name: string; note: string; thumbClass: string }[] = [
  { id: "overlay", name: "Overlay", note: "Copy over artwork", thumbClass: "" },
  { id: "split", name: "Split", note: "Text & image planes", thumbClass: "split" },
  { id: "centered", name: "Centered", note: "Campaign statement", thumbClass: "centered" },
  { id: "minimal", name: "Minimal", note: "Quiet typographic lead", thumbClass: "minimal" },
];

const BLANK_CARD: HeroContent = {
  eyebrow: "New campaign",
  headline: "Precision parts",
  accent: "for every flight.",
  description: "Shop industrial-grade batteries, motors, and RTF UAV kits across India.",
  cta: "Shop now",
  destination: "All products",
  image: HERO_IMAGES[0],
  cardTemplate: "overlay",
};

function HeroStagePreview({
  card,
  cardsCount,
  activeIndex,
  onSelect,
  mobile = false,
}: {
  card: HeroContent;
  cardsCount: number;
  activeIndex: number;
  onSelect: (i: number) => void;
  mobile?: boolean;
}) {
  return (
    <div
      className={`zep-hero-composition compact card-${card.cardTemplate} ${
        mobile ? "is-mobile-sim" : ""
      }`}
    >
      <div
        className="zep-hero-art"
        style={{ backgroundImage: `url(/images/${card.image})` }}
      />
      <div className="zep-hero-shade" />
      <div className="zep-hero-frame">
        <div className="zep-hero-copy">
          {card.eyebrow && <span className="zep-hero-eyebrow">{card.eyebrow}</span>}
          <h1>
            {card.headline} <span>{card.accent}</span>
          </h1>
          <p>{card.description}</p>
          <span className="hc-template-cta">
            {card.cta || "Shop now"} <ArrowRight size={10} />
          </span>
        </div>
      </div>
      {cardsCount > 1 && (
        <div className="hc-dots">
          {Array.from({ length: cardsCount }).map((_, idx) => (
            <button
              key={idx}
              type="button"
              aria-label={`Preview slide ${idx + 1}`}
              aria-pressed={idx === activeIndex}
              onClick={() => onSelect(idx)}
              style={{
                padding: 0,
                border: 0,
                borderRadius: 4,
                background: idx === activeIndex ? "#fff" : "#ffffff8a",
                cursor: "pointer",
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export function HeroContentPage() {
  const { data: config, isLoading } = useHero();
  const save = useSaveHero();
  const { toast, show } = useToast();
  const [cards, setCards] = useState<HeroContent[] | null>(null);
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (config && !cards) setCards(config.cards);
  }, [config, cards]);

  if (isLoading || !config || !cards) return <LoadingBlock />;

  const safeIdx = Math.min(index, cards.length - 1);
  const card = cards[safeIdx];
  const dirty = JSON.stringify(cards) !== JSON.stringify(config.cards);

  const patch = (change: Partial<HeroContent>) =>
    setCards(cards.map((c, i) => (i === safeIdx ? { ...c, ...change } : c)));
  const set = (key: keyof HeroContent) => (e: { target: { value: string } }) =>
    patch({ [key]: e.target.value } as Partial<HeroContent>);

  const move = (delta: number) => {
    const to = safeIdx + delta;
    if (to < 0 || to >= cards.length) return;
    const next = [...cards];
    [next[safeIdx], next[to]] = [next[to], next[safeIdx]];
    setCards(next);
    setIndex(to);
  };

  const remove = () => {
    if (cards.length < 2) return;
    setCards(cards.filter((_, i) => i !== safeIdx));
    setIndex(Math.max(0, safeIdx - 1));
  };

  const publish = () => {
    const bad = cards.findIndex((c) => !c.headline.trim() || !c.cta.trim());
    if (bad >= 0) {
      setIndex(bad);
      return show("Every hero slide needs a headline and CTA label.");
    }
    save.mutate(
      { ...config, cards },
      { onSuccess: () => show("Hero carousel applied to storefront.") }
    );
  };

  return (
    <div className="hc-app hc-embedded">
      <div className="hc-main">
        <div className="hc-page-heading">
          <div>
            <div className="hc-kicker">STOREFRONT HERO</div>
            <h1>Hero content</h1>
            <p>Configure hero campaign slides, layouts, and responsive previews across desktop &amp; mobile.</p>
          </div>
          <div className="hc-heading-actions">
            <span className={`hc-status${dirty ? "" : " published"}`}>
              <i /> {dirty ? "Unsaved changes" : "Live on storefront"}
            </span>
            <a className="hc-preview-button" href={STORE_URL} target="_blank" rel="noopener noreferrer">
              <ExternalLink size={12} /> Open storefront
            </a>
          </div>
        </div>

        <div className="hc-save-strip">
          <div>
            <span className="hc-save-icon">
              <Sparkles size={13} />
            </span>
            <div>
              <b>{dirty ? "Draft changes ready" : "Storefront synced"}</b>
              <small>Changes published here update both web storefront and AeroPartHub mobile home screen.</small>
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="hc-btn light"
              disabled={!dirty}
              onClick={() => {
                setCards(config.cards);
                setIndex(0);
              }}
            >
              Discard changes
            </button>
            <button
              type="button"
              className="hc-btn light"
              disabled={!dirty}
              onClick={() => show("Hero draft retained in editor.")}
            >
              Save draft
            </button>
            <button
              type="button"
              className="hc-btn primary"
              disabled={save.isPending}
              onClick={publish}
            >
              <Check size={12} /> {dirty ? "Apply to storefront" : "Published"}
            </button>
          </div>
        </div>

        <section className="hc-card hc-campaign-cards">
          <div className="hc-campaign-heading">
            <div>
              <h2 style={{ margin: 0, font: '600 13px "Space Grotesk"' }}>
                Hero carousel cards ({cards.length})
              </h2>
              <p style={{ margin: "3px 0 0", color: "#768295", fontSize: 10 }}>
                Auto-advances every 5 seconds on desktop &amp; mobile. Select a slide to edit.
              </p>
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button
                type="button"
                className="hc-btn light"
                disabled={safeIdx === 0}
                onClick={() => move(-1)}
              >
                <ArrowUp size={12} /> Earlier
              </button>
              <button
                type="button"
                className="hc-btn light"
                disabled={safeIdx === cards.length - 1}
                onClick={() => move(1)}
              >
                <ArrowDown size={12} /> Later
              </button>
              <button
                type="button"
                className="hc-btn light"
                disabled={cards.length < 2}
                onClick={remove}
              >
                <Trash2 size={12} /> Remove
              </button>
              <button
                type="button"
                className="hc-btn primary"
                onClick={() => {
                  setCards([...cards, { ...BLANK_CARD }]);
                  setIndex(cards.length);
                }}
              >
                <Plus size={12} /> Add slide
              </button>
            </div>
          </div>

          <div style={{ display: "flex", gap: 10, overflowX: "auto", marginTop: 12, paddingBottom: 2 }}>
            {cards.map((c, i) => (
              <button
                type="button"
                key={i}
                className={`hc-campaign-item${i === safeIdx ? " selected" : ""}`}
                onClick={() => setIndex(i)}
              >
                <img src={`/images/${c.image}`} alt="" />
                <span>
                  <b>Slide {i + 1}</b>
                  <small>{c.headline}</small>
                </span>
              </button>
            ))}
          </div>
        </section>

        <div className="hc-editor-grid">
          <section className="hc-card hc-template-panel">
            <div className="hc-card-heading">
              <div>
                <span className="hc-step">01</span>
                <div>
                  <h2>Hero layout &amp; copy</h2>
                  <p>Headline, accent highlight, and CTA destination</p>
                </div>
              </div>
            </div>

            <div className="hc-form">
              <div className="hc-card-template-block">
                <div className="hc-template-subheading">
                  <b>Card composition template</b>
                  <small>Select visual framing</small>
                </div>
                <div className="hc-template-grid" style={{ display: "grid" }}>
                  {LAYOUTS.map((l) => (
                    <button
                      type="button"
                      key={l.id}
                      className={`hc-template-choice${card.cardTemplate === l.id ? " selected" : ""}`}
                      style={{
                        position: "relative",
                        display: "flex",
                        alignItems: "center",
                        border: card.cardTemplate === l.id ? "1.5px solid #1764d7" : "1px solid #e6ebf2",
                        borderRadius: 8,
                        background: card.cardTemplate === l.id ? "#eef4ff" : "#fff",
                        cursor: "pointer",
                        textAlign: "left",
                      }}
                      onClick={() => patch({ cardTemplate: l.id })}
                    >
                      <span
                        className={`hc-template-thumb hc-thumb-card ${l.thumbClass}`}
                        style={{
                          position: "relative",
                          flex: "none",
                          borderRadius: 6,
                          background: "#10284d",
                          overflow: "hidden",
                        }}
                      >
                        <b
                          style={{
                            position: "absolute",
                            width: 18,
                            height: 3,
                            borderRadius: 2,
                            background: "#fff",
                          }}
                        />
                        <em
                          style={{
                            position: "absolute",
                            width: 12,
                            height: 2,
                            borderRadius: 2,
                            background: "#9cc3ff",
                          }}
                        />
                      </span>
                      <span className="hc-template-label">
                        <b>{l.name}</b>
                        <small>{l.note}</small>
                      </span>
                      {card.cardTemplate === l.id && (
                        <Check size={11} className="hc-template-check" color="#1764d7" />
                      )}
                    </button>
                  ))}
                </div>
              </div>

              <label>
                Eyebrow badge (optional)
                <input value={card.eyebrow} onChange={set("eyebrow")} placeholder="INDUSTRIAL & FPV STOCK" />
              </label>

              <div className="hc-form-pair">
                <label>
                  Headline — primary line
                  <span>{card.headline.length}/40</span>
                  <input maxLength={40} value={card.headline} onChange={set("headline")} />
                </label>
                <label>
                  Headline — accent line
                  <span>{card.accent.length}/40</span>
                  <input maxLength={40} value={card.accent} onChange={set("accent")} />
                </label>
              </div>

              <label>
                Supporting description
                <span>{card.description.length}/170</span>
                <textarea maxLength={170} value={card.description} onChange={set("description")} />
              </label>

              <div className="hc-form-pair">
                <label>
                  CTA button label
                  <input value={card.cta} onChange={set("cta")} placeholder="Shop now" />
                </label>
                <label>
                  Destination category
                  <select value={card.destination} onChange={set("destination")}>
                    {DESTINATIONS.map((d) => (
                      <option key={d}>{d}</option>
                    ))}
                  </select>
                </label>
              </div>
            </div>
          </section>

          <section className="hc-card">
            <div className="hc-card-heading">
              <div>
                <span className="hc-step">02</span>
                <div>
                  <h2>Campaign visual</h2>
                  <p>Select background artwork stored in `/images/`</p>
                </div>
              </div>
            </div>
            <div className="hc-image-picker">
              <div className="hc-image-thumb">
                <img src={`/images/${card.image}`} alt={card.headline} />
                <span>{card.image}</span>
              </div>
              <div className="hc-image-actions">
                <select value={card.image} onChange={set("image")} aria-label="Hero image file">
                  {HERO_IMAGES.map((i) => (
                    <option key={i}>{i}</option>
                  ))}
                </select>
                <button
                  type="button"
                  className="hc-upload"
                  onClick={() => show("Using bundled storefront hero image catalog.")}
                >
                  Gallery asset
                </button>
              </div>
              <div className="hc-image-hint">
                <Info size={13} />
                <span>
                  Recommended <b>1920 × 840 px</b> landscape WebP or JPG for crisp wide hero framing.
                </span>
              </div>
            </div>
            <div className="hc-card-foot">
              <span>Slide target: {card.destination}</span>
              <button type="button" onClick={() => patch({ image: HERO_IMAGES[0] })}>
                Reset default visual
              </button>
            </div>
          </section>
        </div>

        <section className="hc-card hc-preview" style={{ padding: 14 }}>
          <div className="hc-preview-heading" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <div>
              <span className="hc-step">03</span>
              <div>
                <h2>Side-by-side live storefront preview</h2>
                <p>Desktop (1440px viewport) and Mobile (390px viewport)</p>
              </div>
            </div>
          </div>

          <div
            className="hc-preview-grid"
            style={{ display: "grid", gridTemplateColumns: "minmax(0, 1.5fr) minmax(200px, 240px)", gap: 14, alignItems: "start" }}
          >
            <div className="hc-preview-desktop" style={{ border: "1px solid #e6ebf2", borderRadius: 10, overflow: "hidden", background: "#fff" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "6px 10px", background: "#f8fafd", borderBottom: "1px solid #e6ebf2", fontSize: 10, color: "#525c72" }}>
                <Monitor size={12} /> <b>Desktop Storefront</b>
              </div>
              <HeroStagePreview
                card={card}
                cardsCount={cards.length}
                activeIndex={safeIdx}
                onSelect={setIndex}
              />
            </div>

            <div className="hc-preview-mobile" style={{ border: "1px solid #e6ebf2", borderRadius: 12, overflow: "hidden", background: "#fff", width: "100%" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "6px 10px", background: "#f8fafd", borderBottom: "1px solid #e6ebf2", fontSize: 10, color: "#525c72" }}>
                <Smartphone size={12} /> <b>Mobile App / Web</b>
              </div>
              <HeroStagePreview
                card={card}
                cardsCount={cards.length}
                activeIndex={safeIdx}
                onSelect={setIndex}
                mobile
              />
              <div className="hc-mobile-below">
                <span />
                <span />
                <span />
                <span />
              </div>
            </div>
          </div>
        </section>
      </div>
      {toast}
    </div>
  );
}

export function HomepageCategoriesPage() {
  const { data: stored, isLoading } = useHomeCategories();
  const save = useSaveHomeCategories();
  const { toast, show } = useToast();
  const [list, setList] = useState<HomeCategory[] | null>(null);

  useEffect(() => {
    if (stored && !list) setList(stored);
  }, [stored, list]);

  if (isLoading || !list) return <LoadingBlock />;

  const patch = (index: number, change: Partial<HomeCategory>) =>
    setList(list.map((c, i) => (i === index ? { ...c, ...change } : c)));

  const move = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= list.length) return;
    const next = [...list];
    [next[index], next[target]] = [next[target], next[index]];
    setList(next);
  };

  const addTile = () => {
    const firstImg = list[0]?.image ?? "aeroparthub-categories-drone.png";
    setList([
      ...list,
      { id: `cat-${Date.now()}`, name: "New category", label: "New category", image: firstImg, visible: true },
    ]);
  };

  const removeTile = (index: number) => {
    if (list.length <= 1) return show("Keep at least one category tile.");
    setList(list.filter((_, i) => i !== index));
  };

  const dirty = JSON.stringify(list) !== JSON.stringify(stored);
  const visibleCount = list.filter((c) => c.visible).length;

  return (
    <div className="hc-category-editor">
      <div className="hc-category-intro">
        <div>
          <div className="hc-kicker">STOREFRONT NAVIGATION</div>
          <h1>Homepage categories</h1>
          <p>Reorder, rename, toggle visibility, and preview featured category tiles rendered below the hero.</p>
        </div>
        <span className="hc-local-tag">
          <span /> {visibleCount} visible tiles
        </span>
      </div>

      <div className="hc-category-note">
        <Info size={14} />
        <span>
          <b>Display order:</b> Tiles render left-to-right on web desktop and in a 4-column grid on mobile.
        </span>
      </div>

      <div className="hc-category-workspace">
        <section className="hc-category-list">
          <header>
            <div>
              <h2>
                Featured tiles <small>{list.length} total</small>
              </h2>
              <p>Adjust display labels, target destinations, and storefront order.</p>
            </div>
            <button type="button" className="za-btn soft" onClick={addTile}>
              <Plus size={13} /> Add tile
            </button>
          </header>

          {list.map((c, i) => (
            <div key={c.id} className={`hc-category-row${c.visible ? "" : " muted"}`}>
              <div className="hc-category-row-top">
                <span className="hc-category-order">{String(i + 1).padStart(2, "0")}</span>
                <img src={`/images/${c.image}`} alt={c.label} />
                <label className="hc-category-label">
                  Display label
                  <input
                    value={c.label}
                    onChange={(e) => patch(i, { label: e.target.value })}
                  />
                </label>
              </div>

              <div className="hc-category-row-controls">
                <label>
                  Destination slug / category
                  <input
                    style={{
                      width: "100%",
                      height: 33,
                      padding: "0 8px",
                      border: "1px solid #d5dee8",
                      borderRadius: 6,
                      fontSize: 10,
                    }}
                    value={c.name}
                    onChange={(e) => patch(i, { name: e.target.value })}
                  />
                </label>
                <label>
                  Visibility
                  <select
                    value={c.visible ? "visible" : "hidden"}
                    onChange={(e) => patch(i, { visible: e.target.value === "visible" })}
                  >
                    <option value="visible">Shown on homepage</option>
                    <option value="hidden">Hidden</option>
                  </select>
                </label>
              </div>

              <div className="hc-category-actions">
                <button
                  type="button"
                  className="hc-icon-action"
                  disabled={i === 0}
                  onClick={() => move(i, -1)}
                >
                  <ArrowUp size={11} /> Up
                </button>
                <button
                  type="button"
                  className="hc-icon-action"
                  disabled={i === list.length - 1}
                  onClick={() => move(i, 1)}
                >
                  <ArrowDown size={11} /> Down
                </button>
                <button
                  type="button"
                  className="hc-icon-action"
                  onClick={() => patch(i, { visible: !c.visible })}
                >
                  {c.visible ? <EyeOff size={11} /> : <Eye size={11} />} {c.visible ? "Hide" : "Show"}
                </button>
                <button
                  type="button"
                  className="hc-icon-action danger"
                  disabled={list.length <= 1}
                  onClick={() => removeTile(i)}
                >
                  <Trash2 size={11} /> Remove
                </button>
              </div>
            </div>
          ))}

          <div className="hc-category-save">
            <div>
              <Check size={13} />
              <span>{dirty ? "Unsaved tile order edits" : "Matches live storefront"}</span>
            </div>
            {dirty && (
              <button
                type="button"
                className="za-btn soft"
                onClick={() => setList(stored ?? null)}
              >
                Reset
              </button>
            )}
            <button
              type="button"
              className="za-btn primary"
              disabled={save.isPending}
              onClick={() =>
                save.mutate(list, { onSuccess: () => show("Homepage categories applied.") })
              }
            >
              <Check size={13} /> Apply to storefront
            </button>
          </div>
        </section>

        <aside className="hc-category-preview">
          <div className="hc-preview-head">
            <div>
              <div className="hc-kicker">LIVE PREVIEW</div>
              <h2>Storefront home</h2>
            </div>
            <span>Desktop &amp; mobile strip</span>
          </div>

          <div className="hc-category-device">
            <div className="hc-category-device-top">
              <b>AEROPARTHUB</b>
              <span>Search drone parts...</span>
              <i />
            </div>
            <div className="hc-category-hero-skeleton">
              <b>Wholesale, unlocked for everyone.</b>
              <span>Industrial &amp; FPV UAV catalogue</span>
            </div>
            <div className="hc-category-preview-label">SHOP BY CATEGORY</div>
            <div className="hc-category-preview-tiles">
              {list
                .filter((c) => c.visible)
                .map((c) => (
                  <div key={c.id} className="hc-category-preview-tile">
                    <span>
                      <img src={`/images/${c.image}`} alt={c.label} />
                    </span>
                    <b>{c.label}</b>
                  </div>
                ))}
            </div>
          </div>
          <p>Visible tiles appear immediately on the storefront landing grid in this exact sequence.</p>
        </aside>
      </div>
      {toast}
    </div>
  );
}
