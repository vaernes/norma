---
spec_version: "1.0"
doc_id: PROF-LEGAL-01
title: Legal Contracts & Service Level Agreements Profile
version: 1.0.0
status: active
---

# Domain Profile: Legal Contracts & SLAs

Configures Norma for commercial agreements, master services agreements, and SLAs without altering the 16-primitive language core.

[PROF-LEGAL] Profile: Legal Contracts & SLAs
  Required-Frontmatter: [owner, status]
  Allowed-Entity-Kinds: [asset, data, service, location, external-ref]
  Default-Imports: [../glossary/common-terms.md]
  Lint-Rules:
    - Every financial or uptime [Rule] MUST have a paired [On-Violation] remedy or credit table.
    - Every [Rule] MUST be verified by at least one [Check] scenario.
    - All duration thresholds MUST explicitly distinguish [[Business Days]] from calendar days.
    - Active documents MUST contain at least one [Approve] block with Action: sign or Action: release.
  Default-Targets: [pdf, executive-summary, json-policy]
