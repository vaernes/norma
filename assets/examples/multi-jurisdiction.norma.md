---
spec_version: "1.0"
doc_id: MULTI-JURISDICTION-01
title: Multi-Jurisdiction Interface Example
version: 0.1.0
status: review
owner: "[@SystemsEngineer]"
profile: ../profiles/systems-architecture.md
classification_schemes:
  NATION-A: ../profiles/classification.md#NATION-A
  NATION-B: ../profiles/classification.md#NATION-B
classification:
  NATION-A: CONTROLLED
  NATION-B: RESTRICTED
default_portion:
  NATION-A: OPEN
  NATION-B: UNCLASSIFIED
imports:
  - ../glossary/iso-si-units.md
---

# Interface Requirement

This fictional example demonstrates two independent classification schemes.
It is not an approved national policy or a verified engineering baseline.

Actor: [@SystemsEngineer]
  Kind: role
  Engineer responsible for the interface specification.

Actor: [@Gateway]
  Kind: system
  Gateway providing the health-probe interface.

[ENT-API] Entity: Health-probe interface
  Kind: interface
  Interface used to query gateway health.

Define: [[Probe Response Limit]]
  Maximum response time for a valid health probe.
  Value: 250
  Unit: ms

[REQ-01] [NATION-A:CONTROLLED] [NATION-B:RESTRICTED] Rule: [@Gateway] MUST respond to a valid probe on [#ENT-API] within [[Probe Response Limit]].

[CHECK-01] Check: A response within the limit satisfies the requirement
  Verifies: [#REQ-01]
  Given [@Gateway] receives a valid probe on [#ENT-API]
  When [@Gateway] responds after 200 ms
  Then [#REQ-01] is satisfied

[OUT-01] Target: Authorized engineering view
  Format: md
  Output: dist/multi-jurisdiction.md
  Audience: authorized-engineering
  Max-Classification:
    NATION-A: CONTROLLED
    NATION-B: RESTRICTED
  Allowed-Caveats:
    NATION-A: []
    NATION-B: []
  Sanitization: fail
  Include: prose, definitions, actors, entities, rules
  Exclude: checks
