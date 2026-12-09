---
title: "Manage billing"
description: "Switch plans, manage your payment method and billing details, buy credit packs, set a monthly budget, download invoices, and resolve failed payments in the Tenzir Platform."
canonical: https://tenzir.com/docs/guides/manage-billing
source: https://tenzir.com/docs/guides/manage-billing.md
section: "Docs"
---

# Manage billing

> Switch plans, manage your payment method and billing details, buy credit packs, set a monthly budget, download invoices, and resolve failed payments in the Tenzir Platform.

You manage your organization’s plan, payment details, credits, monthly budget, and invoices under **Settings → Billing** in the [Tenzir Platform](https://platform.tenzir.com).

Before you begin

* Viewing and changing billing settings requires the **Owner** role or a custom role with the corresponding organization billing permissions. Our [IAM reference](../reference/iam.md) lists each permission.
* Current rates and plan limits live on the [pricing page](https://tenzir.com/pricing.md).

## Switch plans

Every organization starts on **Community** with no credit card required. You can compare plans and switch between **Community** and **Enterprise** from the **Plan** section on **Settings → Billing**:

1. On Community, select **Upgrade**; on Enterprise, select **Change plan**. Both open the **Plans** dialog comparing Community and Enterprise side by side.
2. To upgrade from Community to Enterprise, select **Upgrade** under **Enterprise**. You complete setup through Stripe Checkout to start a self-serve monthly Enterprise subscription by credit card. Checkout asks for your company name and, in most countries, your VAT or tax ID; if your company doesn’t have one, [contact sales](https://tenzir.com/contact.md). For an annual or multi-year **Enterprise Contract** (PO/invoice billing, custom committed volume pricing, custom MSA/DPA, or a contractual SLA), contact an [authorized Tenzir Partner](https://tenzir.com/company/partners.md) or [Tenzir Sales](https://tenzir.com/contact.md).
3. To downgrade from Enterprise to Community, select **Downgrade** under **Community**. The Stripe Customer Portal schedules cancellation at the end of the current UTC calendar month.
4. While a downgrade is scheduled, **Settings → Billing** displays a **Scheduled downgrade** banner showing the effective date and any workspaces, deployments, ingest endpoints, or roles that exceed Community limits. Bring those resources within Community limits before period end, or select **Keep Enterprise** (in the banner or the **Plans** dialog) to cancel the scheduled downgrade.

Resources that still exceed Community limits when a month-end downgrade takes effect are restricted until your organization is back within Community limits or upgrades back to Enterprise.

## Manage billing details

Under **Payment**, select **Manage billing** to open the Stripe Customer Portal. From the portal you can:

* Add or update your payment card.
* Update your billing address and company details.
* Add or change your tax ID (such as a VAT ID).
* Review and download past invoices and receipts.

## Buy credits

On Enterprise, you can pre-purchase 12-month credit packs for whole-order volume discounts:

1. In **Settings → Billing**, go to **Credits** and select **Buy credits**.
2. In the **Buy credits** dialog, pick a preset amount or enter a custom whole-credit quantity.
3. Select **Continue to Stripe** to complete the purchase through Stripe Checkout.

Buying credits requires an active Enterprise subscription with no overdue payment. Under **Credits**, **Purchased** credits and **Free** credits (such as free starting credits or additional free credits granted by Tenzir) are drawn earliest expiry first before pay-as-you-go billing. Purchased credits activate once payment is confirmed.

## Set a monthly budget

On Enterprise, you can set an optional monthly spending budget on pay-as-you-go usage (excluding any monthly minimum shortfall, taxes, and credit pack purchases):

1. In **Settings → Billing**, go to **Monthly budget**, enter a whole-currency amount, and select **Set budget**.
2. To adjust or clear the budget later, select **Change** (or **Raise budget** once reached), edit the amount, and select **Save**, or select **Remove**.

The Platform displays a warning as monthly pay-as-you-go usage approaches your budget and a persistent notice once it is reached. After the grace period shown in the Platform, Tenzir-hosted deployments and ingest endpoints pause, and self-hosted deployments lock from configuration updates. Raise or remove the budget (or buy credits), then select **Resume deployment** on each paused deployment (or **Resume all** on **Settings → Billing**) to restart it.

## View invoices and statements

Enterprise Self-Serve bills monthly in arrears after each UTC calendar month closes. Pay-as-you-go usage, purchased credits (at what you paid for them), and free credits (at list price) all count toward the monthly minimum spend; any shortfall is billed at the end of the month.

In **Settings → Billing**, the **Invoices** section lists monthly invoices and credit pack invoices:

* Select **Open invoice** to view or download the Stripe invoice and PDF.
* Download the monthly CSV statement alongside a monthly invoice for a per-SKU usage breakdown.

## Resolve failed payments

If an invoice payment fails or an invoice cannot be finalized, **Settings → Billing** shows an alert banner with **Manage billing** (or **Billing details** for a finalization issue).

* While an invoice is overdue, Tenzir-hosted deployments and ingest endpoints pause.
* If the subscription remains unpaid, self-hosted deployments also lock from configuration updates.
* Open **Manage billing** to update your payment method and pay the overdue invoice. Once payment succeeds, hosted deployments and ingest endpoints paused only for failed payment resume automatically, and self-hosted configuration locks clear.

For invoice, payment, VAT ID, or refund questions, email <billing@tenzir.com>.

## See also

* [Guides](../guides.md)
* [Guides](../guides.md)
* [Explanations](../explanations.md)
* [Reference](../reference.md)
