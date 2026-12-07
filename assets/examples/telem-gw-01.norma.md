---
spec_version: "1.0"
doc_id: TELEM-GW-01
title: Edge Telemetry Gateway Specification
version: 1.0.0
status: active
owner: "[@SystemsArchitect]"
profile: ../profiles/systems-architecture.md
classification_scheme: ../profiles/classification.md#NAT-SEC
classification: RESTRICTED
caveats: [REL-NATO]
default_portion: UNCLASSIFIED
precedence: fail-closed
imports:
  - ../glossary/iso-si-units.md
---

# Telemetry Ingress Architecture

This specification governs one-way telemetry collection from field control
networks to enterprise analytics storage.

Actor: [@SystemsArchitect]
  Kind: role
  Lead architect accountable for baseline approval and external interface invariants.

Actor: [@Gateway]
  Kind: system
  Hardened Linux edge appliance forwarding sensor streams.

Actor: [@SecOps]
  Kind: role
  Security operations team authorized for key management and incident response.

[ENT-DIODE] Entity: Optical Data Diode
  Kind: component
  Physical unidirectional link enforcing hardware isolation between OT and IT.
  Flows-To: [#ENT-STORE] (UDP syslog, port 514)

[ENT-STORE] Entity: Central Time-Series Store
  Kind: data-store
  Enterprise analytics cluster receiving sanitized telemetry.

Define: [[Max Forwarding Latency]]
  End-to-end processing delay from ingress frame receipt to diode transmission.
  Value: 50
  Unit: ms

[ASM-01] Assumption: Field sensors synchronize clocks via local Stratum-2 NTP.
  Owner: [@SystemsArchitect]
  If-False: Latency measurements cannot be verified across nodes.

[DEC-01] Decision: Use physical optical diode rather than dual firewalls
  Status: accepted
  Date: 2026-12-01
  Decided-By: [@SystemsArchitect]
  Alternatives-Rejected:
    - Dual stateful firewalls (software vulnerabilities allow reverse channel)
  Rationale: Enforces physical unidirectionality required by [#SEC-01].

[SEC-01] Invariant: [@Gateway] MUST NOT transmit any packet from [#ENT-STORE]
  back into the OT control zone under any operating state.

[GW-01] Rule: [@Gateway] MUST forward valid sensor frames within
  [[Max Forwarding Latency]] and keep acoustic chassis emissions below
  {RESTRICTED // REL-NATO: 22 dB at 1 meter | Fallback: "approved site acoustic limits"}.
  Depends-On: [#ASM-01]

[GW-01-E1] Exception:
  Overrides: [#GW-01]
  When: [[Operating Mode]] is Maintenance
  [@Gateway] MAY buffer frames locally for up to 5 minutes without breaching latency.

[GW-01-V1] On-Violation: [#GW-01]
  Trigger: [#PROC-FALLBACK]
  [@Gateway] MUST drop non-critical diagnostic frames and alert [@SecOps] within 60 seconds.

[GW-STATE] State: Gateway Operating Modes
  Subject: [@Gateway]
  Initial: Init
  Transitions:
    - Init -> Active | On: Self-test passed | By: [@Gateway]
    - Active -> Maintenance | On: Signed maintenance token | By: [@SecOps]
    - Maintenance -> Active | On: Maintenance complete and signed release | By: [@SecOps]
    - Active -> Degraded | On: Buffer utilization >= 80% | By: [@Gateway]
    - Degraded -> Active | On: Buffer utilization < 40% | By: [@Gateway]

[GW-TBL-01] Table: Buffer Load Shedding Policy
  Match: unique
  Inputs: Buffer Utilization
  Outputs: Action
  | Buffer Utilization | Action |
  | :--- | :--- |
  | < 80% | Forward all frames |
  | >= 80% and < 95% | Drop diagnostic frames |
  | >= 95% | Halt non-safety ingestion and alert [@SecOps] |

[PROC-FALLBACK] [RESTRICTED // REL-NATO] Procedure: Degraded Buffer Recovery
  Trigger: Buffer utilization reaches 95%
  Timeout: 10 minutes
  1. [@Gateway] MUST throttle diagnostic streams and log event hash locally.
  2. [@SecOps] MUST inspect optical link attenuation on [#ENT-DIODE].
  3. [@SecOps] MUST verify recovery before clearing Degraded state.
  On-Failure: [@SecOps] MUST switch [#ENT-DIODE] to standby optical pair.
  Fallback: "Standard vendor recovery procedure applies."

[GW-01-T1] Check: Maintenance mode allows 3-minute buffering without violation
  Verifies: [#GW-01], [#GW-01-E1], [#GW-STATE], [#SEC-01]
  Given [@Gateway] is in Maintenance state
  And frames are buffered for 3 minutes
  Then [#GW-01] is satisfied via [#GW-01-E1]
  And [#SEC-01] remains satisfied

[APP-01] Approve: Document
  Action: release
  Approved-By: [@SystemsArchitect]
  Date: 2026-12-06
  Rationale: Fictional example approval; no deployment verification is implied.

[OUT-INT] Target: Internal Engineering Baseline (Restricted)
  Format: pdf
  Output: dist/telem-gw-v1.0-restricted.pdf
  Audience: internal-engineering
  Max-Classification: RESTRICTED
  Allowed-Caveats: [REL-NATO]
  Sanitization: fail
  Include: prose, definitions, actors, entities, rules, invariants, exceptions, tables, states, procedures
  Exclude: checks, notes

[OUT-EXT] Target: External Supplier Brief (Unclassified)
  Format: pdf
  Output: dist/telem-gw-v1.0-unclassified.pdf
  Audience: external-vendor
  Max-Classification: UNCLASSIFIED
  Allowed-Caveats: []
  Sanitization: redact
  Include: prose, definitions, actors, entities, rules, invariants, exceptions, tables, states, procedures
  Exclude: checks, notes, decisions, assumptions
