"use client";

import { useEffect, useState, type FormEvent } from "react";
import { ArrowDown, ArrowUp, Check } from "lucide-react";
import { useHero, useHomeCategories, useSaveHero, useSaveHomeCategories } from "@aeroparthub/data";
import type { HeroCardTemplate, HeroContent, HomeCategory } from "@aeroparthub/types";
import { useToast } from "@/lib/useToast";
import { STORE_URL } from "@/lib/config";
import { Heading, LoadingBlock, PageButton } from "@/components/ui";

const HERO_IMAGES = ["aeroparthub-hero.jpg"];
const DESTINATIONS = ["All products", "Deals", "Drones", "Batteries", "Motors", "Chargers"];

const LAYOUTS: { id: HeroCardTemplate; name: string; note: string }[] = [
  { id: "overlay", name: "Overlay", note: "Copy over artwork" },
  { id: "split", name: "Split", note: "Text and image planes" },
  { id: "centered", name: "Centered", note: "Campaign statement" },
  { id: "minimal", name: "Minimal", note: "Quiet typographic lead" },
];
const BLANK_CARD: HeroContent = { eyebrow: "New campaign", headline: "Headline", accent: "Accent line.", description: "Describe the offer in a sentence or two.", cta: "Shop now", destination: "All products", image: HERO_IMAGES[0], cardTemplate: "overlay" };

function HeroPreview({ card, mobile }: { card: HeroContent; mobile: boolean }) {
  return (
    <div className={`adm-hero-preview${mobile ? " mobile" : ""} ${card.cardTemplate}`}>
      <img src={`/images/${card.image}`} alt="" />
      <div>
        {card.eyebrow && <small>{card.eyebrow}</small>}
        <h3>{card.headline}<br /><span>{card.accent}</span></h3>
        <p>{card.description}</p>
        <b>{card.cta}</b>
      </div>
    </div>
  );
}

export function HeroContentPage() {
  const { data: config, isLoading } = useHero();
  const save = useSaveHero();
  const { toast, show } = useToast();
  const [cards, setCards] = useState<HeroContent[] | null>(null);
  const [index, setIndex] = useState(0);
  const [device, setDevice] = useState<"web" | "mobile">("web");
  useEffect(() => { if (config && !cards) setCards(config.cards); }, [config, cards]);
  if (isLoading || !config || !cards) return <LoadingBlock />;

  const card = cards[Math.min(index, cards.length - 1)];
  const dirty = JSON.stringify(cards) !== JSON.stringify(config.cards);
  const patch = (change: Partial<HeroContent>) => setCards(cards.map((c, i) => (i === index ? { ...c, ...change } : c)));
  const set = (key: keyof HeroContent) => (e: { target: { value: string } }) => patch({ [key]: e.target.value } as Partial<HeroContent>);
  const move = (delta: number) => {
    const to = index + delta;
    if (to < 0 || to >= cards.length) return;
    const next = [...cards];
    [next[index], next[to]] = [next[to], next[index]];
    setCards(next); setIndex(to);
  };
  const remove = () => { if (cards.length < 2) return; setCards(cards.filter((_, i) => i !== index)); setIndex(Math.max(0, index - 1)); };
  const publish = () => {
    const bad = cards.findIndex((c) => !c.headline.trim() || !c.cta.trim());
    if (bad >= 0) { setIndex(bad); return show("Every card needs a headline and a button label."); }
    save.mutate({ ...config, cards }, { onSuccess: () => show("Hero content published to the storefront.") });
  };

  return (
    <>
      <Heading title="Hero content" subtitle="The campaign banner at the top of the storefront home page." />
      <div className="adm-card adm-hero-bar">
        <div><small>STOREFRONT CONTENT</small><h2>Homepage hero</h2><p>Shape the first impression across desktop and mobile storefronts.</p></div>
        <div className="adm-head-actions">
          <a className="adm-btn" href={STORE_URL} target="_blank" rel="noopener noreferrer">Preview store</a>
          <button className="adm-btn" disabled={!dirty} onClick={() => { setCards(config.cards); setIndex(0); }}>Discard changes</button>
          <button className="adm-btn adm-btn-primary" disabled={save.isPending} onClick={publish}>{dirty ? "Apply to storefront" : "Published"}</button>
        </div>
      </div>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Hero cards · {cards.length}</h2><small>The storefront advances automatically every 5 seconds. Select a card to edit it.</small></div>
          <button className="adm-btn adm-btn-primary" onClick={() => { setCards([...cards, { ...BLANK_CARD }]); setIndex(cards.length); }}>+ Add card</button></div>
        <div className="adm-card-body">
          <div className="adm-cardstrip">
            {cards.map((c, i) => (
              <button key={i} className={i === index ? "active" : ""} onClick={() => setIndex(i)}>
                <img src={`/images/${c.image}`} alt="" /><span><b>Card {i + 1}</b><small>{c.headline}</small></span>
              </button>
            ))}
          </div>
          <div className="adm-cardstrip-actions">
            <small>Editing card {index + 1} of {cards.length}</small>
            <span>
              <button className="adm-mini" disabled={index === 0} onClick={() => move(-1)}>Move earlier</button>
              <button className="adm-mini" disabled={index === cards.length - 1} onClick={() => move(1)}>Move later</button>
              <button className="adm-mini" disabled={cards.length < 2} onClick={remove}>Remove card</button>
            </span>
          </div>
        </div>
      </section>

      <div className="adm-grid-2 adm-equal" style={{ marginTop: 14 }}>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2><span className="adm-step">01</span> Hero content</h2><small>Write the message customers see first.</small></div></div>
          <div className="adm-card-body za-form-grid">
            <div className="za-field full"><label>Card layout</label>
              <div className="adm-layouts">{LAYOUTS.map((l) => <button type="button" key={l.id} className={card.cardTemplate === l.id ? "active" : ""} onClick={() => patch({ cardTemplate: l.id })}><b>{l.name}</b><small>{l.note}</small></button>)}</div>
            </div>
            <div className="za-field full"><label>Eyebrow <small className="adm-sub" style={{ display: "inline" }}>· optional</small></label><input value={card.eyebrow} onChange={set("eyebrow")} /></div>
            <div className="za-field"><label>Headline — first line</label><input maxLength={40} value={card.headline} onChange={set("headline")} /><small className="adm-sub">{card.headline.length}/40 characters</small></div>
            <div className="za-field"><label>Headline — accent line</label><input maxLength={40} value={card.accent} onChange={set("accent")} /><small className="adm-sub">Shown in the signature accent colour</small></div>
            <div className="za-field full"><label>Supporting description</label><textarea maxLength={170} value={card.description} onChange={set("description")} /><small className="adm-sub">{card.description.length}/170 characters</small></div>
            <div className="za-field"><label>Button label</label><input value={card.cta} onChange={set("cta")} /></div>
            <div className="za-field"><label>Button destination</label><select value={card.destination} onChange={set("destination")}>{DESTINATIONS.map((d) => <option key={d}>{d}</option>)}</select></div>
          </div>
        </section>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2><span className="adm-step">02</span> Hero image</h2><small>Choose the campaign artwork.</small></div></div>
          <div className="adm-card-body">
            <div className="adm-hero-image"><img src={`/images/${card.image}`} alt="" /></div>
            <div className="za-field" style={{ marginTop: 12 }}><label>Image</label><select value={card.image} onChange={set("image")}>{HERO_IMAGES.map((i) => <option key={i}>{i}</option>)}</select></div>
            <small className="adm-sub" style={{ marginTop: 8 }}>Recommended 1920 × 840 px · JPG, PNG or WebP. Image upload needs the live media service and is not connected in this demo.</small>
          </div>
        </section>
      </div>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2><span className="adm-step">03</span> Live preview</h2><small>Check both storefront sizes before publishing.</small></div>
          <div className="adm-seg"><button className={device === "web" ? "active" : ""} onClick={() => setDevice("web")}>Web</button><button className={device === "mobile" ? "active" : ""} onClick={() => setDevice("mobile")}>Mobile</button></div></div>
        <div className="adm-card-body adm-preview-stage"><HeroPreview card={card} mobile={device === "mobile"} /></div>
      </section>
      {toast}
    </>
  );
}

