"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, CircleAlert, CircleDollarSign, Package, ShoppingCart, Users } from "lucide-react";
import { useCustomers, useOrders, useProducts } from "@aeroparthub/data";
import { formatMoney, salesInsights, stockState } from "@aeroparthub/utils";
import type { StoreOrder } from "@aeroparthub/types";
import { LoadingBlock } from "@/components/ui";

type Window = "Daily" | "Weekly" | "Monthly";
const DAY = 86_400_000;
const parseDate = (s: string) => new Date(`${s} UTC`).getTime();
const label = (t: number, month = false) => new Date(t).toLocaleDateString("en-GB", { day: "2-digit", month: "short", ...(month ? { year: "2-digit" } : {}), timeZone: "UTC" }).replace(" ", " ");
const PALETTE = ["#1764d7", "#4e8bea", "#7fa9ee", "#a8c5f1", "#cfe0f8"];

/** Buckets for the reporting window, ending on the anchor day (the latest order, as this is a demo ledger). */
function buckets(window: Window, anchor: number) {
  if (window === "Daily") return Array.from({ length: 7 }, (_, i) => { const s = anchor - (6 - i) * DAY; return { from: s, to: s + DAY, name: label(s) }; });
  if (window === "Weekly") return Array.from({ length: 6 }, (_, i) => { const s = anchor - (5 - i) * 7 * DAY; return { from: s - 6 * DAY, to: s + DAY, name: label(s) }; });
  return Array.from({ length: 6 }, (_, i) => {
    const d = new Date(anchor); d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() - (5 - i));
    const from = d.getTime(); const e = new Date(from); e.setUTCMonth(e.getUTCMonth() + 1);
    return { from, to: e.getTime(), name: new Date(from).toLocaleDateString("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" }) };
  });
}

