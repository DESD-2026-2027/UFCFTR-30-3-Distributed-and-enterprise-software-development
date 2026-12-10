# Business Rules — Use Case 2: Multi-Vendor Checkout and Payment

**Project:** DESD Group 41 — Bristol Regional Food Network  
**Owner:** Fares | **Jira:** KAN-19  
**Status:** Final  
**Functional scope:** Functionality 1 — Multi-Vendor Basket Inventory Validation & Order Segregation; Functionality 2 — Resilient Payment Processing, Marketplace Settlement & Vendor Notification.

## 1. Purpose and authoritative references

This document states the business rules that govern basket validation, the checkout-to-payment hand-off, simulated payment execution, producer-level commission allocations, exception handling, and the point at which orders become confirmed. The principal source is Nour's `docs/functional-scope-proposal.md`; the team's **strategic BPMN diagram** is used to trace the normal successful sequence. The Task 1/2 assessment brief requires traceability from strategic to operational BPMN and executable Camunda behaviour. The operational `payment-and-settlement.bpmn` is the **specific process reference** for Functionality 2, and `Basket-checkout-Final.bpmn` is the reference for Functionality 1. The rules below reflect Nour’s approved scope, and the traceability section shows where each rule appears in the BPMN and in the Python job workers (section 4.3).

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
| BR-10 | For a payment-service **timeout or HTTP 503**, apply a technical attempt counter and retry **up to three times after the original attempt** (so at most four gateway calls), with a **30-second timer between retries**. This technical outage path is distinct from a customer-decline attempt. | Finance Service / Payment Gateway; Functionality 2 |
| BR-11 | If all permitted outage retries fail, set the order to `PAYMENT_PENDING`; deduct no inventory and allow the customer to return to retry within **24 hours**. If unresolved after that window, mark it `CANCELLED`. | Finance Service / Order Service; Functionality 2 |
| BR-12 | Prevent duplicate checkout/payment execution: disable the confirm action after its first click, include a unique checkout/order reference with the payment request, and return the existing result on repeated submission of that reference instead of creating a second order or payment. | Marketplace / Payment Gateway; Functionality 2 |
| BR-13 | Only after payment success may the order become `CONFIRMED`, stock be deducted **atomically**, producer-specific orders be released, producer notifications be sent, and the customer receipt be generated. No stock deduction or producer notification occurs on decline, outage, or pending payment. The operational BPMN places a stock-deduction attempt immediately after payment approval and confirmation only after a successful deduction. | Inventory / Order Service; scope confirmation boundary |
| BR-14 | Calculate and record GBP values without floating-point rounding drift. Use integer pence or an equivalent exact decimal representation; consistently round allocations to penny precision. | Finance Service; scope risk mitigation |
| BR-15 | If stock deduction fails after payment approval, do not confirm the order: void the sandbox payment, tell the customer the item is unavailable, and send no producer notification. The void is a sandbox step only; no real refund is made. | Finance Service / Inventory; Functionality 2 |
| BR-16 | If the customer does not amend the cart, choose delivery or collection, or confirm the order within 15 minutes, notify the customer of the timeout and end the checkout without taking payment. | Marketplace / Customer; Functionality 1 |

### 2.1 Status transitions and outcome handling

| Trigger | Order status / action | Inventory | Producer notification |
|---|---|---|---|
| Basket incomplete, insufficient stock or unconfirmed review | Checkout remains unconfirmed; request customer correction | No permanent deduction | None |
| Sandbox payment approved | `CONFIRMED`; record order and allocation; release producer orders | Atomic deduction on confirmed success | Send once |
| Payment approved but stock deduction fails | Order not confirmed; payment voided; customer told the item is unavailable | None deducted | None |
| No customer response for 15 minutes during checkout | Customer notified of the timeout; checkout ends | None | None |
| Payment declined, attempts remain | Keep checkout unconfirmed; show payment retry form | No deduction | None |
| Third customer payment decline | `PAYMENT_FAILED`; retain basket, inform customer | No deduction | None |
| Payment-service timeout / 503 | Wait 30 seconds, retry within the technical retry limit; avoid assuming whether a timed-out charge succeeded | No deduction until success confirmed | None |
| All outage retries exhausted | `PAYMENT_PENDING` for up to 24 hours; allow customer to return | No deduction | None |
| Pending unresolved after 24 hours | `CANCELLED` | No deduction | None |
| Repeated submission with same reference | Return stored result without creating new payment or order | No second deduction | No duplicate notification |

