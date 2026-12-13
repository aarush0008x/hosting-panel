import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import LoginPage from "./page";
import { Providers } from "@/components/providers";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/login",
}));

describe("LoginPage", () => {
  it("validates email and password before submitting", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ error: { code: "authentication_failed", message: "Authentication required" } }),
      }),
    );

    render(
      <Providers>
        <LoginPage />
      </Providers>,
    );

    const main = screen.getByRole("main");
    fireEvent.click(within(main).getByRole("button", { name: /^sign in$/i }));
    await waitFor(() => {
      expect(screen.getByText(/enter a valid email address/i)).toBeInTheDocument();
      expect(screen.getByText(/password is required/i)).toBeInTheDocument();
    });

    vi.unstubAllGlobals();
  });
});
