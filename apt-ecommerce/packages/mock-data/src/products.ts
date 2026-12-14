import type { Product, ProductType } from "@aeroparthub/types";

export const LEGACY_CATEGORY_ORDER = ["Drones", "Batteries", "Motors", "Power Modules", "Chargers", "Technical Toys", "Life's Deals"];
export const seedProducts: Product[] = [
  { id: 1, name: "AeroForge X5 FPV Racing Drone", brand: "AeroForge", category: "Drones", price: 18990, original: 22990, rating: 4.8, reviews: 128, stock: 6, threshold: 8, sku: "AF-X5-01", type: "drone", description: "A 5-inch FPV racing drone setup with a low-latency camera and 6S-compatible power system for freestyle builds.", specs: [["Frame", "5-inch carbon fibre"], ["Camera", "1200TVL low-latency"], ["Motor KV", "1750KV"], ["Battery", "6S LiPo compatible"]], bestSeller: true },
  { id: 2, name: "VoltEdge 4S 1500mAh LiPo Battery", brand: "VoltEdge", category: "Batteries", price: 2490, original: 2990, rating: 4.7, reviews: 86, stock: 34, threshold: 10, sku: "VE-4S-1500", type: "battery", description: "A 4S 1500mAh LiPo pack for compatible RC and FPV builds, with an XT60 connector and 100C discharge rating.", specs: [["Capacity", "1500mAh"], ["Voltage", "14.8V · 4S"], ["Discharge", "100C"], ["Connector", "XT60"]], bestSeller: true },
  { id: 3, name: "TorqueLab 2207 1750KV Brushless Motor", brand: "TorqueLab", category: "Motors", price: 3290, rating: 4.9, reviews: 64, stock: 19, threshold: 6, sku: "TL-2207-1750", type: "motor", description: "A 2207 1750KV brushless motor designed for responsive power in compatible FPV and custom aircraft builds.", specs: [["Motor KV", "1750KV"], ["Stator", "2207"], ["Shaft", "M5"], ["Weight", "31.4g"]] },
  { id: 4, name: "PulsePro 6S Smart Balance Charger", brand: "PulsePro", category: "Chargers", price: 6490, original: 7490, rating: 4.6, reviews: 53, stock: 8, threshold: 8, sku: "PP-6S-01", type: "charger", description: "A smart balance charger for 1–6S packs, supporting AC 100–240V input and up to 200W charge power.", specs: [["Input", "AC 100–240V"], ["Charge power", "200W"], ["Cell count", "1–6S"], ["Modes", "Balance · Storage"]] },
  { id: 5, name: "Nexus 45A 4-in-1 Power Module", brand: "Nexus", category: "Power Modules", price: 4190, rating: 4.8, reviews: 39, stock: 0, threshold: 5, sku: "NX-45A-4IN1", type: "module", description: "A 4-in-1 power module rated for 45A continuous current, with BLHeli_32 firmware for compatible flight builds.", specs: [["Current", "45A continuous"], ["Firmware", "BLHeli_32"], ["Input", "3–6S LiPo"], ["Mount", "30.5 × 30.5mm"]], preOrder: true },
  { id: 6, name: "SkyScout Mini Camera Drone", brand: "SkyScout", category: "Drones", price: 12990, original: 14990, rating: 4.7, reviews: 91, stock: 21, threshold: 6, sku: "SS-MINI-CAM", type: "drone", description: "A compact camera drone with 4K stabilized video, up to 22 minutes of flight time, and a stated 6km range.", specs: [["Flight time", "22 minutes"], ["Camera", "4K stabilized"], ["Weight", "249g"], ["Range", "6km"]], bestSeller: true },
  { id: 7, name: "Circuit Quest Rover Build Kit", brand: "Circuit Quest", category: "Technical Toys", price: 2890, original: 3490, rating: 4.9, reviews: 76, stock: 17, threshold: 5, sku: "CQ-ROVER-01", type: "toy", description: "A beginner-friendly rover build kit with Bluetooth control and an estimated 45–60 minute assembly time.", specs: [["Skill level", "Beginner friendly"], ["Age", "10+"], ["Controller", "Bluetooth"], ["Build time", "45–60 min"]] },
  { id: 8, name: "VoltEdge 6S 2200mAh LiPo Battery", brand: "VoltEdge", category: "Batteries", price: 3790, rating: 4.8, reviews: 47, stock: 3, threshold: 6, sku: "VE-6S-2200", type: "battery", description: "A 6S 2200mAh LiPo pack with a 75C discharge rating and XT60 connector for compatible aircraft builds.", specs: [["Capacity", "2200mAh"], ["Voltage", "22.2V · 6S"], ["Discharge", "75C"], ["Connector", "XT60"]] },
];
const mockCatalogNameVariants: Record<ProductType, string[]> = {
  drone: ["X6 Freestyle FPV Drone", "X7 Long-Range FPV Drone", "CineScout 3.5-inch Drone", "Mini 4K Camera Drone", "Ranger Survey Drone", "X8 Pro Racing Drone", "Scout Air 2 Camera Drone", "Swift 5-inch FPV Drone"],
  battery: ["4S 1800mAh LiPo Battery", "6S 1300mAh LiPo Battery", "4S 2200mAh LiPo Battery", "6S 1800mAh LiPo Battery", "3S 3000mAh LiPo Battery", "6S 2600mAh LiPo Battery", "4S 1500mAh LiPo Battery", "6S 2200mAh LiPo Battery"],
  motor: ["2207 1950KV Brushless Motor", "2306 1750KV Brushless Motor", "2306 2450KV Brushless Motor", "2207 1850KV Brushless Motor", "2507 1500KV Brushless Motor", "2205 2300KV Brushless Motor", "2806 1300KV Brushless Motor", "2306 1950KV Brushless Motor"],
  charger: ["8S Dual-Port Smart Charger", "6S Compact Balance Charger", "10S Workshop Charger", "4S Travel Balance Charger", "Dual 6S Smart Charger", "8S Pro Balance Charger", "AC/DC Field Charger", "6S Touchscreen Charger"],
  module: ["60A 4-in-1 Power Module", "55A Flight Stack Module", "35A Compact Power Module", "65A Pro ESC Module", "45A Flight Stack Module", "80A High-Current Module", "55A 4-in-1 Power Module", "45A Compact ESC Module"],
  toy: ["Explorer Rover Build Kit", "Smart Bot Maker Kit", "Trailblazer Rover Kit", "Circuit Lab Starter Kit", "Robo Scout Build Kit", "Sensor Rover Workshop Kit", "Mini Rover Explorer Kit", "Inventor Robotics Kit"],
};
export const generatedProducts: Product[] = Array.from({ length: 40 }, (_, index) => {
  const template = seedProducts[index % seedProducts.length];
  const variantNumber = Math.floor(index / seedProducts.length) + 1;
  const variantName = mockCatalogNameVariants[template.type][index % mockCatalogNameVariants[template.type].length];
  const priceFactor = 0.84 + ((index * 17) % 33) / 100;
  const price = Math.max(490, Math.round(template.price * priceFactor / 10) * 10);
  const original = template.original || index % 4 === 0 ? Math.round(price * 1.14) : undefined;
  const skuSuffix = String(index + 1).padStart(3, "0");
  const month = String((index % 12) + 1).padStart(2, "0");
  const day = String((index * 3 % 27) + 1).padStart(2, "0");
  return {
    ...template,
    id: 101 + index,
    name: `${template.brand} ${variantName}${variantNumber > 1 ? ` · Mk ${variantNumber}` : ""}`,
    modelNumber: `${template.sku}-M${skuSuffix}`,
    sku: `${template.sku}-M${skuSuffix}`,
    publishedAt: `2026-${month}-${day}`,
    popularityScore: 35_000 - index * 317,
    price,
    original,
    rating: Number((4.3 + (index % 7) / 10).toFixed(1)),
    reviews: template.reviews + (index + 1) * 11,
    stock: (template.stock + index * 7) % 43,
    threshold: 5 + (index % 8),
    bestSeller: index % 10 === 0,
    preOrder: !!template.preOrder && index % 3 === 0,
  };
});

export const allProducts: Product[] = [...seedProducts, ...generatedProducts];
