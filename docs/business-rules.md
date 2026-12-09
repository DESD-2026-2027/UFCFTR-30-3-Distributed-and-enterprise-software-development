# Business Rules — Use Case 2: Multi-Vendor Checkout and Payment

**Project:** DESD Group 41 — Bristol Regional Food Network  
**Owner:** Fares | **Jira:** Sprint 3 payment and settlement task (link actual issue once created); earlier KAN-19/KAN-27  
**Sprint:** 3 | **Status:** Proposed business-rule revision and verification against both operational BPMN models; peer review pending  
**Functional scope:** Functionality 1 — Multi-Vendor Basket Inventory Validation & Order Segregation; Functionality 2 — Resilient Payment Processing, Marketplace Settlement & Vendor Notification.

## 1. Purpose and authoritative references

This document states the business rules that govern basket validation, the checkout-to-payment hand-off, simulated payment execution, producer-level commission allocations, exception handling, and the point at which orders become confirmed. The principal source is Nour's `docs/functional-scope-proposal.md`; the team's supplied **strategic BPMN diagram** is used to trace the normal successful sequence. The Task 1/2 assessment brief requires traceability from strategic to operational BPMN and executable Camunda behaviour. The supplied operational `payment-and-settlement.bpmn` is now the **specific process reference** for Functionality 2. The rules below reflect Nour’s approved scope, while the traceability section distinguishes what is actually drawn in the BPMN from what remains an implementation or policy decision.

## 2. Business rules

| ID | Business rule | Owner / trace |
|---|---|---|
| BR-01 | A signed-in customer can submit one basket containing items from multiple producers for a single checkout. | Customer / Marketplace; Functionality 1 |
| BR-02 | Before payment, verify each basket item's available stock against its producer's current inventory. If any item is insufficient, inform the customer and allow basket amendment; do not proceed to payment with invalid quantities. | Inventory / Marketplace; Functionality 1 |
| BR-03 | Read each producer's supported fulfilment options (delivery, collection or both); where both are available, ask the customer to choose. Show the correct option for each producer's items. | Marketplace / Customer; Functionality 1 |
| BR-04 | Segregate the single customer basket into exactly one producer-specific sub-order per producer represented in it, containing only that producer's items. | Order Service; Functionality 1 |
| BR-05 | Present the combined order for customer review and confirmation before sending payment to the sandbox gateway. | Customer / Marketplace; scope confirmation boundary |
| BR-06 | Compute marketplace commission **separately for each producer sub-order** at **5% of that producer's item subtotal**. Do not charge commission on delivery fees. Delivery fees are allocated fully to the relevant producer. | Finance Service; Functionality 2 |
| BR-07 | The customer payment amount is the sum of item subtotals and delivery fees across the basket. Record each producer's amount owed as item subtotal minus marketplace commission plus that producer's delivery fee; no bank payout is executed. | Finance Service; Functionality 2 |
| BR-08 | Use an external simulated/sandbox Payment Service for checkout; do not process genuine cards, real payments or bank settlements. | Payment Gateway; scope constraints |
| BR-09 | On a payment **decline**, offer the customer another payment attempt, up to **three total customer attempts**. After the third decline, mark the order `PAYMENT_FAILED`, inform the customer and retain the basket. | Finance Service / Customer; Functionality 2 |
| BR-10 | For a payment-service **timeout or HTTP 503**, allow **one initial gateway call plus at most three technical retries** (four calls in one outage episode), using a **30-second timer between retries**. Increment `outageRetries` after each unavailable response, not after a customer decline. A fourth unavailable response enters the pending path. This technical outage path is distinct from a customer-decline attempt. | Finance Service / Payment Gateway; Functionality 2 |
| BR-11 | If all permitted outage retries fail, set the order to `PAYMENT_PENDING`; deduct no inventory and allow the customer to return to retry within **24 hours**. If unresolved after that window, mark it `CANCELLED`. A customer-initiated return uses the same order reference and must reconcile any indeterminate earlier gateway response before a new call; the pending deadline must not be extended indefinitely. The saved implementation does not yet establish those guarantees. | Finance Service / Order Service; Functionality 2 |
| BR-12 | Prevent duplicate checkout/payment execution: disable the confirm action after its first click, include a unique checkout/order reference with the payment request, and return the existing result on repeated submission of that reference instead of creating a second order or payment. | Marketplace / Payment Gateway; Functionality 2 |
| BR-13 | After payment approval, attempt atomic stock deduction. Only if that succeeds may the order become `CONFIRMED`, producer-specific orders be released, producer notifications be sent, and the customer receipt be generated. No stock deduction or producer notification occurs on decline, outage, or pending payment. The operational BPMN places a stock-deduction attempt immediately after payment approval and confirmation only after a successful deduction. | Inventory / Order Service; scope confirmation boundary |
| BR-14 | Calculate and record GBP values without floating-point rounding drift. Use integer pence or an equivalent exact decimal representation; consistently round allocations to penny precision. | Finance Service; scope risk mitigation |
| BR-15 | If the sandbox gateway approves a payment but stock deduction fails, void the simulated payment before order confirmation, inform the customer of unavailable stock, and return to checkout. Do not issue a receipt, confirm the order or request producer settlement. If voiding fails or its outcome is uncertain, retain an unconfirmed exception for reconciliation; do not silently claim a reversal. This compensation is not a post-confirmation refund or a real financial transaction. | Payment / Inventory / Marketplace; Functionality 2 |

