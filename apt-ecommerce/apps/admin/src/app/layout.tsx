import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Providers } from "@/components/Providers";
import "@/styles/reset.css";
import "@/styles/storefront.css";
import "@/styles/storefront-extras.css";
import "@/styles/admin-shell.css";

export const metadata: Metadata = {
  title: { default: "AeroPartHub Admin", template: "%s · AeroPartHub Admin" },
  description: "AeroPartHub store operations console",
  icons: { icon: "/favicon.png", apple: "/apple-touch-icon.png" },
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
