# Sprint 3 business-rule verification — Fares

**Project:** Group 41 | **Review state:** Historical local evidence and source audit; latest team implementation not independently verified.

> **Review update (10 December 2026):** The team-supplied final `business-rules.md` supersedes the earlier proposed rules. This audit records the previous local JavaScript/BPMN snapshot and its captured results, not verification of the team's latest Python workers or revised subprocesses. The local `worker.js` modification in commit `b086955` is being withdrawn from PR #26 at the team's request; the settlement figures below describe the earlier modified local run only. The new BR-16 (15-minute checkout timeout) and the team's Python-worker/exception-test claims require verification against the current shared implementation and evidence. The team document's 5% item-only commission and three technical retries after the initial call are consistent with the earlier policy.

## Basis

- `Basket-checkout-Final (1).bpmn`, `workers.js` and the checkout forms.
- `BPMN/Operational BPMN/functionality-2-payment-and-settlement/bpmn/payment-and-settlement.bpmn`, `c8-worker/worker.js`, `c8-worker/start.js`.
- Local `Full_Test_Results.json` from the uploaded DESD_Project.zip (before checkout confirmation), and supplied Tasklist/Operate screenshots. The happy settlement is from the local two-line change in PR #26; not a new run.
- Earlier Sprint 3 proposed rules (now superseded by the team-supplied final `docs/business-rules.md`).

## Rule-by-rule assessment

| Rule | Source implementation | Observation | Result |
|---|---|---|---|
| BR-01 | F1 `Submit basket for checkout` / `Activity_1po4dxd` | Two producers in review screen; authenticated customer identity is not enforced by this workflow. | Partial |
| BR-02 | F1 `Activity_0ltbqzc`, `Gateway_0jnzon5`, `Activity_0hsk9tx`; worker `market-checkstock` | Checks requested vs supplied/catalog availability. Unknown stock falls back to requested quantity; no durable inventory check or new shortage test captured. | Partial |
| BR-03 | F1 `Gateway_0sca150`, `Activity_0wdccu0` / fulfilment-choice.form | Both delivery choices submitted; collection and single-option defaults not verified. | Partial |
| BR-04 | F1 `Activity_02otoo8` multi-instance, `market-createproducerorder` | Farm A £43 and Bakery B £22 review totals; one order per producer shown. General uniqueness with malformed options not proven. | Pass (sample) |
| BR-05 | F1 `Activity_08g6kv2` → `Event_1teav3h` → `Activity_04qtz5g` | Task completion notification observed. Saved JSON predates confirmation; payment receipt for same checkout reference still unverified. | Partial |
| BR-06 | F2 `Task_Calculate_Settlement` (FEEL 0.05, round half up) | Happy allocations: 200p and 100p commission. Delivery excluded. Another recovered settlement has null allocations. | Pass (happy only) |
| BR-07 | F2 `Calc`, `Task_Calculate_Settlement`, `request-settlement` | Happy total 6500p; payouts 4100p and 2100p. No actual bank payout. Recovered allocation null in saved evidence. | Pass (happy only) |
| BR-08 | F2 `Send`, `send-payment-request` | Scenario-based simulated gateway (no actual card charge). External sandbox API not implemented. | Simulation only |
| BR-09 | F2 `IncAtt`, `GwAtt` (`attempts < 3`), `CRetry`, `SetFailed` | Declined and declined-then-ok both at 1 decline, waiting for input in export. Third decline and final retry result not captured. | Partial |
| BR-10 | F2 `IncOut`, `GwRetries` (`outageRetries <= 3`), `Wait` (`PT30S`) | Persistent outage counter 4; recovery scenario approved with counter 2. Rule aligns with executable condition. | Pass (counter) |
| BR-11 | F2 `Activity_0ilcv6z`, `GwEvt`, `MsgRetry`, `Hold` (`PT24H`), `Activity_1pqw9il` | Persistent outage active at counter 4; no explicit pending state from worker; no 24-hour expiry test. Pending retry deadline and reconciliation not guaranteed. | Partial |
| BR-12 | F1 `market-paymentrequested` messageId; F2 `Check`, `GwDup`, `RetPrev` | Duplicate scenario sets alreadyProcessed=true; return-previous-result no-op. Persistent reference store, UI double-click prevention and durable idempotency unverified. | Partial |
| BR-13 | F2 `Deduct`, `Gateway_0ikljwa`, `Confirm`, `Receipt`, `Notify` | Happy approved and stockOk=true with settlement completed. Stock deduction, marking confirmed, notification workers are simulations/placeholders; no real atomic write. | Partial |
| BR-14 | F1 `normalizePence`, F2 `Calc`, `Task_Calculate_Settlement` | 6500p = 6000p + 500p; 6500p = 300p + 6200p. Only supplied fixture tested; F1 uses integer-pence convention. | Pass (sample) |
| BR-15 | F2 `Gateway_0ikljwa` → `Activity_0ech7b5` → `Activity_1qkq8i4` → `Event_0dvsxnp` | Out-of-stock run approved, stockOk=false, payment workflow completed and no matching Settlement record in export. void-payment returns {}; reversal and failure outcome unverified. | Partial |
| BR-16 (new) | Team final business rules, Functionality 1 checkout user-task timeouts | The team specifies a 15-minute timeout for amendment, fulfilment choice and order confirmation. The earlier local export does not establish these timeout paths. | Not independently verified |