**Decision:** The outage path allows three retries after the original gateway call, so at most four calls (the gateway checks `outageRetries <= 3` after each failure). The three *customer decline attempts* are total attempts (`attempts < 3`). Both counters start at 0 and are held as process variables.

## 3. Commission and producer allocations (illustrative example)

| Producer | Item subtotal | Delivery fee | Commission (5% items) | Amount recorded as owed |
|---|---:|---:|---:|---:|
| Producer A | £40.00 | £3.00 | £2.00 | £41.00 |
| Producer B | £20.00 | £2.00 | £1.00 | £21.00 |
| **Total** | **£60.00** | **£5.00** | **£3.00** | **£62.00** |

Customer pays **£65.00** in the simulated checkout. Marketplace commission totals **£3.00** and producer amounts owed total **£62.00**. These are internal settlement records, **not vendor bank transfers**. In the process, amounts are held as whole pence (£40.00 is 4000).

## 4. Traceability to `payment-and-settlement.bpmn` (Functionality 2)

The operational BPMN is the process reference. Its collaboration has **Payment**, **Payment Service (gateway)**, **Customer**, **Producers**, and a distinct **Settlement** process. The final model uses sub-processes (Out of Stock, Confirm Order, Customer retrys, Payment Failed, Hold Payment Pending) with explicit gateway conditions. The scenarios in 4.2 were run in Camunda Operate.

| Business rule | BPMN activity / event / decision | Observation |
|---|---|---|
| BR-06, BR-07 | `Calculate subtotal` (`Calc`); settlement task `Calculate commission and producer dues` (`Task_Calculate_Settlement`) | Commission/producer dues are calculated in the distinct Settlement process. The 5% formula (rounded half up, whole pence) and the delivery-fee exclusion are in the script task's expression. |
| BR-08 | `Send payment request to gateway` (`Send`); Payment Service participant; `Payment result` (`GwRes`) | Approved, Declined and Unavailable branches are explicitly labelled. |
| BR-09 | `Increase attempts` (`IncAtt`), `Attempts left?` (`GwAtt`), `Inform Customer to Retry`, `New Payment info received`, `PAYMENT FAILED, Keeps basket` | The decline branch explicitly separates customer retry from final payment failure; the numerical three-attempt rule comes from Nour’s scope (gateway conditions `attempts < 3` / `attempts >= 3`, tested in Operate). |
| BR-10 | `Increase outage retries` (`IncOut`), `Retries left?` (`GwRetries`), `Wait 30 seconds` (`Wait`) | The timer event explicitly has `PT30S`. The retry gateway checks `outageRetries <= 3`, so three retries follow the original call. |
| BR-11 | `set Payment Pending`, event-based gateway, `Customer retries within 24 hours` (`MsgRetry`), `24-hour hold expires` (`Hold`), `Set Canceled` | The timeout is explicitly `PT24H`; pending retries loop back to the gateway request. The `Hold Payment Pending` sub-process has a 24-hour timer that ends in a `TIMED_OUT` error; a boundary event on the sub-process catches it and leads to `Set Canceled`. |
| BR-12 | `Check order reference` (`Check`), `Already processed?` (`GwDup`), `Return previous result` (`RetPrev`) | Duplicate detection is explicitly modelled. The UI confirm-button lock comes from scope, not this diagram. |
| BR-13 | Approved -> `Deduct stock` (`Deduct`) -> `Stock reduced?` -> `Mark order CONFIRMED` -> `Send receipt to Customer` | Success only confirms after the stock check. The `Out of Stock` sub-process runs `Void Payment` and informs the customer (BR-15); voiding is a sandbox step only. |
| BR-07, BR-13 | `Settlement requested` -> `Calculate commission and producer dues` -> `Notify producers` -> `Settlement Confirmed` | A separate settlement process models internal allocation and notification; the scope **excludes real bank payouts**. The settlement request follows the confirmed-order end event. |
| BR-01 to BR-05 | Interface from previously validated checkout | These Functionality 1 rules come from Nour's scope and are modelled in `Basket-checkout-Final.bpmn`. |

