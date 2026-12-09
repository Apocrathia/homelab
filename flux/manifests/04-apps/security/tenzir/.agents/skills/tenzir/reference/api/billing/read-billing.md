---
title: "Read billing"
description: "How an organization is billed, its plan and currency, its Stripe Subscription billing state (status, current period, scheduled cancellation, delinquency), cached card summary, Community downgrade blockers, and offered plans."
canonical: https://tenzir.com/docs/reference/api/billing/read-billing
source: https://tenzir.com/docs/reference/api/billing/read-billing.md
section: "Docs"
---

# Read billing

> How an organization is billed, its plan and currency, its Stripe Subscription billing state (status, current period, scheduled cancellation, delinquency), cached card summary, Community downgrade blockers, and offered plans.

`GET /api/organizations/{org}/billing`

How an organization is billed, its plan and currency, its Stripe Subscription billing state (status, current period, scheduled cancellation, delinquency), cached card summary, Community downgrade blockers, and offered plans. Requires Organization.readBilling

Authentication: `apiKey` + `session` + `bearer`.

## Path parameters

* `org` (`Id / Slug`, required): An organization identified by its ID or slug

  Any of:

  * **Id** (`string`)
  * **Slug** (`string`)

## Responses

### `200`: How an organization is billed, its budget, subscription state, and the plans on offer

Media type: `application/json`

* `asOf` (`string`, required)

