---
spec_version: "1.0"
doc_id: OFFLINE-MIXED
title: Offline Gateway Model
version: 0.1.0
status: draft
---

# Offline Gateway Model

This fictional model illustrates a conditional timing scenario and an
independent range proof. Assumed values and ranges are not evidence about a
real gateway.

Actor: [@Gateway]
  Kind: system
  Fictional gateway forwarding messages.

Define: [[Operating Mode]]
  Assumed operating mode.

Define: [[Delivery Time]]
  Assumed elapsed time to deliver a valid message.
  Unit: ms

Define: [[Buffer Utilization]]
  Assumed percentage of the forwarding buffer in use.
  Range: [0, 100]
  Unit: percent

[REQ-01] Rule: [@Gateway] MUST [[Delivery Time]] <= 500 ms
  When: [[Operating Mode]] is Active

[INV-01] Invariant: [[Buffer Utilization]] MUST <= 100%

[CHECK-01] Check: Delivery at the limit
  Verifies: [#REQ-01]
  Given [[Operating Mode]] is Active
  And [[Delivery Time]] = 500 ms
  Then [#REQ-01] is satisfied

[CHECK-02] Check: Delivery beyond the limit
  Verifies: [#REQ-01]
  Given [[Operating Mode]] is Active
  And [[Delivery Time]] = 501 ms
  Then [#REQ-01] is violated

[OUT-01] Target: Local model preview
  Format: md
  Output: dist/gateway-model.md
  Include: rules, invariants
