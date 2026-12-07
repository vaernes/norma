---
spec_version: "1.0"
doc_id: OFFLINE-TABLE
title: Offline Service Credit Table
version: 0.1.0
status: draft
---

# Offline Service Credit Table

This fictional numeric model illustrates selected table scenarios. It is not
a contract, a complete service agreement, or evidence of real-world uptime.

Define: [[Monthly Uptime]]
  Assumed observed monthly uptime.
  Unit: percent

Define: [[Service Credit]]
  Credit determined by the table for an assumed uptime.
  Unit: percent

[CREDIT-01] Table: Service credit tiers
  Match: first-match
  Inputs: [[Monthly Uptime]]
  Outputs: [[Service Credit]]
  | [[Monthly Uptime]] | [[Service Credit]] |
  | :--- | :--- |
  | >= 99.9% | 0% |
  | >= 99.0% and < 99.9% | 10% |
  | < 99.0% | 25% |

[CREDIT-T1] Check: At the availability target
  Verifies: [#CREDIT-01]
  Given [[Monthly Uptime]] = 99.9%
  Then [[Service Credit]] = 0%

[CREDIT-T2] Check: At the lower middle-tier boundary
  Verifies: [#CREDIT-01]
  Given [[Monthly Uptime]] = 99.0%
  Then [[Service Credit]] = 10%

[CREDIT-T3] Check: Below the middle tier
  Verifies: [#CREDIT-01]
  Given [[Monthly Uptime]] = 98.9%
  Then [[Service Credit]] = 25%

[OUT-01] Target: Local table preview
  Format: md
  Output: dist/credit-table.md
  Include: tables
