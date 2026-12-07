---
spec_version: "1.0"
doc_id: SLA-CLOUD-01
title: Cloud Platform Availability SLA
version: 1.0.0
status: active
owner: "[@LegalOps]"
profile: ../profiles/legal-contract.md
classification_scheme: ../profiles/classification.md#CORP-SEC
classification: CONFIDENTIAL
caveats: [NDA-REQUIRED]
default_portion: PUBLIC
precedence: fail-closed
imports:
  - ../glossary/common-terms.md
---

# Service Availability and Credits

This agreement establishes binding availability targets and automated billing credits for production cloud subscriptions.

Actor: [@LegalOps]
  Kind: role
  Legal operations team authorized to maintain and release standard customer agreements.

Actor: [@Provider]
  Kind: legal-entity
  CloudCo AS, operator of the managed platform.

Actor: [@Customer]
  Kind: legal-entity
  Subscribing organization identified on the active order form.

[ENT-CONTRACT] Entity: Active Subscription Agreement
  Kind: asset
  Executed master subscription agreement incorporating this SLA.

Define: [[Monthly Uptime]]
  Percentage of total minutes in a calendar month during which [[Production Services]] respond to health probes within [[Probe Timeout]], after excluding maintenance covered by [#SLA-01-E1].
  Aliases: [[Uptime]]
  Formula: ((total_minutes - (observed_downtime - excluded_scheduled_downtime)) / total_minutes) * 100
  Unit: percent

[SLA-01] Rule: [@Provider] MUST maintain at least 99.9% [[Monthly Uptime]]
  for all [[Production Services]] under [#ENT-CONTRACT].
  Scope: Production

[SLA-01-E1] Exception:
  Overrides: [#SLA-01]
  When: [[Scheduled Maintenance]] is announced at least 72 hours prior to [@Customer]
  Downtime during the announced maintenance window MUST NOT count against [[Monthly Uptime]].

[SLA-02] Invariant: Total [[Service Credit]] issued to [@Customer] for any
  calendar month MUST NOT exceed 100% of that month's recurring fee.

[SLA-TBL-01] Table: Monthly Service Credit Tiers
  Match: first-match
  Inputs: [[Monthly Uptime]]
  Outputs: [[Service Credit]]
  | [[Monthly Uptime]] | [[Service Credit]] |
  | :--- | :--- |
  | >= 99.9% | 0% |
  | >= 99.0% and < 99.9% | 10% |
  | < 99.0% | 25% |

[SLA-TBL-T1] Check: Target uptime receives no credit
  Verifies: [#SLA-TBL-01]
  Given [[Monthly Uptime]] = 99.9%
  Then [[Service Credit]] = 0%

[SLA-TBL-T2] Check: Lower middle-tier boundary receives a 10% credit
  Verifies: [#SLA-TBL-01]
  Given [[Monthly Uptime]] = 99.0%
  Then [[Service Credit]] = 10%

[SLA-TBL-T3] Check: Below the middle tier receives a 25% credit
  Verifies: [#SLA-TBL-01]
  Given [[Monthly Uptime]] = 98.9%
  Then [[Service Credit]] = 25%

[SLA-01-V1] On-Violation: [#SLA-01]
  Cure-Window: 15 [[Business Days]]
  [@Provider] MUST notify [@Customer] of the [[Service Credit]] specified in [#SLA-TBL-01] within 15 [[Business Days]] and apply it to the next invoice.

[SLA-03] [CONFIDENTIAL // NDA-REQUIRED] Rule: [@Provider] MUST retain root-cause
  postmortem telemetry logs for 180 calendar days and cap enterprise fee exposure at
  {CONFIDENTIAL // NDA-REQUIRED: 12 months of trailing subscription fees | Fallback: "applicable statutory cap"}.
  Fallback: "Postmortem retention and liability caps are governed by the executed NDA."

[SLA-STATE] State: Agreement Lifecycle
  Subject: [#ENT-CONTRACT]
  Initial: Draft
  Terminal: Terminated
  Transitions:
    - Draft -> Active | On: [#APP-SIGN] | By: [@Provider], [@Customer]
    - Active -> Suspended | On: Invoice overdue > 30 [[Business Days]] | By: [@Provider]
    - Suspended -> Active | On: Overdue balance paid in full | By: [@Provider]
    - Active -> Terminated | On: Written termination notice | By: [@Provider], [@Customer]

[SLA-01-T1] Check: Announced maintenance with 96h notice yields zero credit
  Verifies: [#SLA-01], [#SLA-01-E1], [#SLA-TBL-01], [#SLA-02]
  Given raw observed uptime before exclusions is 99.7%
  And 0.3% of total monthly minutes are downtime during [[Scheduled Maintenance]] with 96 hours notice
  Then effective [[Monthly Uptime]] is 100.0%
  And [@Provider] owes 0% [[Service Credit]]

[SLA-01-T2] Check: Unplanned outage to 99.5% triggers 10% credit tier
  Verifies: [#SLA-01], [#SLA-01-V1], [#SLA-TBL-01], [#SLA-02]
  Given raw [[Monthly Uptime]] is 99.5% with no exceptions
  Then [@Provider] owes 10% [[Service Credit]] and MUST notify [@Customer] within 15 [[Business Days]]
  And [#SLA-02] remains satisfied

[SLA-03-T1] Check: Confidential liability rule holds under NDA scope
  Verifies: [#SLA-03]
  Given [@Customer] has executed NDA coverage
  Then [@Provider] retains postmortem telemetry for 180 calendar days

[APP-SIGN] Approve: Document
  Action: release
  Approved-By: [@LegalOps]
  Date: 2026-12-06
  Rationale: Fictional example approval; no customer distribution is authorized.

[OUT-NDA] Target: Full Customer SLA (Under NDA)
  Format: pdf
  Output: dist/cloud-sla-v1.0-confidential.pdf
  Audience: external-legal
  Max-Classification: CONFIDENTIAL
  Allowed-Caveats: [NDA-REQUIRED]
  Sanitization: fail
  Include: prose, definitions, rules, invariants, exceptions, tables
  Exclude: checks, notes

[OUT-PUB] Target: Public Website SLA Summary
  Format: pdf
  Output: dist/cloud-sla-v1.0-public.pdf
  Audience: public-web
  Max-Classification: PUBLIC
  Allowed-Caveats: []
  Sanitization: redact
  Include: prose, definitions, rules, invariants, exceptions, tables
  Exclude: checks, notes
