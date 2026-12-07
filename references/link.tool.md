---
spec_version: "1.0"
tool_id: assay.link
stage: 2
executor: ai
mode: fail-closed
governs: references/language.spec.md#3-7
---

# Assay Tool Specification: Stage 2 Semantic Linker & Security Lattice Checker

## Purpose
Resolve all symbols, cross-references, typed graph edges, amendments, precedence rules, and security classification ceilings across the parsed workspace into one unified logical model.

## Inputs
1. All `build/parsed/*.parsed.md` files from Stage 1.
2. Active `ClassificationScheme:` and `Profile:` files (if declared).

## Expected AI Operations
1. **Symbol Table Construction:**
   - Register every `Define:` (canonical term + `Aliases:`), `Actor:`, `Entity:`, and anchored `[ID]` across all parsed units.
   - Verify `[ID]` uniqueness within each `doc_id`.
   - Reject redefining or aliasing an already-imported `Define:` term (`LINK-SHADOW-ERR`).
   - Reject any `status: active` document importing a `status: draft` document (`LINK-CONFLICT-ERR`).
2. **Reference Resolution:**
   - Resolve every `[[Term]]`, `[@Actor]`, and `[#ID]` / `[#DOC_ID:ID]` to exactly one active definition. Emit `LINK-UNDEF-ERR` on unresolved or ambiguous targets.
3. **Typed Knowledge Graph Assembly:**
   - Build directed edges for `Refines:`, `Depends-On:`, `Mitigates:`, `Satisfies:`, `Contains:`, `Flows-To:`, `Cites:`, `Overrides:`, `Verifies:`, and `Amend:`.
   - Verify `Exception:` `Overrides:` targets a `Rule:` and NEVER an `Invariant:` (`LINK-INV-OVERRIDE-ERR`).
4. **Amendments & Precedence Resolution:**
   - Apply `Amend:` operations (`replace`, `append`, `repeal`) to imported targets in memory while preserving original upstream `[ID]` lineage. Reject any `Amend:` that weakens or repeals an `Invariant:` (`LINK-INV-OVERRIDE-ERR`).
   - Compare all active normative blocks for cross-file contradictions (conflicting deadlines, mutually exclusive obligations, incompatible thresholds).
   - Resolve conflicts strictly according to frontmatter `precedence:`:
     - `fail-closed` (default): Emit `LINK-CONFLICT-ERR` citing both `[ID]`s.
     - `local-overrides-import`: Local `Rule:` supersedes imported `Rule:` (log resolution).
     - `prohibition-wins`: `MUST NOT` supersedes conflicting `MUST` / `MAY` (log resolution).
     - `[DOC-A, DOC-B, ...]`: Higher-ranked document wins (log resolution).
     - Regardless of policy, an `Invariant:` conflict NEVER resolves by weakening the invariant (`LINK-INV-OVERRIDE-ERR`).
5. **Security Lattice & Ceiling Verification:**
   - For each document and each independent scheme, compute `Effective-HWM = MAX(local marks, inline spans, referenced imported symbols)` within that scheme and union its caveats. Never compare ranks from different schemes.
   - Emit `SEC-CEILING-ERR` if a scheme's `Effective-HWM` exceeds its frontmatter `classification` ceiling or introduces a caveat missing from that scheme's frontmatter `caveats`.
   - Detect downgrades per scheme and require independently authenticated, policy-authorized approval. A matching `Approve:` block is a claim, not sufficient authorization. Emit `SEC-DOWNGRADE-ERR` when authorization is missing or unverifiable.

## Strict Prohibitions
- MUST NOT invent missing definitions or resolve ambiguous symbols by guessing.
- MUST NOT silently resolve conflicts when `precedence: fail-closed`.
- MUST NOT permit any `Exception:`, `Amend:`, or `precedence:` rule to weaken an `Invariant:`.

## Output Contract
1. Emit `build/symbol-table.md`: Canonical table of every `[[Term]]` (with aliases, unit/formula, classification), `[@Actor]`, `Entity:`, and `[ID]`, listing defining file and all consumers.
2. Emit `build/dep-graph.md`: Complete typed edge list (`Source -> Relation -> Target`) plus reverse-dependency index for `Assumption:` and `Rule:` impact analysis.
3. Emit `build/linked-model.md`: Fully resolved, post-amendment effective rule set per document with computed High-Water Marks and precedence resolution logs.
4. Append any `LINK-UNDEF-ERR`, `LINK-SHADOW-ERR`, `LINK-CONFLICT-ERR`, `LINK-INV-OVERRIDE-ERR`, `SEC-CEILING-ERR`, or `SEC-DOWNGRADE-ERR` entries to `build/diagnostics.md`.

## Exit Gate
- **PASS:** Zero Stage 2 `ERROR` entries in `build/diagnostics.md`.
- **FAIL:** Halt pipeline and return `build/diagnostics.md`.
