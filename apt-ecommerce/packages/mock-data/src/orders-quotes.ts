import type { Customer, OrderSupportTicket, Quote, StoreOrder } from "@aeroparthub/types";

export const customers: Customer[] = [
  { name: "Arjun Mehta", email: "arjun.m@example.in", orders: 8, value: 42870, type: "B2C" as const, initials: "AM" },
  { name: "Priya Kulkarni", email: "priya.k@example.in", orders: 4, value: 26190, type: "B2C", initials: "PK" },
  { name: "Skybound Robotics LLP", email: "ops@skybound.in", orders: 12, value: 294500, type: "B2B", initials: "SR" },
  { name: "TinkerLab Academy", email: "purchasing@tinkerlab.in", orders: 5, value: 186400, type: "B2B", initials: "TA" },
];
export const seedOrders: StoreOrder[] = [
  {
    id: "ZP-240831",
    customer: "Arjun Mehta",
    customerEmail: "arjun.m@example.in",
    date: "28 Oct 2026",
    total: 21480,
    status: "Shipped",
    payment: "Razorpay · UPI",
    item: "AeroForge X5 FPV Racing Drone",
    track: "DTDC · D12374820",
    shipment: {
      id: "shp-ZP-240831",
      courierCompany: "DTDC",
      awb: "D12374820",
      trackingUrl: "https://www.dtdc.in/tracking/D12374820",
      dispatchDate: "2026-10-28",
      expectedDeliveryDate: "2026-11-01",
      remarks: "Handed over to Bengaluru DTDC hub",
      notifiedAt: "28 Oct 2026 · 4:15 pm",
    },
    paymentAttempts: [
      { method: "Credit card · Visa •• 4028", status: "Failed", reference: "pay_try_78F2A", amount: 21480, at: "28 Oct 2026 · 10:16 am" },
      { method: "UPI · arjun@okaxis", status: "Paid", reference: "pay_8K2Q1P", amount: 21480, at: "28 Oct 2026 · 10:21 am" },
    ],
  },
  {
    id: "ZP-240824",
    customer: "Skybound Robotics LLP",
    customerEmail: "ops@skybound.in",
    date: "27 Oct 2026",
    total: 49800,
    status: "Packed",
    payment: "Razorpay · Netbanking",
    item: "6 × VoltEdge 4S 1500mAh Battery",
    track: "Courier booking pending",
    paymentAttempts: [{ method: "Netbanking · HDFC", status: "Paid", reference: "pay_6BN2LM", amount: 49800, at: "27 Oct 2026 · 1:42 pm" }],
  },
  {
    id: "ZP-240819",
    customer: "TinkerLab Academy",
    customerEmail: "purchasing@tinkerlab.in",
    date: "26 Oct 2026",
    total: 14200,
    status: "Processing",
    payment: "Razorpay · UPI",
    item: "2 × Circuit Quest Rover Build Kit",
    track: "Being prepared",
    paymentAttempts: [{ method: "UPI · tinkerlab@okhdfc", status: "Paid", reference: "pay_4TR9KP", amount: 14200, at: "26 Oct 2026 · 11:10 am" }],
  },
  {
    id: "ZP-240811",
    customer: "Priya Kulkarni",
    customerEmail: "priya.k@example.in",
    date: "24 Oct 2026",
    total: 6490,
    status: "Delivered",
    payment: "Razorpay · UPI",
    item: "PulsePro 6S Smart Balance Charger",
    track: "Blue Dart · D12370661",
    shipment: {
      id: "shp-ZP-240811",
      courierCompany: "Blue Dart",
      awb: "D12370661",
      dispatchDate: "2026-10-24",
      expectedDeliveryDate: "2026-10-27",
      remarks: "Delivered cleanly",
      notifiedAt: "24 Oct 2026 · 5:05 pm",
    },
    paymentAttempts: [{ method: "UPI · priya@okicici", status: "Paid", reference: "pay_2D8N4C", amount: 6490, at: "24 Oct 2026 · 9:08 am" }],
  },
];
export const seedQuotes: Quote[] = [
  { id: "BQ-1048", company: "Skybound Robotics LLP", contact: "Nikhil Rao", product: "AeroForge X5 FPV Racing Drone", quantity: 24, timeline: "Within 1 month", date: "Today, 10:24 am", status: "Needs review", gstin: "27AARCS1384J1Z8", email: "nikhil@skybound.in", phone: "+91 98450 22148", notes: "Need a fleet-ready build for our field mapping team. Please confirm compatibility with our existing 6S batteries and quote volume pricing.", deliveryLocation: "Indiranagar, Bengaluru · Karnataka" },
  { id: "BQ-1043", company: "TinkerLab Academy", contact: "Meera Iyer", product: "Circuit Quest Rover Build Kit", quantity: 48, timeline: "Within 2 weeks", date: "Yesterday", status: "Quote sent", gstin: "29AACTT1201P1Z4", email: "meera@tinkerlab.in", phone: "+91 98860 14032", notes: "For the November student workshop. Please include spare sensor modules and teacher setup instructions.", deliveryLocation: "Jayanagar, Bengaluru · Karnataka" },
  { id: "BQ-1039", company: "Kiteworks Studio", contact: "Rahul Sen", product: "Custom FPV starter fleet", quantity: 12, timeline: "Flexible", date: "27 Oct 2026", status: "Needs review", gstin: "", email: "rahul@kiteworks.studio", phone: "+91 98111 60219", notes: "We are assembling a compact indoor practice fleet; open to product recommendations and staged delivery.", deliveryLocation: "Koramangala, Bengaluru · Karnataka" },
];

export const seedTickets: OrderSupportTicket[] = [
  { id: "TKT-2081", orderId: "ZP-240831", customer: "Arjun Mehta", email: "arjun.m@example.in", issue: "Battery connector compatibility", status: "Open", time: "12 min ago" },
  { id: "TKT-2078", orderId: "ZP-240811", customer: "Priya Kulkarni", email: "priya.k@example.in", issue: "Where is my shipment?", status: "Waiting", time: "43 min ago" },
  { id: "TKT-2074", orderId: "ZP-240824", customer: "Skybound Robotics LLP", email: "ops@skybound.in", issue: "GST invoice update", status: "Open", time: "2 hrs ago" },
];
