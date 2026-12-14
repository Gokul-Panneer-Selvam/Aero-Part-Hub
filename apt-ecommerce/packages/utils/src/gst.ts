import type { Product } from "@aeroparthub/types";

const DEFAULT_GST_RATE = 18;

export type PriceBreakdown = {
  basePrice: number;
  gstRate: number;
  totalGst: number;
  cgst: number;
  sgst: number;
  igst: number;
  customerPrice: number;
  hasConfiguredRate: boolean;
};

const roundMoney = (value: number) => Math.round((value + Number.EPSILON) * 100) / 100;

/** CGST/SGST apply to intra-state supply, IGST to inter-state. Prices shown to customers include GST. */
export function getProductPriceBreakdown(product: Product): PriceBreakdown {
  const hasConfiguredRate = typeof product.gstRate === "number" && Number.isFinite(product.gstRate) && product.gstRate >= 0;
  const gstRate = hasConfiguredRate ? product.gstRate! : DEFAULT_GST_RATE;
  const hasBasePrice = typeof product.basePrice === "number" && Number.isFinite(product.basePrice) && product.basePrice >= 0;
  const basePrice = hasBasePrice ? product.basePrice! : roundMoney(product.price / (1 + gstRate / 100));
  const customerPrice = hasBasePrice ? roundMoney(basePrice * (1 + gstRate / 100)) : roundMoney(product.price);
  const totalGst = roundMoney(customerPrice - basePrice);
  const cgst = roundMoney(totalGst / 2);
  const sgst = roundMoney(totalGst - cgst);
  return { basePrice, gstRate, totalGst, cgst, sgst, igst: totalGst, customerPrice, hasConfiguredRate };
}