### 2.1 Status transitions and outcome handling

| Trigger | Order status / action | Inventory | Producer notification |
|---|---|---|---|
| Basket incomplete, insufficient stock or unconfirmed review | Checkout remains unconfirmed; request customer correction | No permanent deduction | None |
| Sandbox payment approved and stock deduction successful | `CONFIRMED`; record order and allocation; release producer orders | Atomic deduction | Send once |
| Sandbox approval but stock deduction fails | Void simulated payment; notify customer; remain unconfirmed; return to checkout | No successful deduction; reconcile any partial change | None |
| Payment declined, attempts remain | Keep checkout unconfirmed; show payment retry form | No deduction | None |
| Third customer payment decline | `PAYMENT_FAILED`; retain basket, inform customer | No deduction | None |
| Payment-service timeout / 503 | Wait 30 seconds, retry within the technical retry limit; avoid assuming whether a timed-out charge succeeded | No deduction until success confirmed | None |
| All outage retries exhausted | `PAYMENT_PENDING` for up to 24 hours; allow customer to return | No deduction | None |
| Pending unresolved after 24 hours | `CANCELLED` | No deduction | None |
| Repeated submission with same reference | Return stored result without creating new payment or order | No second deduction | No duplicate notification |

**Sprint 3 retry decision (proposed for team approval):** three outage retries exclude the first call. `Init` sets the counter to zero; `IncOut` increments on each unavailable response; `GwRetries` loops while `outageRetries <= 3`. Failures 1, 2 and 3 lead to `PT30S` waits, and failure 4 enters pending. This is separate from three total customer-decline attempts.

## 3. Commission and producer allocations (illustrative example)

| Producer | Item subtotal | Delivery fee | Commission (5% items) | Amount recorded as owed |
|---|---:|---:|---:|---:|
| Producer A | £40.00 | £3.00 | £2.00 | £41.00 |
| Producer B | £20.00 | £2.00 | £1.00 | £21.00 |
| **Total** | **£60.00** | **£5.00** | **£3.00** | **£62.00** |

Customer pays **£65.00** in the simulated checkout. Marketplace commission totals **£3.00** and producer amounts owed total **£62.00**. These are internal settlement records, **not vendor bank transfers**.

## 4. Traceability to `payment-and-settlement.bpmn` (Functionality 2)

The **uploaded operational BPMN** is the process reference for this revision. Its collaboration has **Payment**, **Payment Service (gateway)**, **Customer**, **Producers**, and a distinct **Settlement** process. The source is a BPMN design; the presence of elements does not itself establish a successful Camunda deployment or passing execution tests.

