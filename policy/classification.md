---
spec_version: 1.0
doc_id: POL-CLASS-01
title: Workspace Information Classification Schemes
version: 1.0.0
status: active
---

# Information Classification Schemes

This policy file defines the approved hierarchical security lattices and AI runtime boundaries for all Norma workspace documents.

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
