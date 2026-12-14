import type { Address, ChatMessage, HeroConfig, HomeCategory, NotificationChannel, UserProfile } from "@aeroparthub/types";

export const STORE_TAGLINE = "Wholesale, unlocked for everyone.";
export const SUPPORT_EMAIL = "support@aeroparthub.co";
export const SALES_EMAIL = "sales@aeroparthub.co";
export const SUPPORT_PHONE = "+91 98765 43210";

/** Names mirror the storefront's category blueprints (design: customerCategoryNames.ts). */
export const CUSTOMER_CATEGORY_BLUEPRINT_NAMES = [
  "Brushless Motors", "Propellers", "ESC (Electronic Speed Controllers)", "Batteries", "Cells", "Chargers",
  "Avionics", "Telemetry", "Remote Control", "Camera", "Tethering System", "Power Converter",
  "Carry Case", "Composite Materials", "Airframe", "Launcher", "Tools", "Sensors",
] as const;

export const HERO_CONFIG: HeroConfig = {
  sectionTemplate: "classic",
  cards: [{
    eyebrow: "Innovation takes flight",
    headline: "Explore. Discover.",
    accent: "Innovate.",
    description: "Premium drones, advanced components and power systems — all in one place.",
    cta: "Shop the collection",
    destination: "All products",
    image: "aeroparthub-hero.jpg",
    cardTemplate: "overlay",
  }],
};

const categoryImage = (name: string) => {
  const text = name.toLowerCase();
  const type = /motor/.test(text) ? "motor"
    : /propeller|drone|airframe|camera/.test(text) ? "drone"
      : /batter|cell/.test(text) ? "battery"
        : /charger/.test(text) ? "charger"
          : /remote|case|accessor|toy/.test(text) ? "toy" : "module";
  return `aeroparthub-categories-${type}.png`;
};

/** First six blueprint categories shown on the home page (design default). */
export const HOME_CATEGORIES: HomeCategory[] = CUSTOMER_CATEGORY_BLUEPRINT_NAMES.slice(0, 6).map((name) => ({
  id: name.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
  name,
  label: name,
  image: categoryImage(name),
  visible: true,
}));

export const SEED_PROFILE: UserProfile = {
  firstName: "Arjun",
  lastName: "Mehta",
  email: "arjun.m@example.in",
  mobile: "+91 98765 43210",
  alternateContact: "",
  accountType: "B2C",
};

export const SEED_ADDRESSES: Address[] = [
  { id: 1, recipient: "Arjun Mehta", phone: "+91 98765 43210", line1: "34/2, Indiranagar 2nd Stage", line2: "", city: "Bengaluru", state: "Karnataka", postalCode: "560038", type: "Home", isDefault: true },
  { id: 2, recipient: "Arjun Mehta", phone: "+91 98765 43210", line1: "12, 2nd Cross, HSR Layout", line2: "Sector 2", city: "Bengaluru", state: "Karnataka", postalCode: "560102", type: "Office", isDefault: false },
  { id: 3, recipient: "Arjun Mehta", phone: "+91 98765 43210", line1: "789 Business Hub", line2: "", city: "Bengaluru", state: "Karnataka", postalCode: "560068", type: "Warehouse", isDefault: false },
];

export const SEED_NOTIFICATION_CHANNEL: NotificationChannel = "whatsapp";
export const SEED_WISHLIST = [3, 6];
export const SEED_CART: Record<number, number> = { 2: 1 };

export const SEED_CHAT: ChatMessage[] = [
  { role: "assistant", text: "Hi, I’m Zep — your product guide. Ask me about gear for your next build." },
  { role: "user", text: "Which motor suits a 5-inch FPV build?" },
  { role: "assistant", text: "A 1750KV motor is a good starting point for a 5-inch 6S build. Open this product to see its specs and price.", productIds: [3] },
];

export type Policy = { title: string; summary: string; details: string[] };
export const POLICIES: Record<string, Policy> = {
  DGCA: { title: "Drone & DGCA guidance", summary: "Fly responsibly. Rules depend on drone class, location, weight, and intended use.", details: ["Check the latest DGCA Digital Sky requirements before every flight.", "Verify airspace zones and local permissions for your location.", "Registration, pilot certification, and remote pilot requirements may apply.", "Product listing notes are guidance only; consult official DGCA sources for current rules."] },
  Privacy: { title: "Privacy policy", summary: "We use account, order, and support information to operate the AeroPartHub store and care for your purchases.", details: ["We collect profile details, saved addresses, orders, and support conversations.", "Payment credentials are handled by Razorpay; raw card data is not stored by AeroPartHub.", "You can request access, correction, or deletion of personal information.", "Chatbot history is retained with linked support tickets for service and audit."] },
  Returns: { title: "Replacement policy", summary: "Eligible items can be reviewed for replacement within 7 days of delivery.", details: ["Items should be returned in original condition with included accessories.", "Replacement approval is reviewed by the AeroPartHub team.", "The current workflow supports replacement only; refunds are not available here.", "Start from Orders & tracking and include photos or details that explain the issue."] },
  Shipping: { title: "Shipping policy", summary: "Standard delivery is fulfilled through DTDC. Availability and shipping charge depend on pincode and package weight.", details: ["Pincode serviceability is checked during checkout.", "Estimated delivery is shown before payment; tracking is shared at dispatch.", "Shipping charges are shown at checkout and may vary by pincode and package weight.", "Online payment is completed securely before the order is placed."] },
};
