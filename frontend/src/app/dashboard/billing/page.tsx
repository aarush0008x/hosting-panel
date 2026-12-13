"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, Plus } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { BillingPlanItem, InvoiceItem, PaymentGatewayStatus, PaymentItem, SubscriptionItem } from "@/types/api";

export default function BillingPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [planCode, setPlanCode] = useState("");
  const [planName, setPlanName] = useState("");
  const [planCycle, setPlanCycle] = useState("monthly");
  const [planPrice, setPlanPrice] = useState("29.00");
  const [selectedPlan, setSelectedPlan] = useState("");
  const [discountCode, setDiscountCode] = useState("");

  const canManage = hasPermission("billing:manage");

  const gateway = useQuery({
    queryKey: ["gateway-status"],
    queryFn: () => apiRequest<PaymentGatewayStatus>("/payments/gateway-status"),
    enabled: Boolean(session) && hasPermission("billing:read"),
  });

  const plans = useQuery({
    queryKey: ["billing-plans"],
    queryFn: () => apiRequest<BillingPlanItem[]>("/billing/plans"),
    enabled: Boolean(session) && hasPermission("billing:read"),
  });

  const subs = useQuery({
    queryKey: ["billing-subs", session?.active_organization.id],
    queryFn: () => apiRequest<SubscriptionItem[]>("/billing/subscriptions"),
    enabled: Boolean(session) && hasPermission("billing:read"),
  });

  const invoices = useQuery({
    queryKey: ["billing-invoices", session?.active_organization.id],
    queryFn: () => apiRequest<InvoiceItem[]>("/billing/invoices"),
    enabled: Boolean(session) && hasPermission("billing:read"),
  });

  const payments = useQuery({
    queryKey: ["billing-payments", session?.active_organization.id],
    queryFn: () => apiRequest<PaymentItem[]>("/billing/payments"),
    enabled: Boolean(session) && hasPermission("billing:read"),
  });

  const handleCreatePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/billing/plans", {
        method: "POST",
        body: JSON.stringify({ code: planCode, name: planName, billing_cycle: planCycle, price_amount: Number(planPrice) }),
      });
      setPlanCode("");
      setPlanName("");
      await queryClient.invalidateQueries({ queryKey: ["billing-plans"] });
      notify("Billing plan created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create plan", "error");
    }
  };

  const handleSubscribe = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetPlan = selectedPlan || plans.data?.[0]?.code;
    if (!targetPlan) return notify("No billing plan available", "error");
    try {
      await apiRequest("/billing/subscriptions", {
        method: "POST",
        body: JSON.stringify({ plan_code: targetPlan, discount_code: discountCode.trim() || null }),
      });
      setDiscountCode("");
      await queryClient.invalidateQueries({ queryKey: ["billing-subs"] });
      await queryClient.invalidateQueries({ queryKey: ["billing-invoices"] });
      notify("Subscription and invoice created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Subscription failed", "error");
    }
  };

  if (!hasPermission("billing:read")) {
    return <Alert tone="warning">Your role does not permit viewing billing details.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">Billing, Plans &amp; Invoices</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Subscriptions, tax-calculated invoices, payment records, and verified provider webhooks.
        </p>
      </div>

      {gateway.data && !gateway.data.configured && (
        <Alert tone="info" title={`Payment gateway (${gateway.data.provider}) status`}>
          Live gateway keys are not configured (`STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`). Webhook signature
          verification and subscription invoicing operate cleanly without storing card numbers or simulating fake charges.
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {canManage && (
          <Card>
            <CardHeader><CardTitle>Create Product / Plan</CardTitle></CardHeader>
            <CardContent>
              <form onSubmit={handleCreatePlan} className="space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <Input label="Plan code" placeholder="pro-monthly" value={planCode} onChange={(e) => setPlanCode(e.target.value)} required />
                  <Input label="Plan name" placeholder="Pro Hosting" value={planName} onChange={(e) => setPlanName(e.target.value)} required />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <Select label="Cycle" value={planCycle} onChange={(e) => setPlanCycle(e.target.value)}>
                    <option value="trial">Free Trial (14d)</option>
                    <option value="monthly">Monthly</option>
                    <option value="annual">Annual</option>
                    <option value="custom">Custom</option>
                  </Select>
                  <Input label="Price (USD)" type="number" step="0.01" value={planPrice} onChange={(e) => setPlanPrice(e.target.value)} required />
                </div>
                <Button type="submit" size="sm"><Plus className="h-3.5 w-3.5" /> Create Plan</Button>
              </form>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Start Subscription</CardTitle>
            <CardDescription>Tax rate: {gateway.data?.tax_rate_percent ?? 0}%</CardDescription>
          </CardHeader>
          <CardContent>
            {plans.data && plans.data.length > 0 ? (
              <form onSubmit={handleSubscribe} className="space-y-3">
                <Select label="Plan" value={selectedPlan || plans.data[0].code} onChange={(e) => setSelectedPlan(e.target.value)}>
                  {plans.data.map((p) => (
                    <option key={p.id} value={p.code}>{p.name} — {p.currency} {p.price_amount} ({p.billing_cycle})</option>
                  ))}
                </Select>
                <Input label="Discount code (optional)" value={discountCode} onChange={(e) => setDiscountCode(e.target.value)} />
                <Button type="submit" size="sm">Subscribe &amp; Generate Invoice</Button>
              </form>
            ) : (
              <p className="text-sm text-[var(--text-secondary)]">No active plans published yet.</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Invoices ({invoices.data?.length ?? 0}) &amp; Subscriptions ({subs.data?.length ?? 0})</CardTitle></CardHeader>
        <CardContent>
          {invoices.isLoading ? (
            <Skeleton className="h-40 w-full" />
          ) : !invoices.data?.length ? (
            <EmptyState icon={<CreditCard className="h-5 w-5" />} title="No invoices yet" description="Invoices generated by subscriptions appear here." />
          ) : (
            <Table>
              <thead>
                <tr>
                  <Th>Invoice #</Th>
                  <Th>Subtotal</Th>
                  <Th>Tax</Th>
                  <Th>Total</Th>
                  <Th>Status</Th>
                  <Th>Date</Th>
                </tr>
              </thead>
              <tbody>
                {invoices.data.map((inv) => (
                  <tr key={inv.id}>
                    <Td className="font-mono text-xs">{inv.invoice_number}</Td>
                    <Td className="text-xs">{inv.currency} {inv.subtotal_amount}</Td>
                    <Td className="text-xs">{inv.currency} {inv.tax_amount}</Td>
                    <Td className="font-medium text-xs">{inv.currency} {inv.total_amount}</Td>
                    <Td><Badge tone={inv.status === "paid" ? "success" : inv.status === "past_due" ? "danger" : "warning"}>{inv.status}</Badge></Td>
                    <Td className="text-xs text-[var(--text-muted)]">{new Date(inv.created_at).toLocaleDateString()}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
          {payments.data && payments.data.length > 0 && (
            <p className="mt-4 text-xs text-[var(--text-secondary)]">Verified payment transactions: {payments.data.length}</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
