---
spec_version: "1.0"
doc_id: EX-VAL-SSS
title: Fictional Gateway Validator Subsystem Specification
version: 0.1.0
status: draft
imports:
  - gateway-sss.norma.md
---

# Gateway Validator Subsystem Specification

## Scope and context

This fictional subsystem accepts sensor messages and decides which messages
may proceed along the gateway forwarding path. The message definition and
parent requirements are imported from the gateway system SSS.

Actor: [@Validator]
  Kind: system
  Subsystem responsible for validating incoming gateway messages.

[VAL-IF-OUT] Entity: Validator output
  Kind: interface
  Handoff from validation to the gateway's subsequent forwarding path.

## Subsystem requirements

[VREQ-01] Rule: [@Validator] MUST NOT pass a message that is not a
  [[Valid Sensor Message]] to [#VAL-IF-OUT].
  Refines: [#EX-GW-SSS:REQ-02]

[VREQ-02] Rule: [@Validator] MUST pass each [[Valid Sensor Message]] to
  [#VAL-IF-OUT].
  Refines: [#EX-GW-SSS:REQ-01]

[VOPEN-01] Open: Allocate a validation latency budget from [#EX-GW-SSS:REQ-01].

## Qualification plan

These are planned functional tests, not results from an implemented system.

| Requirement | Method | Planned scenarios | Evidence |
| :--- | :--- | :--- | :--- |
| [#VREQ-01] | Functional test | [#VCHK-01], [#VCHK-02] | Not run |
| [#VREQ-02] | Functional test | [#VCHK-03] | Not run |

[VCHK-01] Check: Reject an incorrect byte sum
  Verifies: [#VREQ-01]
  Given [@Validator] receives the two bytes 20 and 234
  When validation completes
  Then [#VAL-IF-OUT] has received no copy of that message

[VCHK-02] Check: Reject a short message
  Verifies: [#VREQ-01]
  Given [@Validator] receives a message containing only the byte 20
  When validation completes
  Then [#VAL-IF-OUT] has received no copy of that message

[VCHK-03] Check: Pass a valid message
  Verifies: [#VREQ-02]
  Given [@Validator] receives the two bytes 20 and 235
  When validation completes
  Then [#VAL-IF-OUT] receives the message

## Upstream traceability

[#VREQ-01] refines [#EX-GW-SSS:REQ-02], and [#VREQ-02] refines
[#EX-GW-SSS:REQ-01]. The latter covers only a forwarding contribution;
the system's end-to-end timing remains unallocated.
