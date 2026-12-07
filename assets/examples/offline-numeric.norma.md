---
spec_version: "1.0"
doc_id: OFFLINE-NUMERIC
title: Offline Numeric Example
version: 1.0.0
status: draft
---

# Offline Numeric Example

This fictional scenario is a bounded example, not a deployment claim.

Actor: [@Gateway]
  Kind: system
  Gateway receiving health probes.

Define: [[Response Time]]
  Time from receipt of a probe to its response.
  Unit: ms

Define: [[Queue Depth]]
  Number of probes waiting to be processed.
  Unit: count

[REQ-01] Rule: [@Gateway] MUST [[Response Time]] <= 250

[REQ-02] Rule: [@Gateway] MUST [[Queue Depth]] <= 10

[CHECK-01] Check: Response within the numeric bound
  Verifies: [#REQ-01]
  Given [[Response Time]] = 200
  Then [#REQ-01] is satisfied

[CHECK-02] Check: Queue depth at the limit
  Verifies: [#REQ-02]
  Given [[Queue Depth]] = 10
  Then [#REQ-02] is satisfied

[OUT-01] Target: Local rule preview
  Format: md
  Output: dist/requirements.md
  Include: rules
