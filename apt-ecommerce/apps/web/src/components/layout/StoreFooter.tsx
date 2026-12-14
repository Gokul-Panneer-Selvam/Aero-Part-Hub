"use client";

import { Mail } from "lucide-react";
import { useStoreConfig } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";
import { StoreDownloadLinks, StoreSocialLinks, storeTagline } from "./StoreBranding";

export function StoreFooter() {
  const nav = useNav();
  const { data: config } = useStoreConfig();
  const SALES_EMAIL = config?.salesEmail ?? "";
  const showToast = useUiStore((s) => s.showToast);
  const setAssistantOpen = useUiStore((s) => s.setAssistantOpen);
  const setAssistantExpanded = useUiStore((s) => s.setAssistantExpanded);

  return (
    <footer className="za-store-footer">
      <div className="za-store-footer-main">
        <div className="za-store-footer-brand">
          <img src="/assets/aeroparthub-logo.png" alt="AeroPartHub" />
          <p>{storeTagline}</p>
          <StoreDownloadLinks />
        </div>
        <div>
          <strong>Shop</strong>
          <button onClick={() => nav.go(routes.categories)}>All categories</button>
          <button onClick={() => nav.explore({ deal: true })}>Deals</button>
          <button onClick={() => nav.explore({ sort: "popularity" })}>Popular products</button>
          <button onClick={() => nav.go(routes.quotes)}>Bulk orders</button>
        </div>
        <div>
          <strong>Support</strong>
          <button onClick={() => { setAssistantOpen(true); setAssistantExpanded(true); }}>Product guide</button>
          <button onClick={() => nav.go(routes.orders)}>Track order</button>
          <button onClick={() => nav.go(routes.support)}>Help &amp; support</button>
          <button onClick={() => nav.go(routes.policies)}>Shipping &amp; returns</button>
        </div>
        <div>
          <strong>Company</strong>
          <a href="https://aeroparthub.co/" target="_blank" rel="noopener noreferrer">About AeroPartHub</a>
          <button onClick={() => nav.go(routes.policies)}>Privacy policy</button>
          <button onClick={() => nav.go(routes.policies)}>Terms &amp; conditions</button>
          <button onClick={() => nav.go(routes.contact)}>Contact us</button>
        </div>
        <div>
          <strong>Secure payments</strong>
          <span className="za-payment-marks">VISA&nbsp; · &nbsp;UPI&nbsp; · &nbsp;RuPay</span>
          <small>Protected checkout for every build.</small>
        </div>
      </div>
      <div className="za-store-sales-contact">
        <div><strong>Sales team</strong><span>Bulk orders, product availability, and custom requests</span></div>
        <a href={`mailto:${SALES_EMAIL}`}><Mail size={14} />{SALES_EMAIL}</a>
      </div>
      <div className="za-store-footer-bottom">
        <span>© 2026 AeroPartHub. All rights reserved.</span>
        <StoreSocialLinks onUnavailable={(name) => showToast(`${name} link is not configured in this prototype.`)} />
      </div>
    </footer>
  );
}
