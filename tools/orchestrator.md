---
spec_version: 1.0
tool_id: assay.orchestrator
stage: all
executor: host-runner
mode: fail-closed
governs: spec/language.spec.md
---

# Assay Pipeline Orchestrator Contract

## Purpose
Coordinate sequential execution of Assay Stages 0 through 5 over plain-text build artifacts in `build/` with zero hidden cross-stage memory and strict fail-closed gating.

## Execution Order
1. **Stage 0 (`tools/preflight.tool.md`)** — Execute locally via `scripts/preflight.py` (Non-AI). If exit code != 0 or `build/preflight-manifest.md` != `PASS`, STOP immediately. Never send file contents to any AI model.
2. **Stage 1 (`tools/parse.tool.md`)** — Invoke AI runtime cleared by Stage 0 with ONLY the Stage 1 contract, `spec/language.spec.md`, and manifest files. Verify Exit Gate.
3. **Stage 2 (`tools/link.tool.md`)** — Invoke AI runtime with Stage 2 contract and Stage 1 `build/parsed/*.parsed.md` outputs (fresh context, no Stage 1 chat history). Verify Exit Gate.
4. **Stage 3 (`tools/lint.tool.md`)** — Invoke AI runtime with Stage 3 contract and Stage 2 outputs + active `Profile:`. Verify Exit Gate.
5. **Stage 4 (`tools/verify.tool.md`)** — Invoke AI runtime with Stage 4 contract and Stage 2/3 outputs. Verify Exit Gate.
6. **Stage 5 (`tools/emit.tool.md`)** — Invoke AI runtime with Stage 5 contract and verified Stage 2/4 outputs. Verify Exit Gate, provenance coverage, and sanitization log.

## Invariants
- **Context Isolation:** Each AI stage MUST start in a clean context reading only its declared on-disk inputs.
- **Immutability of Source:** No stage tool may modify entry source files directly; all suggested changes are returned via `build/diagnostics.md`.
- **Fail-Closed Halt:** Any stage emitting one or more `[ERROR]` diagnostics halts the pipeline immediately.
