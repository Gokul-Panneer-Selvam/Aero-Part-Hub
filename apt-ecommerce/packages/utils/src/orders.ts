import type { OrderLine, Product, StoreOrder } from "@aeroparthub/types";

/** Orders store a flat "2 × Product, 1 × Other" string; resolve it back to catalogue products. */
export function getOrderLines(order: StoreOrder, products: Product[]): OrderLine[] {
  const simplify = (name: string) =>
    name.toLowerCase().replace(/\b(lipo|battery|pack)\b/g, " ").replace(/[^a-z0-9]+/g, " ").trim().replace(/\s+/g, " ");
  return order.item.split(/,\s*(?=\d+\s*[×x]\s*)/).map((line, index) => {
    const match = line.match(/^(\d+)\s*[×x]\s*(.+)$/i);
    const requested = match?.[2]?.trim() ?? line.trim();
    const product =
      products.find((i) => i.name.toLowerCase() === requested.toLowerCase())
      ?? products.find((i) => simplify(i.name) === simplify(requested))
      ?? products.find((i) => requested.toLowerCase().includes(i.name.toLowerCase()) || i.name.toLowerCase().includes(requested.toLowerCase()));
    return { key: `${order.id}-${index}`, quantity: Number(match?.[1] ?? 1), name: product?.name ?? requested, product: product ?? null };
  });
}

export function statusKind(text: string): "success" | "warning" | "danger" | "violet" {
  if (/delivered|paid|available|active|resolved|quote sent|shipped/i.test(text)) return "success";
  if (/ordered|packed|low|pending|review|processing|requested|in transit|reserved/i.test(text)) return "warning";
  if (/cancelled|out of stock|failed|rejected|inactive/i.test(text)) return "danger";
  return "violet";
}
