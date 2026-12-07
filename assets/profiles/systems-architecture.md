---
spec_version: "1.0"
doc_id: PROF-ARCH-01
title: Systems Architecture & Engineering Requirements Profile
version: 1.0.0
status: active
---

# Domain Profile: Systems Architecture & Engineering Requirements

Configures Norma for industrial control systems, hardware/software architecture baselines, and safety-critical specifications without altering the 16-primitive language core.

[PROF-ARCH] Profile: Systems Architecture & Requirements
  Required-Frontmatter: [owner, classification]
  Allowed-Entity-Kinds: [system, subsystem, component, data-store, interface, external-ref]
  Default-Imports: [../glossary/iso-si-units.md]
  Lint-Rules:
    - Every [Invariant] MUST be verified by at least one [Check].
    - Every [Rule] referencing an [Entity] of Kind interface MUST declare a numeric latency, bandwidth, or throughput bound.
    - Every [Procedure] MUST declare an explicit On-Failure recovery path.
    - Every [Assumption] MUST declare an Owner and an If-False impact statement.
  Default-Targets: [architecture-pdf, c4-diagram, compliance-matrix]
