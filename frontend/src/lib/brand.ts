export interface BrandConfig {
  productName: string;
  tagline: string;
  version: string;
  supportEmail: string;
}

export const DEFAULT_BRAND_CONFIG: BrandConfig = {
  productName: process.env.NEXT_PUBLIC_PRODUCT_NAME || "Hosting Panel",
  tagline: process.env.NEXT_PUBLIC_PRODUCT_TAGLINE || "Multi-Server Hosting Control Plane",
  version: "0.1.0",
  supportEmail: "support@example.invalid",
};
