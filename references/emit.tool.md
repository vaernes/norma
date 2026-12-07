---
spec_version: "1.0"
tool_id: assay.emit
stage: 5
executor: proposed-deterministic-guard-with-ai-assist
mode: fail-closed
governs: references/language.spec.md#8,9.4
---

# Assay Tool Specification: Stage 5 Target Compiler, Sanitizer & Provenance Auditor

## Purpose
Define the intended safe emission of verified Norma specifications. AI may propose transformations, but classification filtering, sanitization, and provenance validation require independent deterministic enforcement. The full stage and clearance guard are not implemented; the offline runner only creates a narrowly scoped local preview.

## Inputs
1. `build/linked-model.md`, `build/symbol-table.md`, and `build/dep-graph.md` from Stage 2.
2. `build/verification-trace.md` confirming Stage 4 `PASS`.
3. Active `ClassificationScheme:` and `Profile:` files (if declared).

## Required Operations
Process each `[TARGET-ID] Target:` block independently:
1. **Scope Filtering:**
   - Select content types listed in `Include:` and strip content types listed in `Exclude:`.
   - Apply post-amendment effective wording from `build/linked-model.md`.
2. **Clearance & Sanitization Enforcement:**
   - Determine target ceilings from `Max-Classification` and permitted `Allowed-Caveats` independently per scheme. With several schemes these are namespace-to-level and namespace-to-list maps; an omitted scheme defaults to its rank `0` and no caveats. Single-scheme scalars and lists remain valid.
   - Inspect every candidate block, inline classified span, and expanded `[[Term]]` definition. An item is **over-classified** if any scheme's rank exceeds its target ceiling OR it carries a caveat not allowed in that scheme.
   - Apply the target's `Sanitization:` policy (defaults to `fail`):
     - `fail`: Emit `EMIT-CLEARANCE-ERR` citing `[TARGET-ID]` and the offending `[ID]` / span; abort emission for this target.
     - `redact`: Replace over-classified blocks or spans with a fallback independently authorized and cleared for every applicable scheme, otherwise `[REDACTED — LEVEL]`. A `Fallback:` string or `Approve:` block in source is only a claim, not evidence of authorization. Record every replacement in `build/sanitization-log.md`.
     - `omit`: Remove over-classified blocks completely and log each omission in `build/sanitization-log.md`. Run a **post-omission reference scan** over all surviving output text; if any surviving paragraph, rule, or table still cites an omitted `[#ID]` or `[[Term]]`, emit `EMIT-DANGLING-ERR` and abort emission for this target (prevents metadata leakage via broken references).
3. **Target Artifact Rendering:**
   - Compile the cleared content into the requested `Format` (`pdf`-ready Markdown/HTML, `md`, `openapi`, `json-policy`, `c4-diagram`, `compliance-matrix`, `executive-summary`, or profile-defined format) adapted to `Audience`.
   - Stamp appropriate classification banners (`Max-Classification` + active surviving caveats) on human-facing outputs.
   - Strip raw Norma markup (`[[`, `[@`, `[#`, `{...}`) into clean idiomatic formatting appropriate for the target `Format` and `Audience`.
4. **Independent Provenance and Clearance Audit:**
   - Map every emitted normative clause, requirement, policy rule, table row, or schema constraint back to its exact upstream source `[ID]` (or `[DOC_ID:ID]`) in `build/provenance.md`.
   - Independently validate each mapping and the permitted transformation; an ID citation or an AI self-check alone does not establish fidelity, clearance, or absence of paraphrased leaks.
   - Unsupported or uncheckable generated content must be rejected or independently reviewed and authorized under the applicable policy. If required validation is unavailable, emit an error and do not publish.

## Strict Prohibitions
- MUST NOT introduce new obligations, thresholds, deadlines, or assumptions during `emit` that do not exist in `build/linked-model.md`.
- MUST NOT leak over-classified text via summaries, paraphrases, footnotes, or dangling `[#ID]` titles when sanitizing for a lower-clearance target.
- MUST NOT accept the generating AI's own clearance or provenance assertion as independent validation.
- MUST NOT write a target file to `dist/` if any `EMIT-*` error occurred for that target.

## Output Contract
1. Write each passing target artifact to its declared `Output:` path under `dist/`.
2. Emit `build/provenance.md`: Structured traceability table mapping `[TARGET-ID] -> Output Artifact Section/Key -> Upstream Source [ID] -> Verification Status`.
3. Emit `build/sanitization-log.md`: Complete audit trail per `[TARGET-ID]` recording every redacted or omitted `[ID]` / inline span, original classification, applied fallback or redaction marker, and post-omission link check status.
4. Append any `EMIT-CLEARANCE-ERR`, `EMIT-DANGLING-ERR`, or `EMIT-PROV-ERR` diagnostics to `build/diagnostics.md`.

## Exit Gate
- **PASS:** Independent deterministic clearance and provenance checks have completed for every output, any required human authorization is verified, all expected artifacts are accounted for, and no errors or unknowns remain.
- **FAIL:** Halt if a check or authorization is missing or unsupported, ensure no unsanitized partial output exists in `dist/`, and return diagnostics. No passing Stage 5 implementation currently exists.
