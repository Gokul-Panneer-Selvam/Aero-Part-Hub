"use client";

import { useEffect, useState, type ReactNode } from "react";
import { ArrowRight, ChevronLeft, ChevronRight, Clock3, Layers3, LifeBuoy, RotateCcw, ShieldCheck, ShoppingCart, Sparkles, Truck, Zap } from "lucide-react";
import { useHome, useProductList } from "@aeroparthub/data";
import { formatPaise } from "@aeroparthub/types";
import type { Home } from "@aeroparthub/types";
import { PageButton, LoadingBlock } from "@/components/common/ui";
import { ProductCard, useAddToCart } from "@/components/common/ProductCard";
import { ProductVisual } from "@/components/common/ProductVisual";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

type HeroCard = Home["hero"]["cards"][number];
type Destination = { type: string; value: string };

/** Where a hero card / category tile leads, as configured by the store owner. */
function useDestination() {
  const nav = useNav();
  return (d: Destination) => {
    if (d.type === "category") return nav.category(d.value);
    if (d.type === "product") return nav.product(d.value);
    if (d.type === "deals") return nav.explore({ deal: true });
    if (d.type === "search") return nav.explore({ q: d.value });
    return nav.explore();
  };
}

/** hh:mm:ss left until `endsAt`. */
function useCountdown(endsAt?: string) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const id = window.setInterval(() => setNow(Date.now()), 1000); return () => window.clearInterval(id); }, []);
  if (!endsAt) return null;
  const s = Math.max(0, Math.floor((new Date(endsAt).getTime() - now) / 1000));
  const pad = (n: number) => String(n).padStart(2, "0");
  return { h: pad(Math.floor(s / 3600)), m: pad(Math.floor((s % 3600) / 60)), s: pad(s % 60) };
}

/* ───────────── Hero ───────────── */

function HeroComposition({ content, sectionTemplate, imageUrl, cta, note, children }: {
  content: HeroCard; sectionTemplate: string; imageUrl: string; cta: ReactNode; note?: ReactNode; children?: ReactNode;
}) {
  const { eyebrow, headline, accent, description, cardTemplate } = content;
  return (
    <section className={`zep-hero-composition section-${sectionTemplate} card-${cardTemplate} za-templated-hero`} aria-label="Storefront campaign">
      <div className="zep-hero-art" style={{ backgroundImage: `url("${imageUrl}")` }} aria-hidden="true" />
      <div className="zep-hero-shade" aria-hidden="true" />
      <div className="zep-hero-frame">
        <div className="zep-hero-copy">
          <span className="zep-hero-eyebrow">{eyebrow}</span>
          <h1>{headline}<span>{accent}</span></h1>
          <p>{description}</p>
          {cta}
        </div>
      </div>
      {note && <div className="zep-hero-note">{note}</div>}
      {children}
    </section>
  );
}

function Hero({ home }: { home: Home }) {
  const go = useDestination();
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const cards = home.hero.cards.filter((c) => c.enabled);

  useEffect(() => {
    if (paused || cards.length < 2) return;
    const timer = window.setInterval(() => setIndex((value) => (value + 1) % cards.length), 5000);
    return () => window.clearInterval(timer);
  }, [paused, cards.length, index]);

  if (!cards.length) return <div style={{ minHeight: 310 }} aria-hidden="true" />;
  const hero = cards[index % cards.length];
  const select = (next: number) => setIndex((next + cards.length) % cards.length);

  return (
    <HeroComposition
      content={hero}
      sectionTemplate={home.hero.sectionTemplate}
      imageUrl={hero.image.url}
      cta={<PageButton primary onClick={() => go(hero.destination)} icon={<ArrowRight size={14} />}>{hero.ctaLabel}</PageButton>}
      note={cards.length === 1 ? <><Sparkles size={15} /><span>Built for your next idea</span></> : undefined}
    >
      {cards.length > 1 ? (
        <div className="za-hero-controls" aria-label="Hero slideshow controls">
          <button onClick={() => select(index - 1)} aria-label="Previous hero card">‹</button>
          <span>{index + 1} / {cards.length}</span>
          <button onClick={() => select(index + 1)} aria-label="Next hero card">›</button>
          <button onClick={() => setPaused(!paused)} aria-label={paused ? "Play hero slideshow" : "Pause hero slideshow"}>{paused ? "Play" : "Pause"}</button>
        </div>
      ) : null}
    </HeroComposition>
  );
}

