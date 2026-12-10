# Sprint 3 i* model alignment — Marketplace and Payment Service

> **Review update (10 December 2026):** Both the SD and corrected SR were imported and exported in piStar. Rayyan’s review of the shared i* models has not yet been confirmed. This mapping was prepared against the earlier operational BPMN snapshot; check it against the team’s latest subprocesses and BR-16 (15-minute checkout timeout) before merge. The new timeout rule is not independently traced to an element in these models. The team-supplied final `business-rules.md` takes precedence.

## Model changes

The supplied `SR-model-usecase2.txt` is a piStar 2.1.0 / iStar 2.0 JSON export. It contains 4 actors, 59 internal intentional elements and 20 dependencies. The Payment Service is a collapsed black box with no internal nodes. No separate editable SD export was supplied; the simplified SD is therefore derived from the 20 explicit dependency records in the SR, rather than claimed as an edit of a missing SD source. The original SR file remains unchanged.

- `SD-model-sprint3-fares.txt`: 4 actors, no internal nodes, 20 original dependencies redirected to actors. D7 is mentioned in the source description but not present as a dependency record and is not invented. D8, D18 and D19 remain as wider-scope dependencies.
- `SR-model-sprint3-fares.txt`: Marketplace reduced from 30 to 20 intentional elements by grouping detailed steps, preserving the cross-actor dependencies and relevant quality goals. Payment Service gets three core elements (payment result, order-referenced request, service availability) because the supplied model had none. Customer and Producer internals remain unchanged for Rayyan to review separately.
- The proposed models use the same export structure and dependency-link convention as the original. JSON, IDs, and link endpoints have been checked programmatically. The SD was imported and exported in piStar. The first SR import reported three invalid refinements of the D9 depender element. D9 now uses the Marketplace actor as its source, preserving the dependency on customer order placement and all three internal checkout refinements. Static endpoint and depender/refinement/contribution checks pass; the corrected SR was subsequently imported and exported in piStar. Peer review with Rayyan and alignment to the latest team BPMN remain pending.

## Marketplace / Payment Service mapping

| i* element (SR) | Operational BPMN reference | Business rules |
|---|---|---|
| Offer one checkout / Run and review multi-vendor checkout (`m_g8`, `m_run`) | F1 `Activity_1po4dxd`, `Activity_08g6kv2` | BR-01, BR-05 |
| Validate stock / request amendment (`m_stock`) | F1 `Activity_0ltbqzc`, `Gateway_0jnzon5`, `Activity_0hsk9tx` | BR-02 |
| Determine fulfilment choices (`m_fopt`) | F1 `Gateway_0sca150`, `Activity_0wdccu0` | BR-03 |
| Split order by producer (`m_splitT`) | F1 `Activity_02otoo8` | BR-04 |
| Check order reference (`m_ref`) | F1 `Activity_04qtz5g`; F2 `Check`, `GwDup`, `RetPrev` | BR-12 |
| Process sandbox payment / Send payment request / Act on payment result (`m_take`, `m_send`, `m_result`) | F1 `Activity_04qtz5g`; F2 `Start`, `Send`, `GwRes` | BR-08 |
| Handle decline, outage and pending (`m_outage`) | F2 `IncAtt`, `GwAtt`, `CRetry`, `IncOut`, `GwRetries`, `Wait`, `Hold` | BR-09–11 |
| Deduct stock or void payment (`m_deduct`) | F2 `Deduct`, `Gateway_0ikljwa`, `Activity_0ech7b5`, `Activity_1qkq8i4` | BR-13, BR-15 |
| Order confirmed / Mark order confirmed and send receipt (`m_conf`, `m_mark`) | F2 `Confirm`, `Receipt` | BR-13 |
| Calculate and record producer settlement (`m_calc`) | F2 `Calc`, `Task_Calculate_Settlement`, `request-settlement` | BR-06, BR-07, BR-14 |
| Notify producers (`m_notify`) | F2 `Notify` | BR-13 |
| Payment result / Process order-referenced request / Payment service available (`ps_auth`, `ps_req`, `ps_avail`) | F2 `Send`, `GwRes`; D13/D14/D20/D21 | BR-08, BR-10, BR-12 |

The i* models express intentions and dependencies, not proof of runtime compliance. `m_outage` contributes to protecting confirmation/revenue but can hurt seamless checkout; it is an exception-handling task, not mandatory on the happy path. `m_secure` and `m_audit` represent requirements; no security certification, durable audit or real settlement is claimed.

## SD dependency inventory

| ID | Depender → dependee | Dependum |
|---|---|---|
| D1 | Customer → Marketplace | Basket accepted (stock confirmed) |
| D2 | Customer → Marketplace | Delivery or collection arrangements known |
| D3 | Customer → Marketplace | Order split by producer |
| D9 | Marketplace → Customer | Order placed |
| D10 | Marketplace → Customer | Payment details |
| D4 | Customer → Marketplace | Order confirmed |
| D5 | Customer → Marketplace | Seamless checkout |
| D6 | Customer → Marketplace | Secure payment and personal data |
| D11 | Marketplace → Producer | Current stock levels |
| D12 | Marketplace → Producer | Delivery or collection options |
| D18 | Producer → Marketplace | Order notice of at least 48 hours |
| D15 | Producer → Marketplace | Notified of their own orders |
| D16 | Producer → Marketplace | Transparent audit trail |
| D17 | Producer → Marketplace | Little technical effort |
| D13 | Marketplace → Payment Service | Payment authorised |
| D14 | Payment Service → Marketplace | Payment request with order reference |
| D21 | Marketplace → Payment Service | Payment result (approved, declined or unavailable) |
| D20 | Marketplace → Payment Service | Payment service available |
| D8 | Customer → Producer | Reliable, consistent supply |
| D19 | Producer → Customer | Orders |

## Review instructions

Open both new `.txt` files in the same piStar tool used by the group. Confirm all actors, dependency arrows and labels are visible and reposition if necessary. Cross-check the above IDs in the existing Camunda Modeler diagrams. Ask Rayyan to review the Customer/Producer rationale and Nour to incorporate the agreed names in TRACEABILITY.md. Do not overwrite their work or claim their feedback has been resolved by this change.