* `subscription` (`Subscription`, required): The plan an organization is on, and what it pays in

  * `planId` (`string | null`, required): A UUID

  * `plan` (`Plan`, required): The pinned plan, or the plan in force of the free edition it follows

    Any of:

    * **Community Plan** (`Community Plan`)

      * `id` (`string`, required): A UUID

      * `effectiveFrom` (`string`, required)

      * `edition` (`"community"`, required)

      * `terms` (`Community Terms`, required): What Community gives and costs: credit rates, daily self-hosted allowance, warning thresholds, and signup grants

        * `ingestCapBytes` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

        * `ingestCapWindowSeconds` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

        * `capWarningPercent` (`integer`, optional): The share of the cap that warns, in percent. Range: `> 0, <= 100`.

        * `ingestCreditsPerGb` (`object`, optional): Per decimal GB of ingress; self-hosted ingress within the daily UTC allowance is free, and egress has no meter

          * `tenzir` (`string`, required)
          * `customer` (`string`, required)

        * `deploymentCreditsPerHour` (`object`, optional): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

          * `tiny` (`string`, optional)
          * `small` (`string`, optional)
          * `medium` (`string`, optional)
          * `large` (`string`, optional)
          * `xlarge` (`string`, optional)

        * `selfHostedDailyAllowanceBytes` (`integer`, optional): Free self-hosted ingress per UTC day, in decimal bytes. Ingress beyond it draws credits; hosted ingress never counts toward it. Range: `> 0, <= 9007199254740991`.

        * `allowanceWarningPercent` (`integer`, optional): The share of the daily self-hosted allowance that warns when no credits remain, in percent. Range: `> 0, <= 100`.

        * `creditWarningPercent` (`integer`, optional): The share of active granted credits used at which the organization is warned that few credits remain, in percent. Range: `> 0, <= 100`.

        * `grantExpiryWarningDays` (`integer`, optional): How many days before the last active credit grant expires to warn the organization. Range: `> 0, <= 9007199254740991`.

        * `hostedAllowanceCredits` (`string | null`, required)

        * `signupGrant` (`Signup Grant Terms | null`, required): The free credits a new user gets once, on the default organization, for any usage

          * `credits` (`integer`, required): Whole credits per grant. Range: `> 0, <= 9007199254740991`.
          * `validityDays` (`integer`, required): How long the credits are valid, in days from the grant. Range: `> 0, <= 9007199254740991`.

    * **Agent Plan** (`Agent Plan`)

      * `id` (`string`, required): A UUID

      * `effectiveFrom` (`string`, required)

      * `edition` (`"agent"`, required)

      * `terms` (`Community Terms`, required): What Community gives and costs: credit rates, daily self-hosted allowance, warning thresholds, and signup grants

        * `ingestCapBytes` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

        * `ingestCapWindowSeconds` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

        * `capWarningPercent` (`integer`, optional): The share of the cap that warns, in percent. Range: `> 0, <= 100`.

        * `ingestCreditsPerGb` (`object`, optional): Per decimal GB of ingress; self-hosted ingress within the daily UTC allowance is free, and egress has no meter

          * `tenzir` (`string`, required)
          * `customer` (`string`, required)

        * `deploymentCreditsPerHour` (`object`, optional): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

          * `tiny` (`string`, optional)
          * `small` (`string`, optional)
          * `medium` (`string`, optional)
          * `large` (`string`, optional)
          * `xlarge` (`string`, optional)

        * `selfHostedDailyAllowanceBytes` (`integer`, optional): Free self-hosted ingress per UTC day, in decimal bytes. Ingress beyond it draws credits; hosted ingress never counts toward it. Range: `> 0, <= 9007199254740991`.

        * `allowanceWarningPercent` (`integer`, optional): The share of the daily self-hosted allowance that warns when no credits remain, in percent. Range: `> 0, <= 100`.

        * `creditWarningPercent` (`integer`, optional): The share of active granted credits used at which the organization is warned that few credits remain, in percent. Range: `> 0, <= 100`.

        * `grantExpiryWarningDays` (`integer`, optional): How many days before the last active credit grant expires to warn the organization. Range: `> 0, <= 9007199254740991`.

        * `hostedAllowanceCredits` (`string | null`, required)

        * `signupGrant` (`Signup Grant Terms | null`, required): The free credits a new user gets once, on the default organization, for any usage

          * `credits` (`integer`, required): Whole credits per grant. Range: `> 0, <= 9007199254740991`.
          * `validityDays` (`integer`, required): How long the credits are valid, in days from the grant. Range: `> 0, <= 9007199254740991`.

    * **Enterprise Plan** (`Enterprise Plan`)

      * `id` (`string`, required): A UUID

      * `effectiveFrom` (`string`, required)

      * `edition` (`"enterprise"`, required)

      * `terms` (`Enterprise Terms`, required): What Enterprise costs: prices, rates, and volume tiers

        * `prices` (`map<string, Prices>`, required): Per currency, in its smallest unit: one credit at list price, which PAYG always pays, and the monthly minimum spend, paid in money

          Map values:

          * `creditListPrice` (`integer`, required): One credit at list price, which PAYG always pays. Range: `> 0, <= 9007199254740991`.
          * `monthlyMinimum` (`integer`, required): The least an organization pays per calendar month, in arrears: PAYG, purchased credits at what was paid for them, and free credits at list price all count toward it, and nothing rolls over. Range: `>= 0, <= 9007199254740991`.

        * `ingestCreditsPerGb` (`object`, required): Per decimal GB of ingress; egress has no meter

          * `tenzir` (`string`, required)
          * `customer` (`string`, required)

        * `deploymentCreditsPerHour` (`object`, required): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

          * `tiny` (`string`, optional)
          * `small` (`string`, optional)
          * `medium` (`string`, optional)
          * `large` (`string`, optional)
          * `xlarge` (`string`, optional)

        * `purchaseValidityMonths` (`integer`, required) Range: `> 0, <= 9007199254740991`.

        * `purchasePresets` (`array<integer>`, required)

        * `volumeTiers` (`array<Volume Tier>`, required)

          Array items:

          * `termMonths` (`integer`, required) Range: `> 0, <= 9007199254740991`.
          * `minimumQuantity` (`integer`, required) Range: `> 0, <= 9007199254740991`.
          * `discountBps` (`integer`, required) Range: `>= 0, < 10000`.

        * `budgetWarningPercent` (`integer`, required): The share of the budget that warns, in percent. Range: `> 0, <= 100`.

        * `budgetGraceSeconds` (`object`, required): How long deployments go on after the budget is first reached in a billing period, by who hosts them: then a Tenzir-hosted one stops and a self-hosted one becomes locked

          * `tenzir` (`integer`, required) Range: `>= 0, <= 9007199254740991`.
          * `customer` (`integer`, required) Range: `>= 0, <= 9007199254740991`.

    * **Sovereign Plan** (`Sovereign Plan`)

      * `id` (`string`, required): A UUID
      * `effectiveFrom` (`string`, required)
      * `edition` (`"sovereign"`, required)

    * **Provisioned Plan** (`Provisioned Plan`)

      * `id` (`string`, required): A UUID
      * `effectiveFrom` (`string`, required)
      * `edition` (`"provisioned"`, required)

  * `currency` (`string | null`, required): An ISO 4217 code. A plan offers the currencies it has prices for, and nothing converts between them

* `monthlyBudget` (`integer | null`, required): A threshold on the PAYG ingest and infrastructure spend of a billing month, in the smallest unit of the organization currency, such as cents: 150000 is 1,500. Only whole units of the currency, such as whole dollars, make a budget. It excludes the minimum-spend shortfall, taxes and credit purchases. It warns and enforces, but never caps the invoice. Range: `> 0, <= 9007199254740991`.

