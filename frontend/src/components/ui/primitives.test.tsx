import React from "react";
import { render, screen } from "@testing-library/react";
import { Alert, Badge, Button, EmptyState, Input } from "./primitives";

describe("Design System Primitives", () => {
  it("renders accessible input error state", () => {
    render(<Input label="Email" error="Enter a valid email" />);
    expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a valid email");
  });

  it("renders button loading state and disables clicks", () => {
    render(<Button loading>Saving</Button>);
    expect(screen.getByRole("button", { name: /saving/i })).toBeDisabled();
  });

  it("renders badge, alert, and empty state", () => {
    render(
      <>
        <Badge tone="success">Active</Badge>
        <Alert tone="info" title="Notice">
          System ready
        </Alert>
        <EmptyState icon={<span>*</span>} title="No servers" description="Enroll a Linux host" />
      </>,
    );
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByText("System ready")).toBeInTheDocument();
    expect(screen.getByText("No servers")).toBeInTheDocument();
  });
});
