"use client";

import { useMemo, useState, type CSSProperties } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, ArrowRight, ArrowUpRight, CircleDollarSign, PackageCheck, ShoppingCart, Users } from "lucide-react";
import { useCustomers, useOrders, useProducts, useReplacements } from "@aeroparthub/data";
import { formatMoney, salesInsights, stockState } from "@aeroparthub/utils";
import type { StoreOrder } from "@aeroparthub/types";
import { Heading, LoadingBlock, Status } from "@/components/ui";

type Window = "Daily" | "Weekly" | "Monthly" | "Custom";
const DAY = 86_400_000;
const parseDate = (s: string) => new Date(`${s} UTC`).getTime();
const label = (t: number) => new Date(t).toLocaleDateString("en-IN", { day: "2-digit", month: "short", timeZone: "UTC" });
const PALETTE = ["#1764d7", "#4e8bea", "#84b5ff", "#a8c5f1", "#dbe7f7"];

function buckets(window: Window, anchor: number) {
  if (window === "Daily") return Array.from({ length: 7 }, (_, i) => { const s = anchor - (6 - i) * DAY; return { from: s, to: s + DAY, name: label(s) }; });
  if (window === "Weekly") return Array.from({ length: 6 }, (_, i) => { const s = anchor - (5 - i) * 7 * DAY; return { from: s - 6 * DAY, to: s + DAY, name: label(s) }; });
  return Array.from({ length: 6 }, (_, i) => {
    const d = new Date(anchor); d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() - (5 - i));
    const from = d.getTime(); const e = new Date(from); e.setUTCMonth(e.getUTCMonth() + 1);
    return { from, to: e.getTime(), name: new Date(from).toLocaleDateString("en-IN", { month: "short", year: "2-digit", timeZone: "UTC" }) };
  });
}

function RevenueAreaChart({ points, fromLabel, toLabel, total }: { points: { name: string; value: number }[]; fromLabel: string; toLabel: string; total: number }) {
  const max = Math.max(...points.map((p) => p.value), 1);
  const x = (i: number) => (points.length === 1 ? 280 : 35 + (i * 515) / Math.max(points.length - 1, 1));
  const y = (v: number) => 148 - (v / max) * 112;
  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"}${x(i)},${y(p.value)}`).join(" ");
  const areaPath = points.length > 1 ? `${linePath} L${x(points.length - 1)},160 L35,160 Z` : "";

  return (
    <section className="za-card">
      <div className="za-card-head">
        <div><h2>Revenue over time</h2><small>{fromLabel} – {toLabel} · captured orders</small></div>
        <span className="za-chart-unit">INR · captured transactions</span>
      </div>
      <div className="za-card-body">
        <svg className="za-chart" viewBox="0 0 560 180" preserveAspectRatio="none" role="img" aria-label="Revenue over time line chart">
          <defs>
            <linearGradient id="adminArea" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0" stopColor="#1764d7" stopOpacity=".22" />
              <stop offset="1" stopColor="#1764d7" stopOpacity="0" />
            </linearGradient>
          </defs>
          {[24, 64, 104, 144].map((gy) => <line key={gy} x1="35" x2="550" y1={gy} y2={gy} className="za-chart-grid" />)}
          {points.length > 1 && <path className="za-chart-area" d={areaPath} />}
          {points.length > 1 && <path className="za-chart-line" d={linePath} />}
          {points.map((p, i) => (
            <g key={p.name}>
              <circle cx={x(i)} cy={y(p.value)} r="3.5" className="za-chart-dot" />
              <text x={x(i)} y="176" textAnchor="middle" fontSize="8" fill="#647184">{p.name}</text>
            </g>
          ))}
        </svg>
        <div className="za-chart-total">
          <span>Range revenue</span>
          <b>{formatMoney(total)}</b>
        </div>
      </div>
    </section>
  );
}