* `hosting` (`array<enum>`, required): The hosting kinds of its deployments, each once: what a budget, once reached, restricts differently

* `hasIngestEndpoints` (`boolean`, optional)

* `suggestedCurrency` (`string | null`, required): An ISO 4217 code. A plan offers the currencies it has prices for, and nothing converts between them

* `community` (`Community Plan | null`, required): The free edition and its limits

  * `id` (`string`, required): A UUID

  * `effectiveFrom` (`string`, required)

  * `edition` (`"community"`, required)

  * `terms` (`Community Terms`, required): What Community gives and costs: credit rates, daily self-hosted allowance, warning thresholds, and signup grants

    * `ingestCapBytes` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

    * `ingestCapWindowSeconds` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

    * `capWarningPercent` (`integer`, optional): The share of the cap that warns, in percent. Range: `> 0, <= 100`.

    * `ingestCreditsPerGb` (`object`, optional): Per decimal GB of ingress; self-hosted ingress within the daily UTC allowance is free, and egress has no meter

      * `tenzir` (`string`, required)
      * `customer` (`string`, required)

    * `deploymentCreditsPerHour` (`object`, optional): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

      * `tiny` (`string`, optional)
      * `small` (`string`, optional)
      * `medium` (`string`, optional)
      * `large` (`string`, optional)
      * `xlarge` (`string`, optional)

    * `selfHostedDailyAllowanceBytes` (`integer`, optional): Free self-hosted ingress per UTC day, in decimal bytes. Ingress beyond it draws credits; hosted ingress never counts toward it. Range: `> 0, <= 9007199254740991`.

    * `allowanceWarningPercent` (`integer`, optional): The share of the daily self-hosted allowance that warns when no credits remain, in percent. Range: `> 0, <= 100`.

    * `creditWarningPercent` (`integer`, optional): The share of active granted credits used at which the organization is warned that few credits remain, in percent. Range: `> 0, <= 100`.

    * `grantExpiryWarningDays` (`integer`, optional): How many days before the last active credit grant expires to warn the organization. Range: `> 0, <= 9007199254740991`.

    * `hostedAllowanceCredits` (`string | null`, required)

    * `signupGrant` (`Signup Grant Terms | null`, required): The free credits a new user gets once, on the default organization, for any usage

      * `credits` (`integer`, required): Whole credits per grant. Range: `> 0, <= 9007199254740991`.
      * `validityDays` (`integer`, required): How long the credits are valid, in days from the grant. Range: `> 0, <= 9007199254740991`.

