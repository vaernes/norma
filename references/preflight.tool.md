---
spec_version: "1.0"
tool_id: assay.preflight
stage: 0
executor: deterministic-local
mode: fail-closed
governs: references/language.spec.md#6.2
---

# Assay Tool Specification: Stage 0 Security Preflight Gate

## Purpose
Check classification locally without an AI model. The current implementation compares a declared runtime with policy but cannot verify the actual backend or authorize a model request. A trusted host must enforce the boundary described in `references/orchestrator.md`.

## Inputs
1. Target entry Norma source file(s) (`*.norma.md` or `*.md`).
2. Declared execution environment: `NORMA_AI_RUNTIME` (`any`, `private-tenant`, `air-gapped-only`, or `none`); this is not runtime attestation.
3. Optional classification profile or glossary files referenced by `classification_scheme` or `classification_schemes`.

## Required Operations
1. Parse YAML frontmatter of every entry file without invoking an LLM.
2. Recursively follow local `imports`, `profile`, profile default imports, and classification scheme references. Detect cycles and reject unsupported remote references.
3. Load each document's governing schemes and map each level to its scheme-local rank and required `AI-Runtime` tier. Scan files without their own declarations against all schemes known in the closure; reject ambiguous unqualified marks.
4. Scan every file in the closure for:
   - Frontmatter `classification`, `caveats`, and `default_portion`.
   - Qualified heading and block marks (`[SCHEME:LEVEL]`), or unqualified marks only when unambiguous.
   - Qualified inline spans (`{SCHEME:LEVEL: ...}`), or unqualified spans only when unambiguous.
5. Compute a separate closure High-Water Mark and caveat union for each scheme; never compare ranks from different schemes.
6. Compare the strongest `AI-Runtime` requirement across all scanned marks against `NORMA_AI_RUNTIME` using strict rank order:
   `any` (0) < `private-tenant` (1) < `air-gapped-only` (2) < `human-only` (blocked for all AI).
7. If any discovered level requires `human-only`, if `NORMA_AI_RUNTIME` is `none`, or if the declaration ranks lower than the required `AI-Runtime`, emit `PRE-RUNTIME-ERR` and refuse to pass file contents downstream.

## Strict Prohibitions
- MUST NOT invoke any external or local LLM during Stage 0.
- MUST NOT silently downgrade, strip, or ignore unrecognized classification marks.

## Output Contract
1. Write `build/preflight-manifest.md` containing:
   - Timestamp, entry file(s), and complete resolved file list (with SHA-256 content hashes).
   - Each scheme namespace, its High-Water Mark and caveats, the strongest required `AI-Runtime`, and active `NORMA_AI_RUNTIME`.
   - Policy-check verdict (`PASS` or `FAIL`), `Runtime Identity Verified: NO`, and `AI Authorization: NOT GRANTED`.
2. Initialize `build/diagnostics.md` and write any `PRE-RUNTIME-ERR` or `PARSE-SYNTAX-ERR` entries in Section 9.4 format:
   ```markdown
   - [ERROR] PRE-RUNTIME-ERR | file:path.norma.md | anchor:[ID] | span:"exact mark"
     Message: Required AI-Runtime (air-gapped-only) exceeds active runtime (private-tenant).
     Fix: Switch to an air-gapped runtime or remove restricted import.
   ```

## Exit Gate
- **PASS:** Zero `ERROR` entries in `build/diagnostics.md` AND the policy-check verdict is `PASS`. This is not authorization to invoke an AI model.
- **FAIL:** Halt pipeline immediately. Do NOT invoke Stages 1–5.
