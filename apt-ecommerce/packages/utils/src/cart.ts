import type { Product } from "@aeroparthub/types";

export const FREE_SHIPPING_THRESHOLD = 2499;
export const FLAT_SHIPPING = 120;
export const COUPON_RATE = 0.1;
export const CHECKOUT_TAX_RATE = 0.18;
/** Demo coupon codes accepted by the mock store. */
export const VALID_COUPONS = ["ZEP10", "WELCOME10", "BUILD10"];

export type CartLine = { product: Product; quantity: number };

export function buildCartLines(products: Product[], cart: Record<number, number>): CartLine[] {
  return products.filter((p) => cart[p.id]).map((product) => ({ product, quantity: cart[product.id] }));
}

export function computeCartTotals(lines: CartLine[], couponApplied: boolean) {
  const count = lines.reduce((s, l) => s + l.quantity, 0);
  const subtotal = lines.reduce((s, l) => s + l.product.price * l.quantity, 0);
  const shipping = subtotal >= FREE_SHIPPING_THRESHOLD ? 0 : FLAT_SHIPPING;
  const discount = couponApplied ? Math.round(subtotal * COUPON_RATE) : 0;
  const tax = Math.round((subtotal - discount) * CHECKOUT_TAX_RATE);
  const total = subtotal + shipping + tax - discount;
  return { count, subtotal, shipping, discount, tax, total };
}
