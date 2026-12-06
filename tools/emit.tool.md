---
spec_version: 1.0
tool_id: assay.emit
stage: 5
executor: ai
mode: fail-closed
governs: spec/language.spec.md#8,9.4
---

# Assay Tool Specification: Stage 5 Target Compiler, Sanitizer & Provenance Auditor

## Purpose
Compile verified Norma specifications into each downstream artifact declared by `Target:` blocks while strictly enforcing target clearance, sanitization policies, reference integrity, and 100% source-ID provenance.

## Inputs
1. `build/linked-model.md`, `build/symbol-table.md`, and `build/dep-graph.md` from Stage 2.
2. `build/verification-trace.md` confirming Stage 4 `PASS`.
3. Active `ClassificationScheme:` and `Profile:` files (if declared).

## Expected AI Operations
Process each `[TARGET-ID] Target:` block independently:
1. **Scope Filtering:**
   - Select content types listed in `Include:` and strip content types listed in `Exclude:`.
   - Apply post-amendment effective wording from `build/linked-model.md`.
2. **Clearance & Sanitization Enforcement:**
   - Determine target ceiling from `Max-Classification` (defaults to rank `0` if omitted on a classified document) and permitted `Allowed-Caveats` (defaults to `[]`).
   - Inspect every candidate block, inline `{LEVEL: ...}` span, and any expanded `[[Term]]` definition. An item is **over-classified** if its rank exceeds `Max-Classification` OR it carries any caveat absent from `Allowed-Caveats`.
   - Apply the target's `Sanitization:` policy (defaults to `fail`):
     - `fail`: Emit `EMIT-CLEARANCE-ERR` citing `[TARGET-ID]` and the offending `[ID]` / span; abort emission for this target.
     - `redact`: Replace over-classified blocks or `{LEVEL: ...}` spans with their declared `Fallback:` text if present (and cleared), otherwise `[REDACTED — LEVEL]`. Record every replacement in `build/sanitization-log.md`.
     - `omit`: Remove over-classified blocks completely and log each omission in `build/sanitization-log.md`. Run a **post-omission reference scan** over all surviving output text; if any surviving paragraph, rule, or table still cites an omitted `[#ID]` or `[[Term]]`, emit `EMIT-DANGLING-ERR` and abort emission for this target (prevents metadata leakage via broken references).
3. **Target Artifact Rendering:**
   - Compile the cleared content into the requested `Format` (`pdf`-ready Markdown/HTML, `md`, `openapi`, `json-policy`, `c4-diagram`, `compliance-matrix`, `executive-summary`, or profile-defined format) adapted to `Audience`.
   - Stamp appropriate classification banners (`Max-Classification` + active surviving caveats) on human-facing outputs.
   - Strip raw Norma markup (`[[`, `[@`, `[#`, `{...}`) into clean idiomatic formatting appropriate for the target `Format` and `Audience`.
4. **Provenance Audit (Self-Check):**
   - Map every emitted normative clause, requirement, policy rule, table row, or schema constraint back to its exact upstream source `[ID]` (or `[DOC_ID:ID]`) in `build/provenance.md`.
   - Verify 100% provenance coverage: if ANY emitted normative statement cannot cite an upstream `[ID]` (hallucinated or invented obligation), emit `EMIT-PROV-ERR` and delete/quarantine the target output.

## Strict Prohibitions
- MUST NOT introduce new obligations, thresholds, deadlines, or assumptions during `emit` that do not exist in `build/linked-model.md`.
- MUST NOT leak over-classified text via summaries, paraphrases, footnotes, or dangling `[#ID]` titles when sanitizing for a lower-clearance target.
- MUST NOT write a target file to `dist/` if any `EMIT-*` error occurred for that target.

## Output Contract
1. Write each passing target artifact to its declared `Output:` path under `dist/`.
2. Emit `build/provenance.md`: Structured traceability table mapping `[TARGET-ID] -> Output Artifact Section/Key -> Upstream Source [ID] -> Verification Status`.
3. Emit `build/sanitization-log.md`: Complete audit trail per `[TARGET-ID]` recording every redacted or omitted `[ID]` / inline span, original classification, applied fallback or redaction marker, and post-omission link check status.
4. Append any `EMIT-CLEARANCE-ERR`, `EMIT-DANGLING-ERR`, or `EMIT-PROV-ERR` diagnostics to `build/diagnostics.md`.

## Exit Gate
- **PASS:** Zero Stage 5 `ERROR` entries in `build/diagnostics.md`, 100% provenance coverage in `build/provenance.md`, and clean sanitization audit in `build/sanitization-log.md`.
- **FAIL:** Halt emission for failing target(s), ensure no unsanitized partial output exists in `dist/`, and return `build/diagnostics.md`.
