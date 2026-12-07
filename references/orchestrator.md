---
spec_version: "1.0"
tool_id: assay.orchestrator
stage: all
executor: host-runner
mode: fail-closed
governs: references/language.spec.md
---

# Assay Pipeline Orchestrator Contract

## Purpose
Coordinate sequential execution of Assay Stages 0 through 5 over plain-text build artifacts in `build/` with zero hidden cross-stage memory and strict fail-closed gating.

## Implementation Status and Trusted Boundary
This is a proposed full host contract, not an implemented trusted runner.
`scripts/assay.py` provides a bounded local pipeline and preview, but does not
implement the complete stages, isolated AI adapters, or a trusted host.
Stage 0's `PASS` only checks a runtime declaration; its manifest explicitly
does not grant AI authorization.

Before any AI stage can be implemented, a trusted host MUST:
- Identify and authorize the actual backend and transport using operator-controlled policy and independently established isolation; an environment variable or model's self-description is not attestation.
- Call `scripts.preflight.assess_sources`, halt on diagnostics, and send the exact captured `Document.data` bytes that were scanned. Do not reopen mutable source paths after the check.
- Include every actual source, policy, profile, specification, and contract input in the assessed closure or separately assess it before dispatch. Protect snapshots, intermediate artifacts, diagnostics, and logs according to their classifications.
- Verify complete expected artifacts and their schema before advancing stages. A missing stage, runtime adapter, attestation, input, or output is a failure, not a pass.

Full SHA-256 hashes are integrity evidence, not proof of backend identity or an atomic handoff by themselves. This repository does not yet provide the trusted host or authorize sending classified content to AI.

## Execution Order
1. **Stage 0 (`references/preflight.tool.md`)** — Run the local non-AI policy check. If it fails, STOP. A pass does not itself authorize a runtime.
2. **Stage 1 (`references/parse.tool.md`)** — Only after trusted host and backend verification, invoke the authorized runtime with the assessed Stage 1 contract, language specification, manifest, and captured source bytes. Verify all required outputs and the Exit Gate.
3. **Stage 2 (`references/link.tool.md`)** — Invoke AI runtime with Stage 2 contract and Stage 1 `build/parsed/*.parsed.md` outputs (fresh context, no Stage 1 chat history). Verify Exit Gate.
4. **Stage 3 (`references/lint.tool.md`)** — Invoke AI runtime with Stage 3 contract and Stage 2 outputs + active `Profile:`. Verify Exit Gate.
5. **Stage 4 (`references/verify.tool.md`)** — Require independent checks of all applicable oracles and model-scoped invariants. AI suggestions are untrusted; `UNKNOWN` halts the pipeline.
6. **Stage 5 (`references/emit.tool.md`)** — Require independent clearance, authorization, transformation-fidelity, and provenance checks before publishing. AI self-checks are insufficient.

## Invariants
- **Context Isolation:** Each AI stage MUST start in a clean context reading only its declared on-disk inputs.
- **Immutability of Source:** No stage tool may modify entry source files directly; all suggested changes are returned via `build/diagnostics.md`.
- **Fail-Closed Halt:** Any stage emitting one or more `[ERROR]` diagnostics halts the pipeline immediately.
