import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import ServersPage from "./page";
import { Providers } from "@/components/providers";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/dashboard/servers",
}));

describe("ServersPage", () => {
  it("renders empty server inventory from backend response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        if (url.includes("/platform/config")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              product_name: "Hosting Panel",
              tagline: "Control Plane",
              version: "0.2.0",
              support_email: "support@example.invalid",
              environment: "test",
            }),
          };
        }
        if (url.includes("/auth/me")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              user: {
                id: "u1",
                email: "admin@example.com",
                full_name: "Admin",
                is_active: true,
                email_verified: true,
                mfa_enabled: false,
                last_login_at: null,
                created_at: new Date().toISOString(),
              },
              active_organization: {
                id: "o1",
                name: "Platform",
                slug: "platform",
                account_type: "platform",
                status: "active",
                role_slug: "administrator",
                role_name: "Administrator",
                permissions: ["servers:read", "servers:manage"],
              },
              organizations: [],
              csrf_token: "csrf",
            }),
          };
        }
        return { ok: true, status: 200, json: async () => [] };
      }),
    );

    render(
      <Providers>
        <ServersPage />
      </Providers>,
    );

    await waitFor(() => {
      expect(screen.getByText(/no servers registered yet/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /register server/i })).toBeInTheDocument();
    });

    vi.unstubAllGlobals();
  });
});