| Business rule | BPMN activity / event / decision | Observation |
|---|---|---|
| BR-06, BR-07 | `Calculate subtotal` (`Calc`); settlement task `Calculate commission and producer dues` (`Task_Calculate_Settlement`) | Commission/producer dues are calculated in the distinct Settlement process; exact 5% formula and delivery exclusion are specified by Nour’s scope, **not encoded in visible task names**. |
| BR-08 | `Send payment request to gateway` (`Send`); Payment Service participant; `Payment result` (`GwRes`) | Approved, Declined and Unavailable branches are explicitly labelled. |
| BR-09 | `Increase attempts` (`IncAtt`), `Attempts left?` (`GwAtt`), `Inform Customer to Retry`, `New Payment info received`, `PAYMENT FAILED, Keeps basket` | The decline branch increments `attempts` and loops if `attempts < 3`; a first decline with counter 1 and a retry form were observed. The saved Sprint 3 export does not establish the third-decline outcome. |
| BR-10 | `Increase outage retries` (`IncOut`), `Retries left?` (`GwRetries`), `Wait 30 seconds` (`Wait`) | The timer is `PT30S`; condition `outageRetries <= 3` gives three retries after the initial failure. Runtime evidence records approval after two failures and a persistent outage with counter 4. |
| BR-11 | `set Payment Pending`, event-based gateway, `Customer retries within 24 hours` (`MsgRetry`), `24-hour hold expires` (`Hold`), `Set Canceled` | The timeout is `PT24H`; pending retries loop back to the gateway request. The pending and cancellation workers are placeholders; the full 24-hour expiry and reconciliation have not been demonstrated in the supplied run. |
| BR-12 | `Check order reference` (`Check`), `Already processed?` (`GwDup`), `Return previous result` (`RetPrev`) | Duplicate detection is explicitly modelled. The UI confirm-button lock comes from scope, not this diagram. |
| BR-13 | Approved -> `Deduct stock` (`Deduct`) -> `Stock reduced?` -> `Mark order CONFIRMED` -> `Send receipt to Customer` | Success only confirms after the stock check. The `stockOk = false` branch goes to `Void Payment` and customer notification. BR-15 specifies compensation; the current `void-payment` worker returns an empty object, so no actual simulated reversal state has been verified. |
| BR-07, BR-13 | `Settlement requested` -> `Calculate commission and producer dues` -> `Notify producers` -> `Settlement Confirmed` | A separate settlement process models internal allocation and notification; the scope **excludes real bank payouts**. The settlement request follows the confirmed-order end event. |
| BR-01 to BR-05 | Functionality 1: `Activity_1po4dxd`, `Activity_0ltbqzc`, `Gateway_0jnzon5`, `Activity_0wdccu0`, `Activity_02otoo8`, `Activity_08g6kv2`, `Activity_04qtz5g` | Checkout is implemented using BPMN, forms and JavaScript workers; the review screen shows £43 and £22. Sign-in, shortage, timeout and complete cross-functionality execution are not all verified. See `business-rules-validation-sprint3.md`. |
| BR-15 | `Deduct` → `Gateway_0ikljwa` (`stockOk = false`) → `Activity_0ech7b5` → `Activity_1qkq8i4` → `Event_0dvsxnp` | Void and notification route modelled; out-of-stock run had approval then `stockOk=false` with no settlement in export. Explicit void outcome remains unimplemented. |

### 4.1 Model-to-policy distinctions

- **Three customer attempts:** The decline branch has a counter and limit check; maintain the scope's maximum of three total customer attempts. Do not confuse this with the outage retry counter.
- **Outage retries:** There is an explicit 30-second timer and retry check. Three retries exclude the initial call, as in the existing gateway condition; team review of this documented policy remains pending.
- **Pending state:** After technical retries are exhausted, payment becomes pending and either a retry request arrives or the 24-hour timer expires. No stock is deducted on that route.
- **Stock failure after payment:** The BPMN includes `Void Payment`. This is **not evidence that live refunds are implemented**. The agreed scope excludes post-payment refunds. BR-15 proposes sandbox voiding before confirmation as compensation, separate from excluded post-confirmation refunds. The worker must expose the outcome and handle uncertain or failed voids; team approval remains pending.
- **Settlement timing:** The operational BPMN launches a separate settlement path after order confirmation and receipt. Internal producer dues must reflect 5% of item subtotals, plus 100% of each producer's delivery fee. Producer bank transfers are excluded.
- **Technical completeness:** A BPMN label does not demonstrate that gateway conditions, scripts, connector jobs, message correlations, timers and error handlers run in Camunda. These should be tested independently.

### 4.2 Path-level acceptance scenarios

