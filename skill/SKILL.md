---
name: norma
description: Author and maintain Norma specifications, run the local Stage 0 policy check, and consult the proposed Assay and Norma Folio contracts. Systems engineering is the primary use case; profiles support other domains and optional classification schemes.
---

# Norma

Author and compile plain-text specifications, architectures, contracts, and policies written in the **Norma** v1.0 language using the **Assay** Stage 0-5 fail-closed toolchain.

## When to Use

- Authoring a new Norma specification, architecture decision baseline, legal SLA, or operational policy from scratch.
- Promoting rough human notes or legacy prose into valid Norma v1.0 syntax without introducing programmer jargon.
- Running Stage 0 preflight or discussing the proposed **Assay** compiler stages.
- Auditing a document for ambiguity, missing actors, unit mismatches, decision table gaps, untested rules, or security ceiling violations.
- Planning sanitized multi-target outputs and provenance checks; emission is not implemented.
- Designing or implementing **Norma Folio** word processor features against the canonical AST and round-trip serialization contract.

## Repository Contracts

Load the authoritative files directly from the repository rather than guessing syntax or error codes:

- `spec/language.spec.md`: Norma language specification (16 core primitives, two core directives, optional classification profiles, and the Norma Folio editor contract).
- `tools/orchestrator.md`: Stage 0-5 pipeline execution rules and context isolation invariants.
- `tools/preflight.tool.md`: Stage 0 deterministic security preflight contract.
- `tools/parse.tool.md`: Stage 1 semantic parser contract.
- `tools/link.tool.md`: Stage 2 semantic linker and security lattice contract.
- `tools/lint.tool.md`: Stage 3 ambiguity, completeness, and profile linter contract.
- `tools/verify.tool.md`: Stage 4 oracle verifier and invariant prover contract.
- `tools/emit.tool.md`: Stage 5 target compiler, sanitizer, and provenance auditor contract.
- `scripts/preflight.py`: Python Stage 0 local preflight policy check.

## Core Principles

1. **Progressive formality:** Valid plain Markdown is a valid Norma draft. Add formal primitives (`Rule:`, `Invariant:`, `Define:`, `Check:`, etc.) only where precision and enforceability matter.
2. **Fail-closed compilation:** Never silently infer missing actors, invent undefined terms, suppress cross-file contradictions, or bypass classification ceilings during Assay compilation. Stop and report structured diagnostics so the human author remains in control.
3. **Plain-text state on disk:** Stages communicate through inspectable files under `build/`, never hidden conversational assumptions.
4. **Classification first:** Stage 0 checks a runtime declaration but does not verify or authorize an actual backend. This repository has no trusted host; do not send classified content to an AI model based on a preflight `PASS`. Never downgrade content without authorization under each applicable scheme.

## Workflow 1: Author or Promote Prose to Norma

1. Consult `spec/language.spec.md` for exact frontmatter ordering, inline tokens (`[[Term]]`, `[@Actor]`, `[#ID]`, `{LEVEL: text}`), uppercase modality (`MUST`, `MUST NOT`, `SHOULD`, `MAY`), and the 16 core primitives.
2. Select an appropriate domain `Profile:`. If classification is needed, select the organization's or jurisdictions' own classification profile or glossary; several independent schemes may apply.
3. Keep narrative context as unmarked Markdown. Promote enforceable obligations into anchored blocks (`[PREFIX-NN] Rule:`, `Invariant:`, `Exception:`, `On-Violation:`), dynamics into `State:`, `Procedure:`, or `Table:`, and governance into `Decision:`, `Assumption:`, `Open:`, or `Approve:`.
4. Add at least one concrete `Check:` (`Given / When / Then`) oracle per critical `Rule:` or `Invariant:`.
5. Declare at least one `Target:` block specifying format, audience, `Max-Classification`, `Allowed-Caveats`, and `Sanitization` (`fail`, `redact`, or `omit`).
6. Format strictly per Section 9.3 canonical serialization rules (UTF-8, LF endings, 2-space continuation indentation, single blank line between top-level blocks).

## Workflow 2: Run the Assay Compiler Pipeline (Stages 0-5)

Only Stage 0 is implemented. Stages 1–5 below are proposed contracts, not an executable pipeline. Do not process classified content with an AI stage unless a trusted host independently verifies the actual backend and dispatches the exact captured, assessed bytes as required by `tools/orchestrator.md`.

1. **Stage 0 (`preflight`):** Run `NORMA_AI_RUNTIME=<tier> python3 scripts/preflight.py <entry.norma.md>` locally (Non-AI). Confirm `build/preflight-manifest.md` verdict is `PASS`.
2. **Stage 1 (`parse`):** Follow `tools/parse.tool.md`. Validate frontmatter, block types, anchors, portion inheritance, actors (`PARSE-ACTOR-ERR`), and uppercase modality (`PARSE-MODAL-ERR`).
3. **Stage 2 (`link`):** Follow `tools/link.tool.md`. Emit `build/symbol-table.md`, `build/dep-graph.md`, and `build/linked-model.md`. Enforce symbol resolution, amendments, precedence, invariant protection, and classification ceilings (`SEC-CEILING-ERR`, `SEC-DOWNGRADE-ERR`).
4. **Stage 3 (`lint`):** Follow `tools/lint.tool.md`. Audit `Open:` blockers in active docs, lowercase modals, vagueness, dimensional/unit consistency, decision table gaps/overlaps, state deadlocks, test coverage, and active `Profile:` rules. Ignore unmarked prose and `Note:` blocks.
5. **Stage 4 (`verify`):** Require an independent checker and explicit model scope. AI-only probes are not proofs; unsupported or unverified results are `UNKNOWN` and halt.
6. **Stage 5 (`emit`):** Require independent deterministic clearance, transformation-fidelity, provenance checks, and any required authenticated authorization. If these are unavailable, do not publish output.

## Diagnostic Format

```markdown
- [SEVERITY] CODE | file:path.norma.md | anchor:[ID] | span:"exact substring"
  Message: Plain-language explanation of the defect.
  Fix: Optional exact replacement text or structured action.
```

## Gotchas

- **Never smooth over ambiguity during compilation:** Missing actors, lowercase modals, and vague thresholds must emit diagnostics rather than silent fixes.
- **Keep prose clean:** Do not lint ordinary explanatory paragraphs or `Note:` blocks.
- **Do not mutate source files silently:** Report fixes via `build/diagnostics.md` unless explicitly editing in Author mode.
- **Protect invariants strictly:** No `Exception:`, `Amend:`, or `precedence:` rule may weaken an `Invariant:`.
