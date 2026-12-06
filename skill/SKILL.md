---
name: norma
description: Author, promote, link, lint, verify, and compile Norma v1.0 plain-text specifications, system architectures, legal contracts, and operational policies using the Assay fail-closed toolchain. Use whenever the user mentions Norma, Assay, Norma Folio, executable prose, intent-as-code, writing specs or contracts as plain text, running Stage 0-5 compilation (preflight, parse, link, lint, verify, emit), checking document ambiguity, verifying Given/When/Then oracles, or enforcing security classification and redaction lattices.
---

# Norma

Author and compile plain-text specifications, architectures, contracts, and policies written in the **Norma** v1.0 language using the **Assay** Stage 0-5 fail-closed toolchain.

## When to Use

- Authoring a new Norma specification, architecture decision baseline, legal SLA, or operational policy from scratch.
- Promoting rough human notes or legacy prose into valid Norma v1.0 syntax without introducing programmer jargon.
- Running any or all stages of the **Assay** compiler pipeline (`preflight`, `parse`, `link`, `lint`, `verify`, `emit`).
- Auditing a document for ambiguity, missing actors, unit mismatches, decision table gaps, untested rules, or security ceiling violations.
- Generating sanitized multi-target outputs (`pdf`, `md`, `openapi`, `json-policy`, `c4-diagram`, `compliance-matrix`) with full source-ID provenance and redaction logs.
- Designing or implementing **Norma Folio** word processor features against the canonical AST and round-trip serialization contract.

## Repository Contracts

Load the authoritative files directly from the repository rather than guessing syntax or error codes:

- `spec/language.spec.md`: Complete Norma v1.0 specification (16 core primitives, 3 directives, security lattice, profiles, and Norma Folio editor contract).
- `tools/orchestrator.md`: Stage 0-5 pipeline execution rules and context isolation invariants.
- `tools/preflight.tool.md`: Stage 0 deterministic security preflight contract.
- `tools/parse.tool.md`: Stage 1 semantic parser contract.
- `tools/link.tool.md`: Stage 2 semantic linker and security lattice contract.
- `tools/lint.tool.md`: Stage 3 ambiguity, completeness, and profile linter contract.
- `tools/verify.tool.md`: Stage 4 oracle verifier and invariant prover contract.
- `tools/emit.tool.md`: Stage 5 target compiler, sanitizer, and provenance auditor contract.
- `scripts/preflight.py`: Zero-dependency Python Stage 0 local preflight runner.

## Core Principles

1. **Progressive formality:** Valid plain Markdown is a valid Norma draft. Add formal primitives (`Rule:`, `Invariant:`, `Define:`, `Check:`, etc.) only where precision and enforceability matter.
2. **Fail-closed compilation:** Never silently infer missing actors, invent undefined terms, suppress cross-file contradictions, or bypass classification ceilings during Assay compilation. Stop and report structured diagnostics so the human author remains in control.
3. **Plain-text state on disk:** Stages communicate through inspectable files under `build/`, never hidden conversational assumptions.
4. **Classification first:** Check security clearance and `AI-Runtime` boundaries before processing classified documents. Never downgrade higher-classified material without an explicit `Approve:` (`Action: declassify`) block.

## Workflow 1: Author or Promote Prose to Norma

1. Consult `spec/language.spec.md` for exact frontmatter ordering, inline tokens (`[[Term]]`, `[@Actor]`, `[#ID]`, `{LEVEL: text}`), uppercase modality (`MUST`, `MUST NOT`, `SHOULD`, `MAY`), and the 16 core primitives.
2. Select an appropriate `Profile:` and `ClassificationScheme:` (such as corporate `[CORP-SEC]` or national `[NAT-SEC]`).
3. Keep narrative context as unmarked Markdown. Promote enforceable obligations into anchored blocks (`[PREFIX-NN] Rule:`, `Invariant:`, `Exception:`, `On-Violation:`), dynamics into `State:`, `Procedure:`, or `Table:`, and governance into `Decision:`, `Assumption:`, `Open:`, or `Approve:`.
4. Add at least one concrete `Check:` (`Given / When / Then`) oracle per critical `Rule:` or `Invariant:`.
5. Declare at least one `Target:` block specifying format, audience, `Max-Classification`, `Allowed-Caveats`, and `Sanitization` (`fail`, `redact`, or `omit`).
6. Format strictly per Section 9.3 canonical serialization rules (UTF-8, LF endings, 2-space continuation indentation, single blank line between top-level blocks).

## Workflow 2: Run the Assay Compiler Pipeline (Stages 0-5)

Execute stages sequentially and halt immediately on any `[ERROR]` diagnostic in Section 9.4 format:

1. **Stage 0 (`preflight`):** Run `NORMA_AI_RUNTIME=<tier> python3 scripts/preflight.py <entry.norma.md>` locally (Non-AI). Confirm `build/preflight-manifest.md` verdict is `PASS`.
2. **Stage 1 (`parse`):** Follow `tools/parse.tool.md`. Validate frontmatter, block types, anchors, portion inheritance, actors (`PARSE-ACTOR-ERR`), and uppercase modality (`PARSE-MODAL-ERR`).
3. **Stage 2 (`link`):** Follow `tools/link.tool.md`. Emit `build/symbol-table.md`, `build/dep-graph.md`, and `build/linked-model.md`. Enforce symbol resolution, amendments, precedence, invariant protection, and classification ceilings (`SEC-CEILING-ERR`, `SEC-DOWNGRADE-ERR`).
4. **Stage 3 (`lint`):** Follow `tools/lint.tool.md`. Audit `Open:` blockers in active docs, lowercase modals, vagueness, dimensional/unit consistency, decision table gaps/overlaps, state deadlocks, test coverage, and active `Profile:` rules. Ignore unmarked prose and `Note:` blocks.
5. **Stage 4 (`verify`):** Follow `tools/verify.tool.md`. Produce explicit `[#ID]` derivation chains for every `Check:` and adversarially probe every `Invariant:` in `build/verification-trace.md`.
6. **Stage 5 (`emit`):** Follow `tools/emit.tool.md`. Compile each `Target:` under its `Max-Classification`, `Allowed-Caveats`, and `Sanitization` policy (`fail`, `redact`, or `omit` with post-omission dangling reference checks). Verify 100% source-ID provenance in `build/provenance.md` and log redactions in `build/sanitization-log.md`.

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
