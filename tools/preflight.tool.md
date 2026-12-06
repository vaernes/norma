---
spec_version: 1.0
tool_id: assay.preflight
stage: 0
executor: deterministic-local
mode: fail-closed
governs: spec/language.spec.md#6.2
---

# Assay Tool Specification: Stage 0 Security Preflight Gate

## Purpose
Enforce classification and `AI-Runtime` clearance boundaries **locally before any AI model reads a single byte of Norma document content**. This stage MUST execute as deterministic non-AI code (CLI parser / regex scanner).

## Inputs
1. Target entry Norma source file(s) (`*.norma.md` or `*.md`).
2. Active execution environment declaration: `NORMA_AI_RUNTIME` (`any`, `private-tenant`, `air-gapped-only`, or `none`).
3. Referenced `ClassificationScheme:` file declared in frontmatter `classification_scheme` (if present).

## Required Operations
1. Parse YAML frontmatter of every entry file without invoking an LLM.
2. Recursively follow all `imports` and `profile` paths to build the complete transitive file closure. Detect and reject import cycles.
3. Load the governing `ClassificationScheme:` and map each level name to its integer rank (`0..N`) and required `AI-Runtime` tier.
4. Scan every file in the closure for:
   - Frontmatter `classification`, `caveats`, and `default_portion`.
   - Heading and block-level portion marks (`[LEVEL]` or `[LEVEL // CAVEAT, ...]`).
   - Inline classified spans (`{LEVEL: ...}` or `{LEVEL // CAVEAT: ...}`).
5. Compute the closure **High-Water Mark** = `MAX(rank)` across all scanned marks and collect the union of all discovered caveats.
6. Compare the `AI-Runtime` policy of the High-Water Mark against `NORMA_AI_RUNTIME` using strict rank order:
   `any` (0) < `private-tenant` (1) < `air-gapped-only` (2) < `human-only` (blocked for all AI).
7. If any discovered level requires `human-only`, or if `NORMA_AI_RUNTIME` ranks lower than the required `AI-Runtime`, emit `PRE-RUNTIME-ERR` and refuse to pass file contents downstream.

## Strict Prohibitions
- MUST NOT invoke any external or local LLM during Stage 0.
- MUST NOT silently downgrade, strip, or ignore unrecognized classification marks.

## Output Contract
1. Write `build/preflight-manifest.md` containing:
   - Timestamp, entry file(s), and complete resolved file list (with SHA-256 content hashes).
   - Active `ClassificationScheme` ID, computed High-Water Mark, discovered caveats, required `AI-Runtime`, and active `NORMA_AI_RUNTIME`.
   - Gate verdict (`PASS` or `FAIL`).
2. Initialize `build/diagnostics.md` and write any `PRE-RUNTIME-ERR` or `PARSE-SYNTAX-ERR` entries in Section 9.4 format:
   ```markdown
   - [ERROR] PRE-RUNTIME-ERR | file:path.norma.md | anchor:[ID] | span:"exact mark"
     Message: Required AI-Runtime (air-gapped-only) exceeds active runtime (private-tenant).
     Fix: Switch to an air-gapped runtime or remove restricted import.
   ```

## Exit Gate
- **PASS:** Zero `ERROR` entries in `build/diagnostics.md` AND `build/preflight-manifest.md` verdict is `PASS`.
- **FAIL:** Halt pipeline immediately. Do NOT invoke Stages 1–5.
