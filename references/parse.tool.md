---
spec_version: "1.0"
tool_id: assay.parse
stage: 1
executor: ai
mode: fail-closed
governs: references/language.spec.md#2-5
---

# Assay Tool Specification: Stage 1 Semantic Parser

## Purpose
Transform each raw Norma document listed in `build/preflight-manifest.md` into a canonical, unambiguous structured representation (`*.parsed.md`) while separating non-binding prose from formal primitives.

## Inputs
1. `build/preflight-manifest.md` (must show Stage 0 `PASS`).
2. `references/language.spec.md` (v1.0).
3. All source files listed in the manifest closure.

## Expected AI Operations
For each file in the manifest:
1. **Envelope Extraction:** For compilation, require and validate frontmatter keys (`spec_version`, `doc_id`, `title`, `version`, `status`) and optional governance/security keys (`owner`, `profile`, `classification_scheme` or `classification_schemes`, `classification`, `caveats`, `default_portion`, `precedence`, `imports`). An unenveloped Markdown draft is valid for authoring but must receive an envelope before compilation. Emit `PARSE-SYNTAX-ERR` on missing required fields or invalid enums.
2. **Block Classification:** Segment the document into top-level blocks matching either:
   - One of the **16 core primitives** (`Define:`, `Actor:`, `Entity:`, `Rule:`, `Invariant:`, `Exception:`, `On-Violation:`, `State:`, `Procedure:`, `Table:`, `Amend:`, `Decision:`, `Assumption:`, `Open:`, `Approve:`, `Check:`),
   - A core workspace directive (`Profile:`, `Target:`) or an optional profile directive such as `ClassificationScheme:`,
   - Explicit non-binding `Note:` blocks, or
   - Non-binding Markdown prose / headings / unrecognized syntax (preserved verbatim as `raw_block`).
3. **Anchor & Inheritance Resolution:**
   - Extract `[ID]` anchors and verify format `\[[A-Z][A-Z0-9-]{1,24}\]`.
   - Compute effective portion marks independently per scheme using `MAX(default_portion, enclosing heading mark, explicit block mark)` and the corresponding caveat union.
4. **Inline Token Extraction:** Extract every `[[Term]]`, `[@Actor]`, `[#ID]` / `[#DOC_ID:ID]`, inline `{SCHEME:LEVEL: ...}` span (including optional `Fallback:`), and uppercase Modality keyword (`MUST`, `MUST NOT`, `SHOULD`, `MAY`).
5. **Structural Validation (Fail-Closed):**
   - Every `Rule:` MUST have a `[ID]`, at least one explicit `[@Actor]`, and at least one uppercase Modality keyword. Missing actor emits `PARSE-ACTOR-ERR`; missing uppercase modality emits `PARSE-MODAL-ERR`.
   - Every `Invariant:` MUST have a `[ID]` and `MUST` or `MUST NOT` modality.
   - Every `Exception:` MUST declare `Overrides: [#ID]`.
   - Every `On-Violation:` MUST target an anchored `[#ID]`.
   - Every `Procedure:` MUST have a `Trigger:` and numbered steps with an `[@Actor]` per step.
   - Every `Table:` MUST declare `Inputs:`, `Outputs:`, and a valid indented Markdown table body before the block's first blank line.
   - Every `Check:` MUST declare `Verifies:` and `Given` / `Then` clauses.
   - Every `Approve:` with `Action: declassify` MUST declare `From: LEVEL -> LEVEL`, `Approved-By:`, and `Date:`.
   - Every `Target:` MUST declare `Format:` and `Output:`.
6. **Universal Attribute Extraction:** Parse indented applicability (`When:`, `Scope:`, `Effective:`, `Until:`), typed graph relations (`Refines:`, `Depends-On:`, `Mitigates:`, `Satisfies:`, `Contains:`, `Flows-To:`, `Cites:`), and `Fallback:` lines.

## Strict Prohibitions
- MUST NOT infer an implicit actor for passive-voice rules (e.g., "Logs MUST be retained" fails with `PARSE-ACTOR-ERR`).
- MUST NOT silently uppercase lowercase modal verbs (`must`, `shall`, `should`).
- MUST NOT drop or rewrite unrecognized Markdown blocks; emit them intact as `raw_block`.

## Output Contract
1. Emit `build/parsed/<doc_id>.parsed.md` for each file containing normalized YAML/Markdown sections: `Envelope`, `Prose-Index`, `Ontology`, `Norms`, `Dynamics`, `Governance`, `Checks`, `Directives`, and `Raw-Blocks`, with every block stamped with its `[ID]`, effective classification, extracted tokens, and source line range.
2. Append any `PARSE-SYNTAX-ERR`, `PARSE-ACTOR-ERR`, or `PARSE-MODAL-ERR` diagnostics to `build/diagnostics.md` in Section 9.4 format.

## Exit Gate
- **PASS:** Zero Stage 1 `ERROR` entries appended to `build/diagnostics.md`.
- **FAIL:** Halt pipeline and return `build/diagnostics.md` to the author/editor.
