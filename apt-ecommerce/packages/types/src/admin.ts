import type { AdminRole } from "./index";

/* Admin-only domain types (marketing, staff, audit, stock receipts, broadcasts). */

export type DiscountKind = "percent" | "flat";

export type Coupon = {
  id: string;
  code: string;
  kind: DiscountKind;
  value: number;
  minOrder: number;
  usageLimit: number;
  used: number;
  expires: string; // yyyy-mm-dd
  active: boolean;
};

export type Deal = {
  id: string;
  name: string;
  productId: number;
  kind: DiscountKind;
  value: number;
  starts: string; // yyyy-mm-dd
  ends: string;
  active: boolean;
};

export type AbandonedCart = {
  id: string;
  customer: string;
  email: string;
  items: string;
  value: number;
  lastActive: string;
  reminded: boolean;
};

export type StaffMember = {
  id: string;
  name: string;
  email: string;
  roles: AdminRole[];
  active: boolean;
};

export type AuditEntry = { id: string; at: string; actor: string; action: string; detail: string };

export type IncomingStock = { id: string; productId: number; productName: string; quantity: number; supplier: string; at: string };

export type BroadcastChannel = "email" | "whatsapp" | "push";
export type BroadcastInput = { channel: BroadcastChannel; audience: string; subject: string; message: string };
export type BroadcastRecord = BroadcastInput & { id: string; at: string; recipients: number };

export type PolicyPage = { title: string; summary: string; details: string[] };
export type PolicyMap = Record<string, PolicyPage>;
