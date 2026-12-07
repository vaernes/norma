---
spec_version: "1.0"
doc_id: EX-VAL-SSDD
title: Fictional Gateway Validator Subsystem Design Description
version: 0.1.0
status: draft
imports:
  - gateway-validator-sss.norma.md
---

# Gateway Validator Subsystem Design Description

## Scope and baselines

This fictional, proposed design addresses the imported validator SSS. The
parent gateway SSS is available through that specification's import.

## Design decision

[VDEC-01] Decision: Check message length before checking the byte sum
  Status: proposed
  Rationale: The sum is evaluated only for messages with the expected two bytes.
  Depends-On: [#EX-VAL-SSS:VREQ-01]

## Architecture and interfaces

The components jointly contribute to the allocated requirements; the
allocations alone are not verification evidence.

[VD-SYS] Entity: Validation subsystem
  Kind: subsystem
  Contains: [#VD-CHECKER], [#VD-ROUTER]
  Satisfies: [#EX-VAL-SSS:VREQ-01], [#EX-VAL-SSS:VREQ-02]

[VD-CHECKER] Entity: Message checker
  Kind: component
  Classifies messages by length and by the sum of their unsigned byte values.
  Flows-To: [#VD-ROUTER]
  Satisfies: [#EX-VAL-SSS:VREQ-01], [#EX-VAL-SSS:VREQ-02]

[VD-ROUTER] Entity: Validation router
  Kind: component
  Passes messages accepted by the checker to the validator output.
  Flows-To: [#EX-VAL-SSS:VAL-IF-OUT]
  Satisfies: [#EX-VAL-SSS:VREQ-01], [#EX-VAL-SSS:VREQ-02]

## Open design work

[VDOPEN-01] Open: Establish the validator timing budget and test setup.

## Traceability and evidence

| SSS requirement | SSDD allocations | Planned checks | Evidence |
| :--- | :--- | :--- | :--- |
| [#EX-VAL-SSS:VREQ-01] | [#VD-SYS], [#VD-CHECKER], [#VD-ROUTER] | [#EX-VAL-SSS:VCHK-01], [#EX-VAL-SSS:VCHK-02] | Not run |
| [#EX-VAL-SSS:VREQ-02] | [#VD-SYS], [#VD-CHECKER], [#VD-ROUTER] | [#EX-VAL-SSS:VCHK-03] | Not run |
