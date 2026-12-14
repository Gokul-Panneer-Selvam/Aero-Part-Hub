"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  Bell, CalendarDays, ChevronDown, ChevronLeft, ChevronRight, Heart, Home, LifeBuoy, LockKeyhole, LogOut, Mail, MapPin,
  MessageSquareText, Package, Phone, Plus, Settings, ShieldCheck, UserRound, X,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import type { AddressInput } from "@aeroparthub/api-client";
import { useAddressMutations, useAddresses, useApi, useChangePassword, useProfile, useUpdateProfile } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage, fieldErrors } from "@aeroparthub/utils";
import { LoadingBlock, PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
const blankAddress: AddressInput = { recipient: "", phone: "", line1: "", line2: "", city: "", state: "", postalCode: "", type: "home", isDefault: false };
type Channel = "email" | "whatsapp";

export function AccountPage() {
  const nav = useNav();
  const api = useApi();
  const qc = useQueryClient();
  const showToast = useUiStore((s) => s.showToast);
  const { data: profile, isLoading, error } = useProfile();
  const { data: addresses = [] } = useAddresses(!!profile);
  const { add, update, remove } = useAddressMutations();
  const updateProfile = useUpdateProfile();
  const changePassword = useChangePassword();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [editingProfile, setEditingProfile] = useState(false);
  const [profileDraft, setProfileDraft] = useState({ fullName: "", phone: "", alternatePhone: "" });
  const [addressDraft, setAddressDraft] = useState<AddressInput>(blankAddress);
  const [editingAddressId, setEditingAddressId] = useState<string | "new" | null>(null);
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [passwordOpen, setPasswordOpen] = useState(false);
  const [password, setPassword] = useState({ current: "", next: "", confirm: "" });
  const railRef = useRef<HTMLDivElement | null>(null);

  // Header account menu deep-links here with #za-account-*.
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id && profile) window.requestAnimationFrame(() => window.requestAnimationFrame(() => jump(id)));
  }, [!!profile]); // eslint-disable-line react-hooks/exhaustive-deps

  if (isLoading) return <LoadingBlock label="Loading your account…" />;
  if (!profile) {
    return (
      <div className="za-empty">
        <strong>Sign in to see your account.</strong>{error ? errorMessage(error) : ""}
        <div style={{ marginTop: 15 }}><PageButton primary onClick={() => nav.go(routes.login)}>Sign in or create account</PageButton></div>
      </div>
    );
  }

  const initials = profile.fullName.split(/\s+/).map((w) => w.charAt(0)).slice(0, 2).join("").toUpperCase();
  const channel = (profile.preferences.notificationChannel as Channel) ?? "email";
  const channels: { key: Channel; label: string; detail: string; Icon: typeof Mail }[] = [
    { key: "whatsapp", label: "WhatsApp Updates", detail: `Order and account updates to ${profile.phone ?? "your phone"}`, Icon: MessageSquareText },
    { key: "email", label: "Email Updates", detail: `Order and account updates to ${profile.email}`, Icon: Mail },
  ];
  const fail = (e: unknown) => { setFormErrors(fieldErrors(e)); showToast(errorMessage(e)); };

  const beginAddress = (address?: (typeof addresses)[number]) => {
    setAddressDraft(address ? { recipient: address.recipient, phone: address.phone, line1: address.line1, line2: address.line2, city: address.city, state: address.state, postalCode: address.postalCode, type: address.type as AddressInput["type"], isDefault: address.isDefault } : { ...blankAddress, isDefault: addresses.length === 0 });
    setEditingAddressId(address?.id ?? "new");
    setDeleteConfirmId(null);
    setFormErrors({});
  };
  const submitAddress = (event: FormEvent) => {
    event.preventDefault();
    if (editingAddressId === null) return;
    const body = { ...addressDraft, line2: addressDraft.line2 || undefined };
    const done = (msg: string) => () => { setEditingAddressId(null); showToast(msg); };
    if (editingAddressId === "new") add.mutate(body, { onSuccess: done("Address added to your account."), onError: fail });
    else update.mutate({ id: editingAddressId, patch: body }, { onSuccess: done("Address details updated."), onError: fail });
  };
  const submitProfile = (event: FormEvent) => {
    event.preventDefault();
    updateProfile.mutate({ fullName: profileDraft.fullName, phone: profileDraft.phone || null, alternatePhone: profileDraft.alternatePhone || null }, {
      onSuccess: () => { setEditingProfile(false); showToast("Your profile details have been saved."); }, onError: fail,
    });
  };
  const submitPassword = (event: FormEvent) => {
    event.preventDefault();
    if (password.next !== password.confirm) return showToast("The new password entries do not match.");
    changePassword.mutate({ current: profile.hasPassword ? password.current : null, next: password.next }, {
      onSuccess: () => { setPassword({ current: "", next: "", confirm: "" }); setPasswordOpen(false); showToast("Password updated."); }, onError: fail,
    });
  };
  const logout = async () => { await api.auth.logout(); qc.clear(); nav.go(routes.home); showToast("You have signed out."); };
  const addr = (key: keyof AddressInput) => (event: { target: { value: string } }) => setAddressDraft({ ...addressDraft, [key]: event.target.value });
  const fieldErr = (key: string) => formErrors[key] && <small className="za-field-error">{formErrors[key]}</small>;
  const memberSince = new Date(profile.memberSince).toLocaleDateString("en-IN", { month: "short", year: "numeric" });

  return (
    <>
      <nav className="za-account-breadcrumb" aria-label="Breadcrumb"><button type="button" onClick={() => nav.go(routes.home)}>Home</button><ChevronRight size={12} /><span>My Account</span><ChevronRight size={12} /><strong>My Profile</strong></nav>
      <header className="za-account-heading">
        <div className="za-account-heading-copy"><div className="za-eyebrow">Your AeroPartHub account</div><h1>My Profile</h1><p>Manage your account details and preferences.</p></div>
        <div className="za-account-heading-banner" aria-hidden="true">
          <span className="za-account-banner-orbit" />
          <div className="za-account-banner-card"><span className="za-account-banner-avatar"><UserRound size={34} /></span><span className="za-account-banner-lines"><i /><i /></span><Settings className="za-account-banner-settings" size={25} /></div>
        </div>
      </header>

      <div className="za-account-layout">
        <aside className="za-account-sidebar">
          <div className="za-account-sidebar-profile">
            <span className="za-account-avatar za-account-avatar-sidebar">{initials}</span>
            <strong>{profile.fullName}</strong>
            <span className="za-account-sidebar-email">{profile.email}</span>
          </div>
          <button type="button" className="za-account-sidebar-toggle" aria-expanded={sidebarOpen} onClick={() => setSidebarOpen((o) => !o)}>Account menu <ChevronDown size={14} /></button>
          <nav className={sidebarOpen ? "open" : ""} aria-label="Account navigation">
            <span className="za-account-sidebar-label">ACCOUNT</span>
            <button type="button" className="active" onClick={() => { setSidebarOpen(false); jump("za-account-profile"); }}><UserRound size={15} />My Profile</button>
            <button type="button" onClick={() => nav.go(routes.orders)}><Package size={15} />My Orders</button>
            <button type="button" onClick={() => nav.go(routes.wishlist)}><Heart size={15} />My Wishlist</button>
            <button type="button" onClick={() => { setSidebarOpen(false); jump("za-account-addresses"); }}><MapPin size={15} />Saved Addresses</button>
            <button type="button" onClick={() => { setSidebarOpen(false); jump("za-account-security"); }}><LockKeyhole size={15} />Account Security</button>
            <button type="button" onClick={() => nav.go(routes.support)}><LifeBuoy size={15} />Help &amp; Support</button>
            <button type="button" className="za-account-sidebar-logout" onClick={logout}><LogOut size={15} />Log Out</button>
          </nav>
        </aside>

        <div className="za-account-main">
          <section className="za-card za-account-section za-account-profile-card" id="za-account-profile">
            <div className="za-card-head">
              <div className="za-account-section-title"><UserRound size={20} /><span><h2>Personal Information</h2><small>Update your personal details</small></span></div>
              <PageButton onClick={() => { setProfileDraft({ fullName: profile.fullName, phone: profile.phone ?? "", alternatePhone: profile.alternatePhone ?? "" }); setEditingProfile(true); }}><span className="za-account-edit-icon">✎</span> Edit</PageButton>
            </div>
            <div className="za-account-profile-body">
              <div className="za-account-avatar-wrap">
                <span className="za-account-avatar za-account-avatar-large">{initials}</span>
              </div>
              {editingProfile ? (
                <form className="za-account-profile-edit" onSubmit={submitProfile}>
                  <label className="za-account-field"><span>Full name</span><input type="text" required value={profileDraft.fullName} onChange={(e) => setProfileDraft({ ...profileDraft, fullName: e.target.value })} />{fieldErr("fullName")}</label>
                  <label className="za-account-field"><span>Email address</span><input type="email" value={profile.email} disabled /></label>
                  <label className="za-account-field"><span>Mobile number</span><input type="tel" value={profileDraft.phone} onChange={(e) => setProfileDraft({ ...profileDraft, phone: e.target.value })} />{fieldErr("phone")}</label>
                  <label className="za-account-field"><span>Alternate contact (optional)</span><input type="tel" value={profileDraft.alternatePhone} onChange={(e) => setProfileDraft({ ...profileDraft, alternatePhone: e.target.value })} />{fieldErr("alternatePhone")}</label>
                  <div className="za-account-form-actions"><PageButton primary>Save Changes</PageButton><PageButton onClick={() => setEditingProfile(false)}>Cancel</PageButton></div>
                </form>
              ) : (
                <div className="za-account-profile-details">
                  <h3>{profile.fullName}</h3>
                  <span><Mail size={14} />{profile.email}</span>
                  <span><Phone size={14} />{profile.phone ?? "No phone added"}</span>
                </div>
              )}
              <div className="za-account-membership"><span><CalendarDays size={14} />Member since {memberSince}</span><span><MapPin size={14} />India</span></div>
            </div>
          </section>

          <section className="za-card za-account-section" id="za-account-addresses">
            <div className="za-card-head">
              <div className="za-account-section-title"><MapPin size={20} /><span><h2>Saved Addresses</h2><small>Manage your delivery addresses</small></span></div>
              <PageButton primary onClick={() => beginAddress()}><Plus size={13} /> Add New Address</PageButton>
            </div>
            <div className="za-card-body">
              {addresses.length ? (
                <div className="za-account-address-carousel">
                  {addresses.length > 2 && <button className="za-account-address-arrow left" type="button" aria-label="Show previous addresses" onClick={() => railRef.current?.scrollBy({ left: -280, behavior: "smooth" })}><ChevronLeft size={16} /></button>}
                  <div className="za-account-address-rail" ref={railRef}>
                    {addresses.map((a) => (
                      <article className="za-account-address-card" key={a.id}>
                        <div className="za-account-address-top"><span style={{ textTransform: "capitalize" }}><Home size={14} />{a.type}</span>{a.isDefault && <span className="za-account-address-type default">Default</span>}</div>
                        <strong>{a.recipient}</strong><span>{a.phone}</span>
                        <p>{a.line1}{a.line2 && <><br />{a.line2}</>}<br />{a.city}, {a.state} {a.postalCode}</p>
                        {deleteConfirmId === a.id ? (
                          <div className="za-account-delete-confirm"><span>Delete this saved address?</span>
                            <button type="button" onClick={() => { remove.mutate(a.id, { onSuccess: () => { setDeleteConfirmId(null); showToast("Saved address removed."); }, onError: fail }); }}>Delete</button>
                            <button type="button" onClick={() => setDeleteConfirmId(null)}>Cancel</button>
                          </div>
                        ) : (
                          <div className="za-account-address-actions">
                            <button type="button" onClick={() => beginAddress(a)}>Edit</button>
                            <button type="button" onClick={() => setDeleteConfirmId(a.id)}>Delete</button>
                            {!a.isDefault && <button type="button" onClick={() => update.mutate({ id: a.id, patch: { isDefault: true } }, { onError: fail })}>Set as Default</button>}
                          </div>
                        )}
                      </article>
                    ))}
                  </div>
                  {addresses.length > 2 && <button className="za-account-address-arrow right" type="button" aria-label="Show more addresses" onClick={() => railRef.current?.scrollBy({ left: 280, behavior: "smooth" })}><ChevronRight size={16} /></button>}
                </div>
              ) : (
                <div className="za-account-address-empty"><MapPin size={21} /><strong>No saved addresses yet</strong><span>Add an address for a faster checkout.</span></div>
              )}

              {editingAddressId !== null && (
                <form className="za-account-address-form" onSubmit={submitAddress}>
                  <div className="za-account-address-form-heading"><strong>{editingAddressId === "new" ? "Add New Address" : "Edit Address"}</strong><button type="button" aria-label="Close address form" onClick={() => setEditingAddressId(null)}><X size={16} /></button></div>
                  <div className="za-account-form-grid">
                    <label className="za-account-field"><span>Recipient name</span><input required value={addressDraft.recipient} onChange={addr("recipient")} /></label>
                    <label className="za-account-field"><span>Phone number</span><input required type="tel" value={addressDraft.phone} onChange={addr("phone")} /></label>
                    <label className="za-account-field full"><span>Address line 1</span><input required value={addressDraft.line1} onChange={addr("line1")} /></label>
                    <label className="za-account-field full"><span>Address line 2 (optional)</span><input value={addressDraft.line2 ?? ""} onChange={addr("line2")} /></label>
                    <label className="za-account-field"><span>City</span><input required value={addressDraft.city} onChange={addr("city")} /></label>
                    <label className="za-account-field"><span>State</span><input required value={addressDraft.state} onChange={addr("state")} /></label>
                    <label className="za-account-field"><span>Postal code</span><input required inputMode="numeric" maxLength={6} value={addressDraft.postalCode} onChange={(e) => setAddressDraft({ ...addressDraft, postalCode: e.target.value.replace(/\D/g, "").slice(0, 6) })} /></label>
                    <label className="za-account-field"><span>Address type</span>
                      <select value={addressDraft.type} onChange={(e) => setAddressDraft({ ...addressDraft, type: e.target.value as AddressInput["type"] })}><option value="home">Home</option><option value="office">Office</option><option value="warehouse">Warehouse</option><option value="other">Other</option></select>
                    </label>
                    <label className="za-account-default-check"><input type="checkbox" checked={!!addressDraft.isDefault} onChange={(e) => setAddressDraft({ ...addressDraft, isDefault: e.target.checked })} /><span>Set as default address</span></label>
                  </div>
                  <div className="za-account-form-actions"><PageButton primary>Save Address</PageButton><PageButton onClick={() => setEditingAddressId(null)}>Cancel</PageButton></div>
                </form>
              )}
            </div>
          </section>

          <div className="za-account-bottom-grid">
            <section className="za-card za-account-section" id="za-account-notifications">
              <div className="za-card-head"><div className="za-account-section-title"><Bell size={20} /><span><h2>Notification Preferences</h2><small>Choose one preferred channel for receiving account and order updates from AeroPartHub.</small></span></div></div>
              <div className="za-card-body za-account-preferences" role="radiogroup" aria-label="Preferred notification channel">
                {channels.map(({ key, label, detail, Icon }) => (
                  <label className={`za-account-preference-row${channel === key ? " selected" : ""}`} key={key}>
                    <span className="za-account-preference-icon"><Icon size={18} /></span>
                    <span className="za-account-preference-copy"><strong>{label}</strong><small>{detail}</small></span>
                    <input type="radio" name="account-notification-channel" value={key} checked={channel === key} onChange={() => updateProfile.mutate({ notificationChannel: key }, { onSuccess: () => showToast("Notification preference saved."), onError: fail })} />
                  </label>
                ))}
                <small className="za-account-saved-note">Your selection is saved to your account.</small>
              </div>
            </section>

            <section className="za-card za-account-section" id="za-account-security">
              <div className="za-card-head"><div className="za-account-section-title"><ShieldCheck size={20} /><span><h2>Account Security</h2><small>Keep your account safe and secure</small></span></div></div>
              <div className="za-card-body za-account-security-body">
                {!passwordOpen ? (
                  <button className="za-account-security-row" type="button" onClick={() => setPasswordOpen(true)}><span><LockKeyhole size={15} /><strong>Change Password</strong></span><ChevronRight size={15} /></button>
                ) : (
                  <form className="za-account-password-form" onSubmit={submitPassword}>
                    <label className="za-account-field"><span>Current password</span><input required type="password" autoComplete="current-password" value={password.current} onChange={(e) => setPassword({ ...password, current: e.target.value })} /></label>
                    <label className="za-account-field"><span>New password</span><input required type="password" minLength={8} autoComplete="new-password" value={password.next} onChange={(e) => setPassword({ ...password, next: e.target.value })} /></label>
                    <label className="za-account-field"><span>Confirm new password</span><input required type="password" minLength={8} autoComplete="new-password" value={password.confirm} onChange={(e) => setPassword({ ...password, confirm: e.target.value })} /></label>
                    <div className="za-account-form-actions"><PageButton primary>Save Password</PageButton><PageButton onClick={() => { setPasswordOpen(false); setPassword({ current: "", next: "", confirm: "" }); }}>Cancel</PageButton></div>
                  </form>
                )}
              </div>
            </section>
          </div>
        </div>
      </div>
    </>
  );
}
