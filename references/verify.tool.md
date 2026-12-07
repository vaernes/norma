---
spec_version: "1.0"
tool_id: assay.verify
stage: 4
executor: proposed-ai-assist-and-independent-checker
mode: fail-closed
governs: references/language.spec.md#5.5,5.16,9.4
---

# Assay Tool Specification: Stage 4 Oracle and Invariant Verification

## Purpose
Evaluate supported `Check:` scenarios and verify invariants only within an explicitly defined model and scope. AI may suggest models, derivations, and counterexamples, but its output is untrusted. The full stage and independent checker are not implemented; the offline checker and runner evaluate bounded numeric scenarios and closed-range invariant models only.

## Inputs
1. `build/linked-model.md`, `build/symbol-table.md`, and `build/dep-graph.md` from Stage 2.
2. `build/lint-report.md` confirming Stage 3 `PASS`.

## Required Operations
1. Inventory all source `Check:` and `Invariant:` blocks and bind the model, assumptions, source IDs, and input hashes to the verification record. Missing or unsupported inputs yield `UNKNOWN`.
2. Independently execute supported `Check:` scenarios with deterministic semantics. Record the derivation and referenced source IDs. Report `PASS`, `FAIL`, or `UNKNOWN`; an AI-generated derivation alone cannot establish `PASS`.
3. Independently check each invariant against an explicitly bounded or formal model. Report:
   - `PROVED` only when a sound, independent checker establishes the property over the complete declared model and scope.
   - `VIOLATED` when a concrete counterexample is independently reproduced.
   - `UNKNOWN` when the model, source mapping, assumptions, checker, or completeness evidence is missing or unsupported.
4. AI-generated boundary probes can discover defects, but no counterexample found in a finite set of probes is not a proof. A proof is relative to its model and assumptions; it does not establish that the model faithfully describes the real system or all natural-language intent.
5. Independently validate supported workflow and state transitions. Unsupported transitions or ambiguous semantics yield `UNKNOWN`.

## Strict Prohibitions
- MUST NOT accept an AI self-assessment as proof or silently treat `UNKNOWN` as `PASS`.
- MUST NOT claim source-level or real-world proof solely because a generated model passed.
- MUST NOT ignore a conflicting interpretation by picking whichever rule agrees with the `Then` assertion.

## Output Contract
1. Emit `build/verification-trace.md` containing:
   - Every `[CHECK-ID]` (`PASS` / `FAIL` / `UNKNOWN`) and every `[INV-ID]` (`PROVED` / `VIOLATED` / `UNKNOWN`), with model scope, assumptions, source/input hashes, and independently checked evidence.
   - Derivations and reproduced counterexamples, plus an explicitly non-proof probe log.
2. Append `VER-ORACLE-ERR`, `VER-INV-ERR`, or `VER-UNKNOWN-ERR` diagnostics to `build/diagnostics.md` in Section 9.4 format.

## Exit Gate
- **PASS:** The complete source inventory is accounted for, every applicable `Check:` is independently `PASS`, every applicable invariant is independently `PROVED` within its declared scope, and no `UNKNOWN` or error remains.
- **FAIL:** Halt on `FAIL`, `VIOLATED`, `UNKNOWN`, missing evidence, or an unavailable checker. No passing full Stage 4 implementation currently exists.
