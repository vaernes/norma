---
spec_version: "1.0"
doc_id: PROF-CLASS-01
title: Example Information Classification Schemes
version: 1.0.0
status: active
---

# Example Classification Profile

These illustrative schemes are optional. Organizations and jurisdictions should provide their own profiles, level names, caveats, and runtime policies; these examples do not establish an approved national or corporate policy.

[CORP-SEC] ClassificationScheme: Corporate Information Protection
  Levels:
    0: PUBLIC                | Mark: (PUB)  | AI-Runtime: any             | Color: green
    1: INTERNAL              | Mark: (INT)  | AI-Runtime: private-tenant  | Color: blue
    2: CONFIDENTIAL          | Mark: (CONF) | AI-Runtime: air-gapped-only | Color: amber
    3: STRICTLY-CONFIDENTIAL | Mark: (SC)   | AI-Runtime: air-gapped-only | Color: red
  Caveats: [NDA-REQUIRED, BOARD-ONLY, PII, TRADE-SECRET]

[NAT-SEC] ClassificationScheme: National Security Classification
  Levels:
    0: UNCLASSIFIED | Mark: (U) | AI-Runtime: any             | Color: green
    1: RESTRICTED   | Mark: (R) | AI-Runtime: air-gapped-only | Color: blue
    2: CONFIDENTIAL | Mark: (C) | AI-Runtime: air-gapped-only | Color: amber
    3: SECRET       | Mark: (S) | AI-Runtime: human-only      | Color: red
  Caveats: [NOFORN, REL-NATO, EYES-ONLY]

[NATION-A] ClassificationScheme: Illustrative Jurisdiction A
  Levels:
    0: OPEN       | Mark: (A0) | AI-Runtime: any
    1: CONTROLLED | Mark: (A1) | AI-Runtime: private-tenant
  Caveats: [A-ONLY]

[NATION-B] ClassificationScheme: Illustrative Jurisdiction B
  Levels:
    0: UNCLASSIFIED | Mark: (B0) | AI-Runtime: any
    1: RESTRICTED   | Mark: (B1) | AI-Runtime: air-gapped-only
  Caveats: [B-ONLY]
