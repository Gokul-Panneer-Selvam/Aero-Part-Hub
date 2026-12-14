import type { AbandonedCart, AuditEntry, Coupon, Deal, IncomingStock, StaffMember } from "@aeroparthub/types";

export const seedCoupons: Coupon[] = [
  { id: "cp-1", code: "BUILD10", kind: "percent", value: 10, minOrder: 2000, usageLimit: 500, used: 128, expires: "2026-12-31", active: true },
  { id: "cp-2", code: "ZEP10", kind: "percent", value: 10, minOrder: 1500, usageLimit: 300, used: 74, expires: "2026-12-15", active: true },
  { id: "cp-3", code: "WELCOME10", kind: "flat", value: 250, minOrder: 1999, usageLimit: 1000, used: 412, expires: "2026-11-30", active: false },
];

export const seedDeals: Deal[] = [
  { id: "dl-1", name: "Today’s Deal · FPV racer", productId: 1, kind: "percent", value: 17, starts: "2026-11-01", ends: "2026-11-30", active: true },
  { id: "dl-2", name: "Battery week", productId: 2, kind: "flat", value: 500, starts: "2026-11-10", ends: "2026-11-17", active: true },
  { id: "dl-3", name: "Charger clearance", productId: 4, kind: "percent", value: 13, starts: "2026-10-01", ends: "2026-10-31", active: false },
];

export const seedAbandonedCarts: AbandonedCart[] = [
  { id: "ac-1", customer: "Priya Kulkarni", email: "priya.k@example.in", items: "2 × VoltEdge 4S 1500mAh LiPo Battery", value: 4980, lastActive: "2 hours ago", reminded: false },
  { id: "ac-2", customer: "Arjun Mehta", email: "arjun.m@example.in", items: "1 × TorqueLab 2207 1750KV Brushless Motor", value: 3290, lastActive: "Yesterday", reminded: true },
  { id: "ac-3", customer: "TinkerLab Academy", email: "purchasing@tinkerlab.in", items: "12 × Circuit Quest Rover Build Kit", value: 34680, lastActive: "2 days ago", reminded: false },
];

export const seedStaff: StaffMember[] = [
  { id: "st-1", name: "Kavya Nair", email: "kavya@aeroparthub.co", roles: ["Owner/Admin"], active: true },
  { id: "st-2", name: "Dev Shah", email: "dev@aeroparthub.co", roles: ["Inventory Manager", "Order Manager"], active: true },
  { id: "st-3", name: "Ananya Bose", email: "ananya@aeroparthub.co", roles: ["Support"], active: true },
];

export const seedAudit: AuditEntry[] = [
  { id: "au-3", at: "14 Nov 2026 · 10:42 am", actor: "Kavya Nair", action: "Updated coupon", detail: "BUILD10 usage limit set to 500" },
  { id: "au-2", at: "14 Nov 2026 · 9:15 am", actor: "Dev Shah", action: "Recorded incoming stock", detail: "20 units of VoltEdge 6S 2200mAh LiPo Battery" },
  { id: "au-1", at: "13 Nov 2026 · 4:30 pm", actor: "Ananya Bose", action: "Resolved ticket", detail: "TKT-2069 · Where is my shipment?" },
];

export const seedIncomingStock: IncomingStock[] = [
  { id: "in-1", productId: 8, productName: "VoltEdge 6S 2200mAh LiPo Battery", quantity: 20, supplier: "VoltEdge Distribution", at: "14 Nov 2026" },
];
