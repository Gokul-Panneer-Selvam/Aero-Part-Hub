import type { Metadata } from "next";
import { CartPage } from "@/features/cart/CartPage";

export const metadata: Metadata = { title: "Your cart" };

export default function Page() {
  return <CartPage />;
}
