---
spec_version: "1.0"
tool_id: assay.lint
stage: 3
executor: ai
mode: fail-closed
governs: references/language.spec.md#3-7,9.4
---

# Assay Tool Specification: Stage 3 Ambiguity, Completeness & Profile Linter

## Purpose
Audit the linked logical model for drafting ambiguities, dimensional errors, incomplete tables or state machines, unresolved blockers, untested rules, and Domain Profile violations before formal verification.

## Inputs
1. `build/linked-model.md`, `build/symbol-table.md`, and `build/dep-graph.md` from Stage 2.
2. Active `Profile:` file (if declared in frontmatter).

## Expected AI Operations
Execute all checks below against normative blocks (ignoring non-binding prose and `Note:` blocks):
1. **Unresolved Blockers (`Open:`):**
   - If document `status` is `active`: emit `LINT-OPEN-ERR` for every `Open:` block.
   - If document `status` is `draft` or `review`: emit `LINT-OPEN-WARN`.
2. **Modality Hygiene:**
   - Scan `Rule:`, `Invariant:`, `Exception:`, and `Procedure:` text for lowercase modal verbs (`must`, `shall`, `should`, `will`, `cannot`, `may not`). Emit `LINT-MODAL-WARN` with a concrete 1-click uppercase `Fix:`.
   - Flag any overridden `SHOULD` rule that does not cite a `Decision:` block (`LINT-VAGUE-WARN`).
3. **Ambiguity & Vagueness Audit:**
   - Flag unquantified subjective adjectives or timeframes ("reasonable", "timely", "fast", "promptly", "appropriate", "adequate", "as soon as possible", "high availability", "significant") not backed by a `Define:` block or numeric bound.
   - Emit `LINT-VAGUE-ERR` inside `Invariant:` or profile-mandated critical rules; emit `LINT-VAGUE-WARN` elsewhere. Always propose a concrete quantified `Fix:` or conversion to non-binding prose.
4. **Unit & Dimensional Consistency:**
   - Verify all `Define:` `Value:`, `Unit:`, `Range:`, and `Formula:` expressions plus numeric comparisons in `Rule:` and `Table:` blocks.
   - Emit `LINT-UNIT-ERR` whenever incompatible units are compared or combined (e.g., `Business Days` mixed with `calendar days`, `ms` compared to `seconds` without explicit conversion, `kW` mixed with `kWh`).
5. **Decision Table Completeness (`Table:`):**
   - Check input domains across all rows for uncovered gaps (missing boundary cases like `== 99.0%`).
   - Under `Match: unique` (default), check for overlapping conditions across any two rows.
   - Emit `LINT-TABLE-ERR` detailing exact gap ranges or colliding row numbers.
6. **State Machine & Assumption Hygiene (`State:`, `Assumption:`):**
   - Inspect `State:` graphs for unreachable states (no path from `Initial:`) or deadlocks (non-`Terminal:` state with zero outgoing transitions); emit `LINT-VAGUE-ERR`.
   - Flag `Assumption:` blocks past their `Review-By:` date and list all dependent `[#ID]` rules from `build/dep-graph.md` (`LINT-VAGUE-WARN`).
7. **Test Coverage Check:**
   - Flag any `Rule:` or `Invariant:` not listed in at least one `Check:` block's `Verifies:` attribute with `LINT-UNTESTED-WARN` (escalate to `ERROR` if required by the active `Profile:`).
8. **Domain Profile Enforcement:**
   - If a `Profile:` is loaded, verify `Required-Frontmatter`, `Allowed-Entity-Kinds`, and every custom rule under `Lint-Rules:`. Map profile-level failures to `LINT-VAGUE-ERR` / `LINT-OPEN-ERR` / `LINT-UNIT-ERR` as appropriate and cite the governing `[PROFILE-ID]`.

## Strict Prohibitions
- MUST NOT flag stylistic or conversational wording inside unmarked non-binding prose or `Note:` blocks.
- MUST NOT silently edit source files; express all suggested repairs exclusively via the diagnostic `Fix:` field.

## Output Contract
1. Emit `build/lint-report.md` summarizing total counts by severity (`ERROR`, `WARN`), coverage percentage of rules with `Check:` blocks, table completeness matrix, and profile compliance status.
2. Append all `LINT-*` diagnostics to `build/diagnostics.md` in exact Section 9.4 format with `file`, `anchor`, `span`, `Message`, and actionable `Fix`.

## Exit Gate
- **PASS:** Zero Stage 3 `ERROR` entries in `build/diagnostics.md` (`WARN` entries permitted).
- **FAIL:** Halt pipeline and return `build/diagnostics.md` and `build/lint-report.md`.