function OrdersBarChart({ points }: { points: { name: string; value: number }[] }) {
  const max = Math.max(...points.map((p) => p.value), 1);
  return (
    <section className="za-card">
      <div className="za-card-head">
        <div><h2>Orders over time</h2><small>Order count by period · selected range</small></div>
        <span className="za-chart-unit">ORDERS</span>
      </div>
      <div className="za-card-body">
        <div className="za-order-bars" role="img" aria-label="Orders over time">
          {points.map((p) => (
            <div className="za-order-bar-item" key={p.name}>
              <b>{p.value}</b>
              <i style={{ height: `${Math.max(10, (p.value / max) * 100)}%` }} />
              <small>{p.name}</small>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function MetricDonut({ entries, mode = "count", emptyLabel = "No activity" }: { entries: { label: string; value: number }[]; mode?: "currency" | "count"; emptyLabel?: string }) {
  const total = entries.reduce((sum, item) => sum + item.value, 0);
  if (!total) return <div className="za-empty" style={{ padding: "22px 12px" }}><small>{emptyLabel}</small></div>;
  let offset = 0;
  const stops = entries.map((entry, idx) => {
    const start = offset;
    offset += (entry.value / total) * 100;
    return `${PALETTE[idx % PALETTE.length]} ${start.toFixed(1)}% ${offset.toFixed(1)}%`;
  });
  return (
    <div className="za-donut-viz">
      <div className="za-donut-ring" style={{ "--donut-stops": `conic-gradient(${stops.join(",")})` } as CSSProperties}>
        <div className="za-donut-hole">
          <b className={mode === "currency" ? "is-currency" : ""}>{mode === "currency" ? formatMoney(total) : total}</b>
          <small>{mode === "currency" ? "Total" : "Orders"}</small>
        </div>
      </div>
      <div className="za-donut-legend">
        {entries.map((entry, idx) => (
          <div key={entry.label} style={{ "--legend-color": PALETTE[idx % PALETTE.length] } as CSSProperties}>
            <i />
            <span>{entry.label}</span>
            <b>{mode === "currency" ? formatMoney(entry.value) : entry.value} · {Math.round((entry.value / total) * 100)}%</b>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Dashboard() {
  const { data: products = [], isLoading } = useProducts();
  const { data: orders = [] } = useOrders();
  const { data: customers = [] } = useCustomers();
  const { data: replacements = [] } = useReplacements();
  const [win, setWin] = useState<Window>("Weekly");
  const [fromDate, setFromDate] = useState("2026-10-01");
  const [toDate, setToDate] = useState("2026-10-31");

  const live = useMemo(() => orders.filter((o) => o.status !== "Cancelled"), [orders]);
  const anchor = useMemo(() => {
    const ts = orders.map((o) => parseDate(o.date)).filter(Number.isFinite);
    return ts.length ? Math.max(...ts) : Date.now();
  }, [orders]);

  const series = useMemo(() => {
    if (win === "Custom") {
      const start = Math.min(parseDate(fromDate) || anchor - 6 * DAY, parseDate(toDate) || anchor);
      const end = Math.max(parseDate(fromDate) || anchor - 6 * DAY, parseDate(toDate) || anchor);
      const span = Math.max(1, Math.min(14, Math.ceil((end - start) / DAY) + 1));
      return Array.from({ length: span }, (_, i) => {
        const s = start + i * DAY;
        const inB = live.filter((o) => { const t = parseDate(o.date); return t >= s && t < s + DAY; });
        return { name: label(s), revenue: inB.reduce((sum, o) => sum + o.total, 0), count: inB.length };
      });
    }
    return buckets(win, anchor).map((b) => {
      const inB = live.filter((o) => { const t = parseDate(o.date); return t >= b.from && t < b.to; });
      return { name: b.name, revenue: inB.reduce((s, o) => s + o.total, 0), count: inB.length };
    });
  }, [live, win, anchor, fromDate, toDate]);

  if (isLoading) return <LoadingBlock label="Loading overview…" />;

  const today = live.filter((o) => parseDate(o.date) === anchor);
  const low = products.filter((p) => stockState(p.stock, p.threshold) !== "Available");
  const pendingCount = orders.filter((o) => o.status === "Ordered" || o.status === "Processing" || o.status === "Packed").length;
  const pendingRows = (["Ordered", "Processing", "Packed"] as const).map((s) => ({
    s,
    n: orders.filter((o: StoreOrder) => o.status === s).length,
    note: s === "Ordered" ? "Awaiting confirmation" : s === "Processing" ? "In fulfilment" : "Ready for manual courier booking",
  }));
  const insight = salesInsights(orders, products);
  const windowRevenue = series.reduce((s, p) => s + p.revenue, 0);
  const newBuyers = Math.max(today.length, Math.min(customers.length, live.length));

  const KPIS = [
    { label: "Revenue today", value: formatMoney(today.reduce((s, o) => s + o.total, 0)), hint: "Captured order sales", Icon: CircleDollarSign, href: "/sales-insights" },
    { label: "Orders today", value: String(today.length), hint: "Orders placed today", Icon: ShoppingCart, href: "/orders" },
    { label: "New customers", value: String(newBuyers), hint: `${customers.filter((c) => c.type === "B2B").length} business accounts`, Icon: Users, href: "/customers" },
    { label: "Low-stock items", value: String(low.length), hint: `${low.length} at or below threshold`, Icon: AlertTriangle, href: "/alerts" },
    { label: "Pending orders", value: String(pendingCount), hint: "Awaiting fulfilment", Icon: PackageCheck, href: "/orders" },
  ];

  return (
    <>
      <Heading
        group="Dashboard"
        title="Overview"
        subtitle="Today’s operating pulse, grounded in a clearly labelled local order ledger."
        actions={<Link className="za-btn" href="/sales-insights"><ArrowUpRight size={14} /> Sales insights</Link>}
      />

      <div className="za-date-panel">
        <div>
          <strong>Reporting window</strong>
          <small>Local demo order + transaction ledger · not live production data</small>
        </div>
        <div className="za-date-controls">
          <select className="za-select" value={win} aria-label="Overview date range" onChange={(e) => setWin(e.target.value as Window)}>
            <option>Daily</option><option>Weekly</option><option>Monthly</option><option>Custom</option>
          </select>
          {win === "Custom" && (
            <>
              <label>From <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} /></label>
              <label>To <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} /></label>
            </>
          )}
        </div>
      </div>

      <div className="za-kpis">
        {KPIS.map(({ label: kLabel, value, hint, Icon, href }) => (
          <Link key={kLabel} className="za-kpi" href={href}>
            <span className="za-kpi-label">{kLabel}<i className="za-kpi-icon"><Icon size={14} /></i></span>
            <strong>{value}</strong>
            <small>{hint}</small>
          </Link>
        ))}
      </div>

      <div className="za-grid-2 za-dashboard-charts" style={{ marginBottom: 13 }}>
        <RevenueAreaChart points={series.map((s) => ({ name: s.name, value: s.revenue }))} fromLabel={series[0]?.name ?? ""} toLabel={series.at(-1)?.name ?? ""} total={windowRevenue} />
        <OrdersBarChart points={series.map((s) => ({ name: s.name, value: s.count }))} />
      </div>

      <div className="za-grid-2" style={{ marginBottom: 13, gridTemplateColumns: "minmax(0,1fr)" }}>
        <section className="za-card">
          <div className="za-card-head">
            <div><h2>Revenue by category</h2><small>Captured transactions</small></div>
            <span className="za-chart-unit">INR</span>
          </div>
          <div className="za-card-body">
            <MetricDonut entries={insight.byCategory.slice(0, 5)} mode="currency" />
          </div>
        </section>
      </div>

      <div className="za-grid-2">
        <section className="za-card">
          <div className="za-card-head">
            <div><h2>Order status breakdown</h2><small>Operational status · selected range</small></div>
          </div>
          <div className="za-card-body">
            <MetricDonut entries={insight.byStatus} mode="count" />
            <p className="za-chart-footnote">Replacement activity is tracked alongside orders and summarised at right.</p>
          </div>
        </section>

        <section className="za-card">
          <div className="za-card-head">
            <div><h2>Pending work</h2><small>Orders requiring fulfilment attention</small></div>
            <Link className="za-link" href="/orders" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>Open queue <ArrowRight size={12} /></Link>
          </div>
          <div className="za-card-body">
            <div className="za-status-list">
              {pendingRows.map(({ s, n, note }) => (
                <div key={s}>
                  <Status>{s}</Status>
                  <b>{n}</b>
                  <span>{note}</span>
                </div>
              ))}
            </div>
            <Link className="za-replacement-summary" href="/returns">
              <span className="za-kpi-icon"><PackageCheck size={14} /></span>
              <span>
                <b>Replacement activity</b>
                <small>{replacements.length} requests · {orders.filter((o) => o.status === "Replaced").length} replaced orders</small>
              </span>
              <strong>{replacements.length}<small>cases</small></strong>
            </Link>
            <div className="za-demo-note"><Activity size={14} /> Figures are calculated from the recorded workspace order ledger above.</div>
          </div>
        </section>
      </div>
    </>
  );
}