* `offers` (`array<Plan>`, required): The plans the organization can be pinned to now, besides the one it is on

  Array items:

  Any of:

  * **Community Plan** (`Community Plan`)

    * `id` (`string`, required): A UUID

    * `effectiveFrom` (`string`, required)

    * `edition` (`"community"`, required)

    * `terms` (`Community Terms`, required): What Community gives and costs: credit rates, daily self-hosted allowance, warning thresholds, and signup grants

      * `ingestCapBytes` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

      * `ingestCapWindowSeconds` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

      * `capWarningPercent` (`integer`, optional): The share of the cap that warns, in percent. Range: `> 0, <= 100`.

      * `ingestCreditsPerGb` (`object`, optional): Per decimal GB of ingress; self-hosted ingress within the daily UTC allowance is free, and egress has no meter

        * `tenzir` (`string`, required)
        * `customer` (`string`, required)

      * `deploymentCreditsPerHour` (`object`, optional): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

        * `tiny` (`string`, optional)
        * `small` (`string`, optional)
        * `medium` (`string`, optional)
        * `large` (`string`, optional)
        * `xlarge` (`string`, optional)

      * `selfHostedDailyAllowanceBytes` (`integer`, optional): Free self-hosted ingress per UTC day, in decimal bytes. Ingress beyond it draws credits; hosted ingress never counts toward it. Range: `> 0, <= 9007199254740991`.

      * `allowanceWarningPercent` (`integer`, optional): The share of the daily self-hosted allowance that warns when no credits remain, in percent. Range: `> 0, <= 100`.

      * `creditWarningPercent` (`integer`, optional): The share of active granted credits used at which the organization is warned that few credits remain, in percent. Range: `> 0, <= 100`.

      * `grantExpiryWarningDays` (`integer`, optional): How many days before the last active credit grant expires to warn the organization. Range: `> 0, <= 9007199254740991`.

      * `hostedAllowanceCredits` (`string | null`, required)

      * `signupGrant` (`Signup Grant Terms | null`, required): The free credits a new user gets once, on the default organization, for any usage

        * `credits` (`integer`, required): Whole credits per grant. Range: `> 0, <= 9007199254740991`.
        * `validityDays` (`integer`, required): How long the credits are valid, in days from the grant. Range: `> 0, <= 9007199254740991`.

  * **Agent Plan** (`Agent Plan`)

    * `id` (`string`, required): A UUID

    * `effectiveFrom` (`string`, required)

    * `edition` (`"agent"`, required)

    * `terms` (`Community Terms`, required): What Community gives and costs: credit rates, daily self-hosted allowance, warning thresholds, and signup grants

      * `ingestCapBytes` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

      * `ingestCapWindowSeconds` (`integer`, optional) Range: `> 0, <= 9007199254740991`.

      * `capWarningPercent` (`integer`, optional): The share of the cap that warns, in percent. Range: `> 0, <= 100`.

      * `ingestCreditsPerGb` (`object`, optional): Per decimal GB of ingress; self-hosted ingress within the daily UTC allowance is free, and egress has no meter

        * `tenzir` (`string`, required)
        * `customer` (`string`, required)

      * `deploymentCreditsPerHour` (`object`, optional): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

        * `tiny` (`string`, optional)
        * `small` (`string`, optional)
        * `medium` (`string`, optional)
        * `large` (`string`, optional)
        * `xlarge` (`string`, optional)

      * `selfHostedDailyAllowanceBytes` (`integer`, optional): Free self-hosted ingress per UTC day, in decimal bytes. Ingress beyond it draws credits; hosted ingress never counts toward it. Range: `> 0, <= 9007199254740991`.

      * `allowanceWarningPercent` (`integer`, optional): The share of the daily self-hosted allowance that warns when no credits remain, in percent. Range: `> 0, <= 100`.

      * `creditWarningPercent` (`integer`, optional): The share of active granted credits used at which the organization is warned that few credits remain, in percent. Range: `> 0, <= 100`.

      * `grantExpiryWarningDays` (`integer`, optional): How many days before the last active credit grant expires to warn the organization. Range: `> 0, <= 9007199254740991`.

      * `hostedAllowanceCredits` (`string | null`, required)

      * `signupGrant` (`Signup Grant Terms | null`, required): The free credits a new user gets once, on the default organization, for any usage

        * `credits` (`integer`, required): Whole credits per grant. Range: `> 0, <= 9007199254740991`.
        * `validityDays` (`integer`, required): How long the credits are valid, in days from the grant. Range: `> 0, <= 9007199254740991`.

  * **Enterprise Plan** (`Enterprise Plan`)

    * `id` (`string`, required): A UUID

    * `effectiveFrom` (`string`, required)

    * `edition` (`"enterprise"`, required)

    * `terms` (`Enterprise Terms`, required): What Enterprise costs: prices, rates, and volume tiers

      * `prices` (`map<string, Prices>`, required): Per currency, in its smallest unit: one credit at list price, which PAYG always pays, and the monthly minimum spend, paid in money

        Map values:

        * `creditListPrice` (`integer`, required): One credit at list price, which PAYG always pays. Range: `> 0, <= 9007199254740991`.
        * `monthlyMinimum` (`integer`, required): The least an organization pays per calendar month, in arrears: PAYG, purchased credits at what was paid for them, and free credits at list price all count toward it, and nothing rolls over. Range: `>= 0, <= 9007199254740991`.

      * `ingestCreditsPerGb` (`object`, required): Per decimal GB of ingress; egress has no meter

        * `tenzir` (`string`, required)
        * `customer` (`string`, required)

      * `deploymentCreditsPerHour` (`object`, required): Per running hour of a Tenzir-hosted deployment. A size without a rate is not offered; self-hosted deployments have no such charge

        * `tiny` (`string`, optional)
        * `small` (`string`, optional)
        * `medium` (`string`, optional)
        * `large` (`string`, optional)
        * `xlarge` (`string`, optional)

      * `purchaseValidityMonths` (`integer`, required) Range: `> 0, <= 9007199254740991`.

      * `purchasePresets` (`array<integer>`, required)

      * `volumeTiers` (`array<Volume Tier>`, required)

        Array items:

        * `termMonths` (`integer`, required) Range: `> 0, <= 9007199254740991`.
        * `minimumQuantity` (`integer`, required) Range: `> 0, <= 9007199254740991`.
        * `discountBps` (`integer`, required) Range: `>= 0, < 10000`.

      * `budgetWarningPercent` (`integer`, required): The share of the budget that warns, in percent. Range: `> 0, <= 100`.

      * `budgetGraceSeconds` (`object`, required): How long deployments go on after the budget is first reached in a billing period, by who hosts them: then a Tenzir-hosted one stops and a self-hosted one becomes locked

        * `tenzir` (`integer`, required) Range: `>= 0, <= 9007199254740991`.
        * `customer` (`integer`, required) Range: `>= 0, <= 9007199254740991`.

  * **Sovereign Plan** (`Sovereign Plan`)

    * `id` (`string`, required): A UUID
    * `effectiveFrom` (`string`, required)
    * `edition` (`"sovereign"`, required)

  * **Provisioned Plan** (`Provisioned Plan`)

    * `id` (`string`, required): A UUID
    * `effectiveFrom` (`string`, required)
    * `edition` (`"provisioned"`, required)

