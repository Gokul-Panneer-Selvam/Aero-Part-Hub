"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { ArrowRight, Heart, LockKeyhole, LogOut, MapPin, Package, Search, ShoppingCart, Truck, UserRound } from "lucide-react";
import { useApi, useCart, useCustomerSession, useStoreConfig } from "@aeroparthub/data";
import { useQueryClient } from "@tanstack/react-query";
import { useUiStore, useSavedProductsStore } from "@aeroparthub/store";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";
import { storeTagline } from "./StoreBranding";

export function StoreUtilityBar() {
  const nav = useNav();
  const { data: config } = useStoreConfig();
  const SUPPORT_PHONE = config?.supportPhone ?? "";
  return (
    <div className="za-store-utility">
      <span><Truck size={12} /> Fast dispatch · tracked delivery options <i /> GST invoice available</span>
      <div>
        <button onClick={() => nav.go(routes.orders)}>Track order</button><i />
        <button onClick={() => nav.go(routes.support)}>Support</button><i />
        {SUPPORT_PHONE && <a href={`tel:${SUPPORT_PHONE.replace(/\s/g, "")}`}>{SUPPORT_PHONE}</a>}
      </div>
    </div>
  );
}

/** Account hover/focus dropdown. Entries deep-link to sections of /account via hash. */
function AccountMenu() {
  const nav = useNav();
  const showToast = useUiStore((s) => s.showToast);
  const { data: session } = useCustomerSession();
  const api = useApi();
  const qc = useQueryClient();
  const name = session?.user.fullName ?? "Account";
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (event.target instanceof Element && !event.target.closest(".za-account-menu-wrap")) setOpen(false);
    };
    document.addEventListener("click", close, true);
    return () => document.removeEventListener("click", close, true);
  }, []);

  const go = (path: string) => { setOpen(false); nav.go(path); };
  const logout = async () => { setOpen(false); await api.auth.logout(); qc.clear(); nav.go(routes.home); showToast("You have signed out."); };

  return (
    <div
      className="za-account-menu-wrap"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocusCapture={() => setOpen(true)}
      onBlurCapture={(event) => { if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
      onKeyDown={(event) => { if (event.key === "Escape") { setOpen(false); triggerRef.current?.focus(); } }}
    >
      <button ref={triggerRef} type="button" className="za-store-header-link" aria-label="Account menu" aria-expanded={open} aria-controls="za-account-dropdown" onClick={() => setOpen(true)}>
        <UserRound size={15} /><span>{name}</span>
      </button>
      {open && (
        <nav className="za-account-dropdown" id="za-account-dropdown" aria-label="Account menu">
          {!session && <button type="button" onClick={() => go(routes.login)}><UserRound size={15} /><span>Sign in or create account</span></button>}
          <button type="button" onClick={() => go(`${routes.account}#za-account-profile`)}><UserRound size={15} /><span>My Profile</span></button>
          <button type="button" onClick={() => go(`${routes.account}#za-account-addresses`)}><MapPin size={15} /><span>My Addresses</span></button>
          <button type="button" onClick={() => go(routes.orders)}><Package size={15} /><span>My Orders</span></button>
          <button type="button" onClick={() => go(routes.wishlist)}><Heart size={15} /><span>Wishlist</span></button>
          <button type="button" onClick={() => go(`${routes.account}#za-account-security`)}><LockKeyhole size={15} /><span>Account Security</span></button>
          {session && <button type="button" className="za-account-dropdown-logout" onClick={logout}><LogOut size={15} /><span>Logout</span></button>}
        </nav>
      )}
    </div>
  );
}

export function StoreHeader() {
  const nav = useNav();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { data: cart } = useCart();
  const cartCount = cart?.totals.itemCount ?? 0;
  const wishlistCount = useSavedProductsStore((s) => s.items.length);

  // The header search box mirrors ?q= on the catalog page.
  const urlQuery = pathname === "/products" ? searchParams.get("q") ?? "" : "";
  const [query, setQuery] = useState(urlQuery);
  useEffect(() => setQuery(urlQuery), [urlQuery]);

  const submit = () => nav.explore({ q: query.trim() || undefined });

  return (
    <header className="za-topbar">
      <div className="za-brand">
        <Link className="za-logo" href={routes.home} aria-label="AeroPartHub home"><img src="/assets/aeroparthub-logo.png" alt="AeroPartHub" /></Link>
        <span className="za-store-tagline">{storeTagline}</span>
      </div>
      <label className="za-global-search">
        <Search size={15} />
        <input value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") submit(); }} placeholder="What are we hunting for today?" />
        <button className="za-search-clear" aria-label="Search" onClick={submit}><ArrowRight size={13} /></button>
      </label>
      <div className="za-global-actions">
        <AccountMenu />
        <button className="za-store-header-link" onClick={() => nav.go(routes.wishlist)}>
          <Heart size={15} /><span>Wishlist</span>{wishlistCount > 0 && <i>{wishlistCount}</i>}
        </button>
        <button className="za-icon-button" onClick={() => nav.go(routes.cart)} aria-label={`Cart with ${cartCount} items`}>
          <ShoppingCart size={17} />{cartCount > 0 && <span className="za-count">{cartCount}</span>}
        </button>
      </div>
    </header>
  );
}