## Retry decision and boundary cases

`outageRetries` is the count of unavailable responses. The first call is not a retry.

| Call | Counter after UNAVAILABLE | Next action |
|---|---:|---|
| Initial | 1 | Wait 30 s; retry 1 |
| Retry 1 | 2 | Wait 30 s; retry 2 |
| Retry 2 | 3 | Wait 30 s; retry 3 |
| Retry 3 | 4 | Enter pending path; no further automatic retry in this episode |

On approval the unavailable counter is not incremented; customer declines are counted separately. A subsequent customer return must reconcile the earlier request and respect the hold deadline; current BPMN loops back without an explicit new retry-episode reset or absolute-deadline guard. This is an open issue for the F2 owner.

## Actual captured payment results

| Order | Scenario | Process | State | Payment | Declines | Outages | Stock | Duplicate | Allocations |
|---|---|---|---|---|---:|---:|---|---|---|
| ORD-1796849123394 | declined | customer-payment | ACTIVE | — | — | — | — | — | — |
| ORD-1796849123394 | declined | payment-and-settlement | ACTIVE | DECLINED | 1 | 0 | — | False | — |
| ORD-1796850414733 | happy | customer-payment | COMPLETED | — | — | — | — | — | — |
| ORD-1796850414733 | happy | payment-and-settlement | COMPLETED | APPROVED | 0 | 0 | True | False | — |
| ORD-1796850414733 | — | Settlement | COMPLETED | — | — | — | — | — | farm-a: 200p commission, 4100p due; bakery-b: 100p commission, 2100p due |
| ORD-1796850421451 | declined-then-ok | customer-payment | ACTIVE | — | — | — | — | — | — |
| ORD-1796850421451 | declined-then-ok | payment-and-settlement | ACTIVE | DECLINED | 1 | 0 | — | False | — |
| ORD-1796850427612 | unavailable | customer-payment | ACTIVE | — | — | — | — | — | — |
| ORD-1796850427612 | unavailable | payment-and-settlement | ACTIVE | UNAVAILABLE | 0 | 4 | — | False | — |
| ORD-1796850431423 | unavailable-twice | customer-payment | COMPLETED | — | — | — | — | — | — |
| ORD-1796850431423 | unavailable-twice | payment-and-settlement | COMPLETED | APPROVED | 0 | 2 | True | False | — |
| ORD-1796850431423 | — | Settlement | COMPLETED | — | — | — | — | — | null |
| ORD-1796850435809 | outofstock | customer-payment | COMPLETED | — | — | — | — | — | — |
| ORD-1796850435809 | outofstock | payment-and-settlement | COMPLETED | APPROVED | 0 | 0 | False | False | — |
| ORD-1796850441108 | duplicate | customer-payment | ACTIVE | — | — | — | — | — | — |
| ORD-1796850441108 | duplicate | payment-and-settlement | COMPLETED | — | — | — | — | True | — |
| CHECKOUT-1796851037144 | — | Process_078f3ih | ACTIVE | — | — | — | — | — | — |
| CHECKOUT-1796851037144 | — | Process_0e7opzs | ACTIVE | — | — | — | — | — | — |

## Handoff contract and outstanding tests

F1 `Activity_04qtz5g` maps `producerOrders` to F2 `producers` (producerId, itemSubtotal, deliveryFee) and publishes `payment-requested`. F2 `Calc` consumes the producer amounts and its settlement worker forwards them after the local PR #26 change. F2 `customer-payment` has a separate customer start and message relay; the saved checkout export does not show a matching F2 payment instance. The F1 review form submission is evidence of checkout, not proof of a completed F1→F2 handoff.

Before declaring full compliance, check: (1) same checkout orderRef appears in F2 and Settlement after confirmation; (2) final declined and retry outcomes; (3) permanent outage pending/cancelled states and customer notices; (4) out-of-stock void status and no settlement; (5) recovered-order allocations (null in supplied export); (6) persistent duplicate protection; (7) live stock and authentication. Notify Sadik and Nour of implementation gaps instead of marking their tasks complete.

**Summary:** Rules documented and checked against both workflows; gaps explicitly retained. This is not a claim that the whole product passes. AI assistance was used to draft the rule audit; Fares must review the source and decisions.
