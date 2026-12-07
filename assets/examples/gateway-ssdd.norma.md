---
spec_version: "1.0"
doc_id: EX-GW-SSDD
title: Fictional Gateway System Design Description
version: 0.1.0
status: draft
imports:
  - gateway-sss.norma.md
  - gateway-validator-sss.norma.md
---

# Gateway System Design Description

## Scope and baselines

This fictional design addresses the gateway SSS and the validator subsystem
SSS imported above. The decisions and allocations are proposed, not evidence
that a system satisfies the requirements.

## System-wide design decisions

[DEC-01] Decision: Use a bounded forwarding queue
  Status: proposed
  Rationale: A bounded queue makes overload behavior an explicit design concern.
  Depends-On: [#EX-GW-SSS:REQ-01]

[DEC-02] Decision: Validate messages before they enter the queue
  Status: proposed
  Rationale: The forwarding path needs a common rejection point for invalid messages.
  Depends-On: [#EX-GW-SSS:REQ-02]

[DEC-03] Decision: Report detected sensor-link loss through a monitor
  Status: proposed
  Rationale: Connection alerts need a defined responsibility separate from message forwarding.
  Depends-On: [#EX-GW-SSS:REQ-03]

## Architecture and interfaces

The sensor input [#EX-GW-SSS:IF-03] feeds the validator. The queue receives
messages only from the validator, and the sender receives them only from the
queue. The allocations below describe contributions by components; meeting a
system-level requirement may depend on several components working together.

[DES-SYS] Entity: Gateway processing subsystem
  Kind: subsystem
  Contains: [#DES-VALIDATOR], [#DES-QUEUE], [#DES-SENDER], [#DES-MONITOR]
  Satisfies: [#EX-GW-SSS:REQ-01], [#EX-GW-SSS:REQ-02], [#EX-GW-SSS:REQ-03]

[DES-VALIDATOR] Entity: Message validator
  Kind: component
  Passes valid sensor messages to the forwarding queue.
  Flows-To: [#DES-QUEUE]
  Satisfies: [#EX-GW-SSS:REQ-01], [#EX-GW-SSS:REQ-02]

[DES-QUEUE] Entity: Forwarding queue
  Kind: component
  Holds validated messages for the sender.
  Flows-To: [#DES-SENDER]
  Satisfies: [#EX-GW-SSS:REQ-01]

[DES-SENDER] Entity: Message sender
  Kind: component
  Delivers messages to the operator data interface.
  Flows-To: [#EX-GW-SSS:IF-01]
  Satisfies: [#EX-GW-SSS:REQ-01]

[DES-MONITOR] Entity: Sensor connection monitor
  Kind: component
  Reports detected sensor-link loss to the operator alert interface.
  Flows-To: [#EX-GW-SSS:IF-02]
  Satisfies: [#EX-GW-SSS:REQ-03]

## Open design work

[OPEN-02] Open: Establish the queue capacity, overload behavior, and latency budget.

[OPEN-03] Open: Establish the connection monitor's detection method and timing budget.

## Traceability and evidence

| SSS requirement | SSDD allocations | Planned checks | Evidence |
| :--- | :--- | :--- | :--- |
| [#EX-GW-SSS:REQ-01] | [#DES-SYS], [#DES-VALIDATOR], [#DES-QUEUE], [#DES-SENDER] | [#EX-GW-SSS:CHK-01], [#EX-GW-SSS:CHK-02] | Not run |
| [#EX-GW-SSS:REQ-02] | [#DES-SYS], [#DES-VALIDATOR] | [#EX-GW-SSS:CHK-03] | Not run |
| [#EX-GW-SSS:REQ-03] | [#DES-SYS], [#DES-MONITOR] | [#EX-GW-SSS:CHK-04], [#EX-GW-SSS:CHK-05] | Not run |

The validator requirements [#EX-VAL-SSS:VREQ-01] and
[#EX-VAL-SSS:VREQ-02] refine the allocations to [#DES-VALIDATOR].
They do not yet allocate the end-to-end latency budget. The monitor has not
been decomposed into a separate subsystem specification.

The latency budgets, test setups, and results remain open; the allocations
do not demonstrate that the system meets the requirements.