/* ───────────── Page ───────────── */

function scrollTrack(id: string, left: number) {
  document.getElementById(id)?.scrollBy({ left, behavior: "smooth" });
}

export function HomePage() {
  const nav = useNav();
  const go = useDestination();
  const addToCart = useAddToCart();
  const { data: home, isLoading, error } = useHome();
  const discover = useProductList({ sort: "popularity", limit: 12 });
  const deal = home?.todaysDeal;
  const left = useCountdown(deal?.deal.endsAt);
  const discoverProducts = discover.data?.pages.flatMap((p) => p.items) ?? [];

  if (isLoading) return <LoadingBlock label="Loading the workshop…" />;
  if (error || !home) return <div className="za-empty"><strong>The storefront is not available right now.</strong>Please try again in a moment.</div>;

  return (
    <>
      <Hero home={home} />

      <nav className="za-home-categories" aria-label="Shop by category">
        <button className="za-home-category active" onClick={() => nav.explore()}>
          <span className="za-home-category-icon"><Layers3 size={24} /></span><strong>All gear</strong>
        </button>
        {home.categories.filter((c) => c.enabled).map((item) => (
          <button key={item.id} className="za-home-category" onClick={() => go(item.destination)}>
            <span className="za-home-category-icon"><img className="za-home-category-art" src={item.image.url} alt={item.image.alt} /></span>
            <strong>{item.label}</strong>
          </button>
        ))}
        <button className="za-home-category za-home-category-all" onClick={() => nav.go(routes.categories)}>
          <span className="za-home-category-icon"><ArrowRight size={23} /></span><strong>View all</strong>
        </button>
      </nav>

      <section className="za-banner za-home-quote">
        <div className="za-banner-icon"><Layers3 size={19} /></div>
        <div style={{ flex: 1 }}><strong>Building for a fleet or a very specific idea?</strong><p>Get bulk pricing, compatibility checks, and a clear quote from our build desk.</p></div>
        <PageButton primary onClick={() => nav.go(routes.quotes)}>Talk to the build desk <ArrowRight size={13} /></PageButton>
      </section>

      {deal && (
        <section className="za-home-section">
          <div className="za-home-section-head">
            <div><div className="za-eyebrow">A good time to tinker</div><h2>Today’s Deal</h2></div>
            <button className="za-link-button" onClick={() => nav.explore({ deal: true })}>View all <ArrowRight size={13} /></button>
          </div>
          <article className="za-today-deal">
            <div className="za-today-deal-copy">
              <span className="za-deal-kicker"><Zap size={13} /> Limited-time deal</span>
              {left && <div className="za-home-timer"><Clock3 size={14} /><b>{left.h}</b>:<b>{left.m}</b>:<b>{left.s}</b><small>left</small></div>}
              <h3>{deal.product.name}</h3>
              <p>Reliable gear for your next build. While this offer lasts.</p>
              <div className="za-today-price"><del>{formatPaise(deal.product.price.mrpPaise)}</del><strong>{formatPaise(deal.product.price.sellingPaise)}</strong></div>
              <PageButton primary onClick={() => nav.product(deal.product.slug)}>Shop today’s deal <ArrowRight size={13} /></PageButton>
            </div>
            <button className="za-today-deal-art" aria-label={`View ${deal.product.name}`} onClick={() => nav.product(deal.product.slug)}>
              <ProductVisual product={deal.product} large />
              <span className="za-discount-badge">{deal.product.price.discountPercent}% off</span>
            </button>
          </article>
        </section>
      )}

      {home.weekDeals.length > 0 && (
        <section className="za-home-section">
          <div className="za-home-section-head">
            <div><div className="za-eyebrow">Fresh picks for your next build</div><h2>This Week’s Deals</h2></div>
            <button className="za-link-button" onClick={() => nav.explore({ deal: true })}>View all <ArrowRight size={13} /></button>
          </div>
          <div className="za-week-deal-grid">
            {home.weekDeals.map(({ product }) => (
              <article className="za-week-deal-card" key={product.id}>
                <button className="za-week-deal-image" onClick={() => nav.product(product.slug)} aria-label={`View ${product.name}`}>
                  <ProductVisual product={product} />
                  <span className="za-discount-badge">{product.price.discountPercent}% off</span>
                </button>
                <div className="za-week-deal-copy">
                  <h3>{product.name}</h3>
                  <div>
                    <strong>{formatPaise(product.price.sellingPaise)}</strong><del>{formatPaise(product.price.mrpPaise)}</del>
                    <button className="za-week-cart" onClick={() => addToCart(product)} aria-label={`Add ${product.name} to cart`}><ShoppingCart size={14} /></button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      {home.popularProducts.length > 0 && (
        <section className="za-home-section">
          <div className="za-home-section-head">
            <div><div className="za-eyebrow">Trusted by curious builders</div><h2>Popular Products</h2><p>Customer favorites for workbenches, workshops and weekends.</p></div>
            <div className="za-home-section-tools">
              <button className="za-link-button" onClick={() => nav.explore({ sort: "popularity" })}>View all <ArrowRight size={13} /></button>
              <div className="za-home-carousel-actions">
                <button aria-label="Scroll products left" onClick={() => scrollTrack("za-popular-products", -280)}><ChevronLeft size={16} /></button>
                <button aria-label="Scroll products right" onClick={() => scrollTrack("za-popular-products", 280)}><ChevronRight size={16} /></button>
              </div>
            </div>
          </div>
          <div className="za-product-grid za-popular-products" id="za-popular-products">
            {home.popularProducts.slice(0, 8).map((product) => <ProductCard key={product.id} product={product} />)}
          </div>
        </section>
      )}

      {discoverProducts.length > 0 && (
        <section className="za-home-section">
          <div className="za-home-section-head">
            <div><div className="za-eyebrow">Keep exploring</div><h2>Discover More Products</h2></div>
            <div className="za-home-section-tools">
              <button className="za-link-button" onClick={() => nav.explore({ sort: "newest" })}>View all <ArrowRight size={13} /></button>
              <div className="za-home-carousel-actions">
                <button aria-label="Scroll discovery products left" onClick={() => scrollTrack("za-discover-products", -260)}><ChevronLeft size={16} /></button>
                <button aria-label="Scroll discovery products right" onClick={() => scrollTrack("za-discover-products", 260)}><ChevronRight size={16} /></button>
              </div>
            </div>
          </div>
          <div className="za-discover-products" id="za-discover-products">
            {discoverProducts.map((product) => (
              <button className="za-discover-card" key={product.id} onClick={() => nav.product(product.slug)}>
                <ProductVisual product={product} /><strong>{product.name}</strong><span>{formatPaise(product.price.sellingPaise)}</span>
              </button>
            ))}
          </div>
        </section>
      )}

      <section className="za-home-benefits" aria-label="Shopping benefits">
        <div><span><Truck size={19} /></span><strong>Fast Dispatch</strong><small>Tracked delivery options at checkout</small></div>
        <div><span><ShieldCheck size={19} /></span><strong>Secure Payments</strong><small>Safe checkout, every time</small></div>
        <div><span><LifeBuoy size={19} /></span><strong>Expert Support</strong><small>Help when you need it</small></div>
        <div><span><RotateCcw size={19} /></span><strong>Easy Replacements</strong><small>Helpful, clear support</small></div>
      </section>
    </>
  );
}
