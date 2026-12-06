---
spec_version: 1.0
tool_id: assay.verify
stage: 4
executor: ai
mode: fail-closed
governs: spec/language.spec.md#5.5,5.16,9.4
---

# Assay Tool Specification: Stage 4 Oracle Verifier & Invariant Prover

## Purpose
Prove that every declared `Check:` scenario derives a single unambiguous result matching its assertions, and probe the linked rule set adversarially to confirm no reachable state or rule combination violates an `Invariant:`.

## Inputs
1. `build/linked-model.md`, `build/symbol-table.md`, and `build/dep-graph.md` from Stage 2.
2. `build/lint-report.md` confirming Stage 3 `PASS`.

## Expected AI Operations
1. **Explicit Oracle Execution (`Check:`):**
   For every `Check:` block in the linked model:
   - Load initial facts from `Given` / `And` and trigger event from `When` (if present).
   - Filter active rules by `Effective:`, `Until:`, `Scope:`, and `When:` applicability conditions.
   - Evaluate relevant `Define:` formulas, `Table:` lookups (respecting `Match:` semantics), `Rule:` obligations, `Exception:` overrides, and `On-Violation:` remedies step-by-step.
   - Record an explicit derivation chain citing every evaluated `[#ID]` and intermediate numerical calculation.
   - Compare derived outcomes against every `Then` / `And` assertion:
     - **PASS:** Every assertion holds AND no alternative rule path yields a contradictory outcome.
     - **FAIL (`VER-ORACLE-ERR`):** Any assertion fails, depends on an undefined assumption, OR two active rules/exceptions produce conflicting outcomes for the same inputs.
2. **Adversarial Invariant Probing (`Invariant:`):**
   For every `Invariant:` block in the linked model:
   - Actively construct boundary scenarios across all linked `Rule:`, `Exception:`, `Table:` rows, `State:` transitions, `Procedure:` steps, and `On-Violation:` remedies.
   - Test boundary edges: minimum/maximum thresholds, simultaneous exceptions, degraded/maintenance operating states, and failure recovery branches.
   - If ANY reachable scenario causes a violation of an `Invariant:`, emit `VER-INV-ERR` with the complete concrete counterexample (`Given` inputs + sequence of triggered `[#ID]` rules leading to violation).
3. **Workflow & State Consistency Check:**
   - Verify that every state transition triggered by a `Rule:`, `Procedure:`, or `On-Violation:` exists in the subject's declared `State:` machine and is executed by a permitted `By: [@Actor]`. Emit `VER-ORACLE-ERR` on illegal transitions.

## Strict Prohibitions
- MUST NOT mark a `Check:` as `PASS` without showing the explicit step-by-step derivation citing `[#ID]` anchors.
- MUST NOT ignore a conflicting interpretation by picking whichever rule agrees with the `Then` assertion—ambiguity in derivation is a mandatory `VER-ORACLE-ERR`.

## Output Contract
1. Emit `build/verification-trace.md` containing:
   - Summary table: every `[CHECK-ID]` (`PASS` / `FAIL`) and every `[INV-ID]` (`PROVED-NO-COUNTEREXAMPLE` / `VIOLATED`).
   - Detailed step-by-step derivation trace for each `Check:` citing evaluated `[#ID]`s, formulas, and table rows.
   - Adversarial probe log listing boundary cases tested against each `Invariant:` and any discovered counterexamples.
2. Append any `VER-ORACLE-ERR` or `VER-INV-ERR` diagnostics to `build/diagnostics.md` in Section 9.4 format.

## Exit Gate
- **PASS:** 100% of `Check:` blocks `PASS` with unambiguous traces AND zero `VER-INV-ERR` entries in `build/diagnostics.md`.
- **FAIL:** Halt pipeline and return `build/verification-trace.md` and `build/diagnostics.md`.