| Test case | Expected behaviour | Diagram basis |
|---|---|---|
| New unique order reference | Calculate subtotal, send sandbox payment request | `Check` -> `GwDup` -> `Calc` -> `Send` |
| Duplicate order reference | Return prior result; no additional charge | `GwDup` -> `RetPrev` -> `EndDup` |
| Approved and stock successfully deducted | Confirm once, send receipt, start settlement and producer notification | `GwRes` -> `Deduct` -> `Confirm` -> `Receipt` -> Settlement |
| Approved but stock deduction fails | Follow failure/void branch, notify customer; do not mark order confirmed | Stock gateway -> `Void Payment` -> item unavailable |
| Declined, attempts remain | Prompt customer to re-enter payment details | `IncAtt` -> `GwAtt` -> `Inform Customer to Retry` |
| Third decline | Mark `PAYMENT_FAILED`, keep basket, inform customer | `GwAtt` -> `SetFailed` -> customer notice |
| Gateway unavailable with technical retries remaining | Wait 30 seconds and resubmit using same order reference | `IncOut` -> `GwRetries` -> `Wait` -> `Send` |
| Gateway unavailable after limit | Mark `PAYMENT_PENDING`; await retry or 24-hour expiry | `GwRetries` -> `set Payment Pending` -> event-based gateway |
| Pending expiry | Mark order cancelled | `Hold` -> `Set Canceled` -> `EndCancel` |
| Pending customer retry before expiry | Re-enter payment request flow without duplicate processing | `MsgRetry` -> `Send` |

## 5. Scope exclusions and unresolved decisions

Not included: real-money transactions, actual producer bank payouts, real courier dispatch/tracking, refunds and cancellations after successful payment, account registration, promotions and producer product management.

**Team review required:**

1. Review the proposed three-retry policy (initial call excluded) and implement reconciliation and durable idempotency for an indeterminate timed-out payment.
2. Nour's scope identifies a **10-minute soft inventory reservation** as a *proposed risk mitigation*, not an approved business rule; decide whether and how it coexists with the 24-hour pending state.
3. Review BR-15 with the team; make the simulated void outcome explicit and define a reconciliation path if voiding fails.
4. Re-export the completed checkout and retry scenarios, verify the 24-hour cancellation path, check the recovered-order settlement allocations, and validate cross-functionality correlation.
5. Link the actual Sprint 3 Jira task and PR #26; no new issue ID or peer approval is assumed.

## 6. Acceptance checks

- Basket with products from N different producers produces N correctly segregated producer sub-orders and one overall customer checkout.
- Missing stock blocks payment and exposes an amendment path; producer-specific fulfilment choices are shown correctly.
- The marketplace receives 5% commission on each producer’s items only; delivery fees are excluded and retained for that producer; GBP totals reconcile exactly.
- Payment success yields exactly one confirmation, one atomic stock deduction and the correct producer notifications.
- Three consecutive customer declines yield `PAYMENT_FAILED` with the basket retained.
- Timeout/503 permits one initial call and three technical retries separated by 30 seconds; after the fourth unavailable response enter `PAYMENT_PENDING` and the 24-hour cancellation path; no stock is deducted while pending.
- Approval followed by failed stock deduction must follow BR-15: simulated void, customer notice, no confirmation or settlement; an uncertain void must be reconciled.
- Repeated confirm clicks or repeated payment requests bearing the same checkout reference never generate duplicate charges, orders, stock deductions or notifications.
- Camunda demonstration must eventually show both happy paths and applicable exception paths; this document alone does not establish implementation.

## 7. Sources and review state

1. Nour, `docs/functional-scope-proposal.md` — sections 2–8 (primary agreed functional scope; retrieved from the supplied GitHub repository ZIP).
2. Sadik / team, uploaded `payment-and-settlement.bpmn` — Functionality 2 operational BPMN; used for the concrete activity and error-path mapping. The strategic diagram is contextual only.
3. `UFCFTR-30-3 -First Sit - Task 1 2.pdf` — assessment brief, Task 1 operational BPMN and Camunda requirements and Sprint 2 criteria.
4. Fares, previous `docs/business-rules.md` — used as baseline, but revised to match Nour's approved scope.

**Sprint 3 review status:** Business rules updated for BR-10 and BR-15; both operational BPMN models and the two worker implementations checked. The captured local tests establish selected simulated outcomes only. See `business-rules-validation-sprint3.md` and `istar/model-alignment-sprint3.md` for the audit and proposed simplified models. Existing team models and source code are preserved except for the separate settlement change already in PR #26. AI-assisted documentation/model editing; Fares should review, understand and confirm the decisions with the team before claiming completion.
