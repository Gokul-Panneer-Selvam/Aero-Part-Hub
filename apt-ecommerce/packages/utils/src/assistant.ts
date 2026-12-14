import type { ChatMessage, Product, ProductType } from "@aeroparthub/types";

const IGNORED = new Set(["the", "and", "for", "with", "what", "which", "show", "find", "need", "want", "recommend", "please", "about", "from", "your", "this", "that", "product", "products"]);

/** Deterministic mock responder for the "Zep" product guide. Swap for an LLM-backed API later. */
export function mockChatResponse(text: string, products: Product[]): ChatMessage {
  const query = text.toLowerCase();
  const types: ProductType[] = [];
  if (/\b(motor|brushless|kv)\b/.test(query)) types.push("motor");
  if (/\b(battery|lipo|mah|4s|6s)\b/.test(query)) types.push("battery");
  if (/\b(charger|charging)\b/.test(query)) types.push("charger");
  if (/\b(esc|power module|flight stack|module)\b/.test(query)) types.push("module");
  if (/\b(drone|fpv|quad)\b/.test(query)) types.push("drone");

  let recommendations = types.flatMap((type) => {
    let matching = products.filter((p) => p.type === type);
    if (type === "battery" && /\b6s\b/.test(query)) matching = matching.filter((p) => p.specs.some(([, v]) => /\b6s\b/i.test(v)));
    else if (type === "battery" && /\b4s\b/.test(query)) matching = matching.filter((p) => p.specs.some(([, v]) => /\b4s\b/i.test(v)));
    return [...matching].sort((a, b) => b.rating - a.rating || b.stock - a.stock).slice(0, 1);
  });

  if (!recommendations.length) {
    const terms = (query.match(/[a-z0-9]+/g) ?? []).filter((t) => (t.length >= 3 || /^\d+s$/.test(t)) && !IGNORED.has(t));
    recommendations = products
      .map((product) => {
        const details = [product.name, product.brand, product.category, product.sku, ...product.specs.flat()].join(" ").toLowerCase();
        return { product, score: terms.reduce((s, t) => s + Number(details.includes(t)), 0) };
      })
      .filter((r) => r.score > 0)
      .sort((a, b) => b.score - a.score || b.product.rating - a.product.rating)
      .slice(0, 2)
      .map((r) => r.product);
  }

  const exact = recommendations.length > 0;
  if (!exact) recommendations = products.filter((p) => p.bestSeller).sort((a, b) => b.rating - a.rating).slice(0, 2);

  return {
    role: "assistant",
    text: exact
      ? "Here are the closest matches in the AeroPartHub catalogue. Open a product card to view its specs, price, and availability."
      : "I couldn’t find an exact match, but these popular products may help. Open a card to explore the details.",
    productIds: recommendations.map((p) => p.id),
  };
}