export function HomepageCategoriesPage() {
  const { data: stored, isLoading } = useHomeCategories();
  const save = useSaveHomeCategories();
  const { toast, show } = useToast();
  const [list, setList] = useState<HomeCategory[] | null>(null);
  useEffect(() => { if (stored && !list) setList(stored); }, [stored, list]);
  if (isLoading || !list) return <LoadingBlock />;
  const patch = (index: number, change: Partial<HomeCategory>) => setList(list.map((c, i) => (i === index ? { ...c, ...change } : c)));
  const move = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= list.length) return;
    const next = [...list];
    [next[index], next[target]] = [next[target], next[index]];
    setList(next);
  };
  return (
    <>
      <Heading title="Homepage categories" subtitle="Choose which categories appear as tiles on the storefront home page, and their order." actions={<PageButton primary onClick={() => save.mutate(list, { onSuccess: () => show("Homepage categories applied.") })}>Apply to storefront <Check size={13} /></PageButton>} />
      <div className="adm-grid-2 adm-broadcast">
      <section className="adm-card adm-table-card"><div className="adm-card-head"><div><h2>Tile group</h2><small>Tick the tiles to show and set their order.</small></div></div><div className="adm-table-wrap"><table>
        <thead><tr><th>Show</th><th>Image</th><th>Display label</th><th>Order</th></tr></thead>
        <tbody>{list.map((c, i) => (
          <tr key={c.id}>
            <td><input type="checkbox" checked={c.visible} onChange={(e) => patch(i, { visible: e.target.checked })} aria-label={`Show ${c.name}`} /></td>
            <td><img src={`/images/${c.image}`} alt="" style={{ width: 44, height: 36, objectFit: "contain" }} /></td>
            <td><input style={{ width: "100%", minHeight: 34, border: "1px solid #dde0e8", borderRadius: 7, padding: "0 9px" }} value={c.label} onChange={(e) => patch(i, { label: e.target.value })} /><small className="za-cell-sub">{c.name}</small></td>
            <td><div className="za-inline-actions"><button className="adm-mini" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up"><ArrowUp size={12} /></button><button className="adm-mini" disabled={i === list.length - 1} onClick={() => move(i, 1)} aria-label="Move down"><ArrowDown size={12} /></button></div></td>
          </tr>
        ))}</tbody>
      </table></div></section>
      <section className="adm-card"><div className="adm-card-head"><div><h2>Storefront preview</h2><small>Below the hero</small></div></div><div className="adm-card-body adm-tiles">{list.filter((c) => c.visible).map((c) => <div key={c.id}><img src={`/images/${c.image}`} alt="" /><span>{c.label}</span></div>)}</div></section>
      </div>
      {toast}
    </>
  );
}