* `downgradeBlockers` (`Community Downgrade Blockers | null`, optional): Missing ownership and excess resources above Community edition limits

  * `missingOwner` (`boolean`, optional): No active organization member holds the built-in Owner role
  * `workspaces` (`integer`, required): Number of workspaces above the Community limit (0 when within the limit of 1). Range: `>= 0, <= 9007199254740991`.
  * `deployments` (`integer`, required): Number of deployments above the Community limit (0 when within the limit of 1). Range: `>= 0, <= 9007199254740991`.
  * `ingestEndpoints` (`integer`, required): Number of ingest endpoints above the Community limit (0 when within the limit of 1). Range: `>= 0, <= 9007199254740991`.
  * `oversizedHostedDeployments` (`integer`, required): Number of Tenzir-hosted deployments larger than Community supports (or any hosted deployment when Community offers none). Range: `>= 0, <= 9007199254740991`.

* `billingMode` (`enum`, optional): How an organization settles Enterprise charges: self-serve card billing through Stripe, invoiced contract, or partner contract. Allowed values: `self_serve`, `invoiced`, `partner`.

* `paymentProvider` (`enum`, optional): Which payment backend this installation uses for self-serve billing. Allowed values: `stripe`, `fake`, `unavailable`.

* `stripeTestMode` (`boolean`, optional)

* `paymentMethod` (`Payment Method Summary`, optional): Cached summary of the organization’s Stripe customer default card

  * `brand` (`string | null`, required)
  * `last4` (`string | null`, required)
  * `expMonth` (`integer | null`, required) Range: `>= 1, <= 12`.
  * `expYear` (`integer | null`, required) Range: `>= 2000, <= 9007199254740991`.

* `subscriptionBilling` (`Subscription Billing State | null`, optional): Lifecycle, billing period, scheduled cancellation, and delinquency state of the organization’s Stripe Subscription

  * `status` (`enum`, required): Canonical status of the organization’s Enterprise Stripe Subscription. Allowed values: `active`, `past_due`, `unpaid`, `canceled`, `incomplete`, `incomplete_expired`, `trialing`, `paused`.
  * `currentPeriodStart` (`string | null`, required)
  * `currentPeriodEnd` (`string | null`, required)
  * `cancelAt` (`string | null`, required)
  * `invoiceFinalizationFailed` (`boolean`, required): Whether Stripe could not finalize the latest subscription invoice (for example due to an incomplete billing address for tax)

* `pendingUpgrade` (`boolean`, optional)

* `pendingPurchase` (`Pending Credit Purchase Summary | null`, optional): Non-secret summary of a pending prepaid credit purchase on the billing overview

  * `id` (`string`, required): Unique identifier of a prepaid credit purchase
  * `quantity` (`integer`, required) Range: `> 0, <= 9007199254740991`.
  * `quotedAmount` (`integer`, required): Quoted pre-tax amount in minor units. Range: `> 0, <= 9007199254740991`.
  * `currency` (`string`, required): An ISO 4217 code. A plan offers the currencies it has prices for, and nothing converts between them
  * `status` (`enum`, required): Lifecycle status of a prepaid credit purchase. Allowed values: `pending`, `paid`, `failed`, `expired`.
  * `createdAt` (`string`, required)

### `400`: CredentialConflict | Validation

Media type: `application/json`

Any of:

* **CredentialConflict** (`CredentialConflict`)

  * `_tag` (`"CredentialConflict"`, required)
  * `message` (`string`, required)

* **Validation** (`Validation`)

  * `_tag` (`"Validation"`, required)
  * `message` (`string`, required)

### `401`: Unauthenticated

Media type: `application/json`

* `_tag` (`"Unauthenticated"`, required)
* `message` (`string`, required)

### `403`: Unauthorized

Media type: `application/json`

* `_tag` (`"Unauthorized"`, required)
* `message` (`string`, required)

### `404`: NotFound

Media type: `application/json`

* `_tag` (`"NotFound"`, required)

### `500`: InternalServerError

Media type: `application/json`

* `_tag` (`"InternalServerError"`, required)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