### 4.1 Model-to-policy distinctions

- **Three customer attempts:** The decline branch has a counter and limit check; maintain the scope's maximum of three total customer attempts. Do not confuse this with the outage retry counter.
- **Outage retries:** Three retries follow the original gateway call, with a 30-second timer before each retry (see the decision in 2.1).
- **Pending state:** After technical retries are exhausted, payment becomes pending and either a retry request arrives or the 24-hour timer expires. No stock is deducted on that route.
- **Stock failure after payment:** The BPMN includes `Void Payment`. The agreed scope excludes real post-payment refunds, so the void is a sandbox step only (rule BR-15).
- **Settlement timing:** The operational BPMN launches a separate settlement path after order confirmation and receipt. Internal producer dues must reflect 5% of item subtotals, plus 100% of each producer's delivery fee. Producer bank transfers are excluded.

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

**Tested in Camunda Operate:** happy path, declined then approved, three declines (`PAYMENT_FAILED`), gateway unavailable twice then approved, out of stock (payment voided), duplicate order reference, a customer returning within the 24 hours, and the 24-hour hold ending in `CANCELLED` (run with a short timer, then set back to 24 hours).

### 4.3 Service tasks and Python job workers

Each service task in the Functionality 2 model is run by a Python job worker. The rules live in `logic.py`, and `worker.py` maps job types to functions, so rules are not repeated between tasks.

| Rule | Job type | Function in `logic.py` |
|---|---|---|
| BR-12 | `check-order-reference`, `return-previous-result` | `check_order_reference`, `return_previous_result` |
| BR-08, BR-09, BR-10, BR-14 | `send-payment-request` | `send_payment_request` (sandbox result; declines an amount that is not a positive whole number of pence) |
| BR-13 | `deduct-stock` | `deduct_stock` (all-or-nothing, per producer) |
| BR-15 | `void-payment` | `void_payment` |
| BR-09, BR-11, BR-13 | `mark-order-confirmed`, `set-payment-failed`, `set-payment-pending`, `set-canceled` | `set_order_status` |
| BR-13 | `issue-receipt` | `build_receipt` |
| BR-02, BR-09, BR-15 | `inform-item-unavailable`, `inform-customer-retry`, `inform-payment-failed` | `build_customer_message` |
| BR-13 | `notify-producers` | `notify_producers` |

## 5. Scope exclusions

Not included: real-money transactions, actual producer bank payouts, real courier dispatch/tracking, refunds and cancellations after successful payment, account registration, promotions and producer product management.

Stock is deducted only after payment approval (BR-13). No soft inventory reservation is held while a customer checks out or while an order is `PAYMENT_PENDING`.

## 6. Acceptance checks

- Basket with products from N different producers produces N correctly segregated producer sub-orders and one overall customer checkout.
- Missing stock blocks payment and exposes an amendment path; producer-specific fulfilment choices are shown correctly.
- Every producer gets 5% commission on items only; delivery fees are excluded and retained for that producer; GBP totals reconcile exactly.
- Payment success yields exactly one confirmation, one atomic stock deduction and the correct producer notifications.
- Three consecutive customer declines yield `PAYMENT_FAILED` with the basket retained.
- Timeout/503 enters the 30-second technical retry route, then `PAYMENT_PENDING` and 24-hour cancellation path when exhausted; no stock is deducted while pending.
- Repeated confirm clicks or repeated payment requests bearing the same checkout reference never generate duplicate charges, orders, stock deductions or notifications.
- The Camunda demonstration shows both happy paths and the exception paths listed in 4.2.

## 7. Sources

1. Nour, `docs/functional-scope-proposal.md` — sections 2–8 (primary agreed functional scope).
2. Sadik, `payment-and-settlement.bpmn` — Functionality 2 operational BPMN; used for the concrete activity and error-path mapping. The strategic diagram is contextual only.
3. `UFCFTR-30-3 -First Sit - Task 1 2.pdf` — assessment brief, Task 1 operational BPMN and Camunda requirements.
4. Fares, previous `docs/business-rules.md` — used as baseline, but revised to match Nour's approved scope.
5. Sadik and Nour, Python job workers (`logic.py`, `worker.py`) and Operate test runs.
6. Nour, `Basket-checkout-Final.bpmn` — Functionality 1 operational BPMN, used for BR-16.
