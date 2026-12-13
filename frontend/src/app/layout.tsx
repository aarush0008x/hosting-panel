import type { Metadata } from "next";
import { Providers } from "@/components/providers";
import { DEFAULT_BRAND_CONFIG } from "@/lib/brand";
import "./globals.css";

export const metadata: Metadata = {
  title: `${DEFAULT_BRAND_CONFIG.productName} — ${DEFAULT_BRAND_CONFIG.tagline}`,
  description: "Multi-distribution Linux web hosting control plane.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