function LineChart({ points }: { points: { name: string; value: number }[] }) {
  const w = 560, h = 190, pad = 22;
  const max = Math.max(...points.map((p) => p.value), 1);
  const x = (i: number) => pad + (i * (w - pad * 2)) / Math.max(points.length - 1, 1);
  const y = (v: number) => h - 26 - (v / max) * (h - 52);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.value)}`).join(" ");
  return (
    <svg className="adm-chart" viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Revenue over time">
      <defs><linearGradient id="admArea" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#1764d7" stopOpacity=".18" /><stop offset="1" stopColor="#1764d7" stopOpacity="0" /></linearGradient></defs>
      {[0, 1, 2].map((i) => <line key={i} x1={pad} x2={w - pad} y1={26 + i * ((h - 52) / 2)} y2={26 + i * ((h - 52) / 2)} stroke="#e8edf3" />)}
      <path d={`${line} L${x(points.length - 1)},${h - 26} L${x(0)},${h - 26} Z`} fill="url(#admArea)" />
      <path d={line} fill="none" stroke="#1764d7" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      {points.map((p, i) => <g key={p.name}><circle cx={x(i)} cy={y(p.value)} r="4" fill="#fff" stroke="#1764d7" strokeWidth="2" /><text x={x(i)} y={h - 8} textAnchor="middle" fontSize="9" fill="#8792a5">{p.name}</text></g>)}
    </svg>
  );
}

function Bars({ points }: { points: { name: string; value: number }[] }) {
  const max = Math.max(...points.map((p) => p.value), 1);
  return (
    <div className="adm-bars" role="img" aria-label="Orders over time">
      {points.map((p) => (
        <div className="adm-bar-col" key={p.name}>
          <span>{p.value}</span>
          <i style={{ height: `${Math.max((p.value / max) * 100, p.value ? 6 : 2)}%` }} />
          <small>{p.name}</small>
        </div>
      ))}
    </div>
  );
}

function Donut({ rows, money, centre }: { rows: { label: string; value: number }[]; money?: boolean; centre: string }) {
  const total = rows.reduce((s, r) => s + r.value, 0);
  let acc = 0;
  const stops = rows.map((r, i) => { const a = acc; acc += total ? (r.value / total) * 100 : 0; return `${PALETTE[i % PALETTE.length]} ${a}% ${acc}%`; });
  return (
    <div className="adm-donut-wrap">
      <div className="adm-donut" style={{ background: total ? `conic-gradient(${stops.join(",")})` : "#eef2f7" }}><div><strong>{money ? formatMoney(total) : total}</strong><small>{centre}</small></div></div>
      <ul className="adm-legend">
        {rows.map((r, i) => (
          <li key={r.label}><i style={{ background: PALETTE[i % PALETTE.length] }} /><span>{r.label}</span><b>{money ? formatMoney(r.value) : r.value}{total ? ` · ${Math.round((r.value / total) * 100)}%` : ""}</b></li>
        ))}
      </ul>
    </div>
  );
}

export function Dashboard() {
  const { data: products = [], isLoading } = useProducts();
  const { data: orders = [] } = useOrders();
  const { data: customers = [] } = useCustomers();
  const [win, setWin] = useState<Window>("Weekly");

  const live = useMemo(() => orders.filter((o) => o.status !== "Cancelled"), [orders]);
  const anchor = useMemo(() => { const ts = orders.map((o) => parseDate(o.date)).filter(Number.isFinite); return ts.length ? Math.max(...ts) : Date.now(); }, [orders]);
  const series = useMemo(() => buckets(win, anchor).map((b) => {
    const inB = live.filter((o) => { const t = parseDate(o.date); return t >= b.from && t < b.to; });
    return { name: b.name, revenue: inB.reduce((s, o) => s + o.total, 0), count: inB.length };
  }), [live, win, anchor]);

  if (isLoading) return <LoadingBlock label="Loading overview…" />;

  const today = live.filter((o) => parseDate(o.date) === anchor);
  const low = products.filter((p) => stockState(p.stock, p.threshold) !== "Available");
  const pendingRows = (["Processing", "In transit"] as const).map((s) => ({ s, n: orders.filter((o: StoreOrder) => o.status === s).length }));
  const insight = salesInsights(orders, products);
  const windowRevenue = series.reduce((s, p) => s + p.revenue, 0);
  const KPIS = [
    { label: "Revenue today", value: formatMoney(today.reduce((s, o) => s + o.total, 0)), hint: "Captured order sales", Icon: CircleDollarSign, href: "/orders" },
    { label: "Orders today", value: String(today.length), hint: "Orders placed today", Icon: ShoppingCart, href: "/orders" },
    { label: "Customers", value: String(customers.length), hint: `${customers.filter((c) => c.type === "B2B").length} business accounts`, Icon: Users, href: "/customers" },
    { label: "Low-stock items", value: String(low.length), hint: "At or below threshold", Icon: CircleAlert, href: "/inventory" },
    { label: "Pending orders", value: String(orders.filter((o) => o.status === "Processing").length), hint: "Awaiting fulfilment", Icon: Package, href: "/orders" },
  ];

  return (
    <>
      <div className="adm-page-head">
        <div>
          <div className="adm-crumb">Workspace <span>/</span> Dashboard</div>
          <h1>Overview</h1>
          <p>Today’s operating pulse, grounded in a clearly labelled local order ledger.</p>
        </div>
        <Link className="adm-btn" href="/sales-insights"><ArrowUpRight size={13} /> Sales insights</Link>
      </div>

      <div className="adm-window">
        <div><strong>Reporting window</strong><small>Local demo order ledger · not live production data</small></div>
        <select className="adm-select" aria-label="Reporting window" value={win} onChange={(e) => setWin(e.target.value as Window)}>
          <option>Daily</option><option>Weekly</option><option>Monthly</option>
        </select>
      </div>

      <div className="adm-kpis">
        {KPIS.map(({ label: l, value, hint, Icon, href }) => (
          <Link className="adm-kpi" href={href} key={l}>
            <div className="adm-kpi-top"><span>{l}</span><span className="adm-kpi-icon"><Icon size={14} /></span></div>
            <strong>{value}</strong><small>{hint}</small>
          </Link>
        ))}
      </div>

      <div className="adm-grid-2">
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Revenue over time</h2><small>{series[0]?.name} – {series.at(-1)?.name} · captured orders</small></div><span className="adm-tag">INR · captured transactions</span></div>
          <div className="adm-card-body"><LineChart points={series.map((s) => ({ name: s.name, value: s.revenue }))} /></div>
          <div className="adm-card-foot"><span>Range revenue</span><strong>{formatMoney(windowRevenue)}</strong></div>
        </section>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Orders over time</h2><small>Order count by period · selected range</small></div><span className="adm-tag">Orders</span></div>
          <div className="adm-card-body"><Bars points={series.map((s) => ({ name: s.name, value: s.count }))} /></div>
        </section>
      </div>

      <section className="adm-card" style={{ marginTop: 14 }}>
        <div className="adm-card-head"><div><h2>Revenue by category</h2><small>Captured transactions</small></div></div>
        <div className="adm-card-body"><Donut rows={insight.byCategory.slice(0, 5)} money centre="INR" /></div>
      </section>

      <div className="adm-grid-2" style={{ marginTop: 14 }}>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Order status breakdown</h2><small>Operational status</small></div></div>
          <div className="adm-card-body"><Donut rows={insight.byStatus} centre="orders" /></div>
        </section>
        <section className="adm-card">
          <div className="adm-card-head"><div><h2>Pending work</h2><small>Orders requiring fulfilment attention</small></div><Link className="adm-link" href="/orders">Open queue →</Link></div>
          <div className="adm-card-body adm-pending">
            {pendingRows.map(({ s, n }) => (<div key={s}><span className="adm-chip">{s === "Processing" ? "Processing" : "In transit"}</span><b>{n}</b><small>{s === "Processing" ? "Awaiting dispatch" : "With the courier"}</small></div>))}
            <Link className="adm-note" href="/returns"><Package size={14} /> Replacement activity · review requests</Link>
            <p className="adm-note-text">Figures are calculated from the local demo order ledger shown above.</p>
          </div>
        </section>
      </div>
    </>
  );
}
