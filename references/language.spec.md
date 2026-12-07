---
spec_version: "1.0"
doc_id: NORMA-LANG-SPEC
title: Norma Language & Norma Folio Editor Specification
version: 1.0.0
status: active
---

# Norma Language Specification (v1.0)

## 1. Architecture & Core Invariants

**Norma** is a plain-text specification language for creating and maintaining systems engineering documents, adaptable to other domains through profiles. Classification is optional and its organization- or jurisdiction-specific schemes are supplied by profiles or glossaries, not the language kernel. **Norma Folio** and the **Assay** stages describe the intended authoring and processing contracts.

### 1.1 Five Architectural Invariants
1. **Human-First Plain Text:** Every valid `.norma.md` (or `.md`) file is UTF-8 Markdown readable in any text editor with zero proprietary binary lock-in.
2. **Progressive Formality:** Standard Markdown with zero tags is a valid `draft` document. Formal semantics are added incrementally block-by-block.
3. **Self-Contained Compilation Unit:** Every document declares its own identity, imports, precedence, security ceiling, domain profile, rules, verification oracles, and compilation targets.
4. **Fail-Closed Execution:** Assay stage tools MUST NEVER silently guess missing actors, invent undefined terms, suppress contradictions, or bypass classification boundaries. Ambiguity halts compilation with actionable diagnostics.
5. **Lossless Round-Trip Serialization:** Opening a file in **Norma Folio** (or any compliant word processor) and saving without edits MUST yield a byte-identical file. Editing one block MUST only touch lines belonging to that block.

These are design requirements, not claims that the prototype currently implements every stage or the editor.

### 1.2 Primitive Architecture
Norma separates domain modeling from workspace configuration to remain compact and domain-agnostic:
* **16 Core Semantic Primitives:** Ontology (3), Norms (4), Dynamics (3), Governance & Lineage (5), Verification (1).
* **2 Core Workspace & Build Directives:** `Profile:`, `Target:`. Optional classification profiles define `ClassificationScheme:` as an extension.
* **Non-Binding Context:** Standard Markdown headings, paragraphs, lists, tables, and `Note:` blocks.

---

## 2. Document Envelope (Frontmatter)

A plain Markdown file without frontmatter is an implicit draft for authoring and local preflight. It is not a compilation unit until the required envelope below is added. A file beginning with `---` is interpreted as YAML frontmatter and MUST have a closing `---`; malformed or duplicate YAML keys are errors.

Every compilation unit starts on line 1 with that YAML frontmatter block. Keys serialize in the exact order below. Quote values such as `"1.0"` and `"[@Owner]"` when YAML would otherwise parse them as another type or invalid syntax.

| Key | Type | Required | Semantic Meaning (Assay Toolchain) | Norma Folio Representation |
| :--- | :--- | :--- | :--- | :--- |
| `spec_version` | String | Yes | Governing specification version (e.g., `"1.0"`). | Hidden in body; shown in **File Properties** drawer. |
| `doc_id` | Uppercase Slug | Yes | Globally unique document ID (`[A-Z0-9-]+`). Namespace root for cross-file `[#DOC_ID:ID]` links. | Editable ID badge in top document bar. |
| `title` | String | Yes | Human-readable document title. | Document Title (H0) above content. |
| `version` | SemVer | Yes | Semantic version (`MAJOR.MINOR.PATCH`) used by `link` and semantic diffs. | Version pill in top header bar. |
| `status` | Enum | Yes | `draft`, `review`, `active`, `deprecated`. `active` docs forbid `Open:` blocks and cannot import `draft` docs. | Color-coded status dropdown in header bar. |
| `owner` | `[@Actor]` | Optional | Accountable governance owner for approvals. | Role badge in header bar. |
| `profile` | File Path | Optional | Path to a `Profile:` file governing domain-specific metadata, lint rules, and target defaults. | Subtle profile indicator (e.g., *Legal Contract*, *Systems Architecture*). |
| `classification_scheme` | Path + `#ID` | Optional | Single-scheme shorthand referencing a `ClassificationScheme:` in a profile or glossary. | Shown in **Security Properties**. |
| `classification_schemes` | Namespace-to-reference map | Optional | Multiple independent scheme references; mutually exclusive with `classification_scheme`. | Multiple security properties. |
| `classification` | Level or namespace-to-level map | Optional | Declared ceiling per scheme. A scalar is allowed only with one scheme. | Per-scheme banners. |
| `caveats` | List or namespace-to-list map | Optional | Document-wide handling restrictions per scheme. A list is allowed only with one scheme. | Appended to each scheme's banner. |
| `default_portion` | Level or namespace-to-level map | Optional | Implicit level per scheme; defaults to that scheme's rank `0`. | Per-scheme status. |
| `precedence` | Enum or List | Optional | Cross-file conflict policy: `fail-closed` (default), `local-overrides-import`, `prohibition-wins`, or ordered `[DOC_ID]` priority list. | Shown in **Linked Documents** sidebar. |
| `imports` | List of Paths | Optional | Relative paths or URIs whose symbols (`Define:`, `Actor:`, `Entity:`, `Rule:`, `Invariant:`, `State:`, `Procedure:`, `Table:`) enter scope. | Collapsible **Linked Documents** sidebar panel. |

---

## 3. Identifiers, Inline Tokens & Modality

Inline tokens represent strongly typed references inside prose and normative blocks. They NEVER span across line breaks.
Portion marks and classified spans must have balanced delimiters on the same line. Nested classified spans are permitted and each mark is checked independently.

### 3.1 Block Anchor — `[ID]`
* **Syntax:** `[PREFIX-NN]` or `[PREFIX-NN-SUB]` (Regex: `\[[A-Z][A-Z0-9-]{1,24}\]`).
* **Placement:** Column 0 immediately before a block keyword (`[SLA-01] Rule:`), or at the start of a section heading (`## [SEC-01] Access Control`).
* **Classified headings:** A leading unqualified bracket can be a heading ID or a portion mark. When schemes apply, an unknown single token is rejected as ambiguous; place an explicit mark after an ID, for example `## [SEC-01] [COUNTRY:UNCLASSIFIED] Access Control`.
* **Semantic Meaning:** Immutable, location-independent identity for traceability, cross-references, amendments, tests, and provenance stamping. Moving a block across sections MUST NOT change its `[ID]`.
* **Editor Contract:** Stored as `block_attr` (`id`). Rendered as a monospace pill in the left gutter. Auto-minted on block creation (`doc_id` prefix + next unused integer); deleted IDs are never recycled automatically.

### 3.2 Portion Mark — `[SCHEME:LEVEL]`
* **Syntax:** Immediately follows `[ID]` (or starts a heading/unanchored block): `[NET-04] [COMPANY:CONFIDENTIAL // TRADE-SECRET] [COUNTRY:RESTRICTED] Rule:`. With a single applicable scheme, `[LEVEL]` and `[LEVEL // CAVEAT, ...]` remain valid shorthand. An unqualified level matching multiple schemes is an error.
* **Literal brackets:** Escape a literal opening bracket as `\[`; an even number of preceding backslashes does not escape it.
* **Semantic Meaning:** Assigns a level and caveats in one scheme to the block or section subtree. Inheritance and maxima are evaluated separately for each scheme; ranks from different schemes are never compared.
* **Editor Contract:** Stored as `block_attr` (`classification`, `caveats`). Rendered as a clickable color-coded short mark (e.g., `(R)`, `(CONF)`) next to the gutter `[ID]`.

### 3.3 Term Reference — `[[Term]]`
* **Syntax:** Double square brackets wrapping a canonical term or alias (`[[Monthly Uptime]]`).
* **Semantic Meaning:** Resolves via `link` to exactly one `Define:` block in local or imported scope. Unresolved or ambiguous terms trigger `LINK-UNDEF-ERR`.
* **Editor Contract:** `inline_atom`. Dotted underline or subtle chip; hover reveals canonical definition, unit/formula, classification, and source `doc_id`. Triggered by typing `[[`.

### 3.4 Actor Reference — `[@Actor]`
* **Syntax:** `[@Provider]`, `[@SecurityOfficer]`, `[@TelemetryGateway]`.
* **Semantic Meaning:** Identifies an active legal party, human role, or autonomous software/hardware agent capable of holding obligations or executing steps. Bound to an `Actor:` block.
* **Editor Contract:** `inline_atom`. Distinct role badge with icon; hover lists all rules and procedures assigned to that actor. Triggered by typing `@` inside normative blocks or `[@` anywhere.

### 3.5 Cross-Reference — `[#ID]` or `[#DOC_ID:ID]`
* **Syntax:** `[#SLA-01]` (local) or `[#MSA-2026:PAY-02]` (imported document).
* **Semantic Meaning:** Directed dependency link resolved by `link` to construct the workspace knowledge graph and impact reports.
* **Editor Contract:** `inline_atom`. Clickable pill showing `[ID]` and title preview on hover. Triggered by typing `[#`.

### 3.6 Inline Classified Span — `{SCHEME:LEVEL: text}`
* **Syntax:** `{COUNTRY:RESTRICTED: 18 dB at 100 meters}` or `{COMPANY:CONFIDENTIAL // TRADE-SECRET: amount}`. The unqualified `{LEVEL: text}` form remains valid when it resolves to exactly one scheme.
* **Literal braces:** When a classification scheme applies, an unescaped `{name:` is treated as a classified-span opener and must resolve. Escape a literal opening brace as `\{` to distinguish ordinary brace-colon notation; pairs of backslashes do not escape the brace.
* **Semantic Meaning:** Protects a sensitive parameter inside an otherwise lower-classification block. It contributes to the corresponding scheme's High-Water Mark.
* **Editor Contract:** `inline_classified_span`. Tinted highlight with leading short mark `(R)`; clicking opens level/fallback editor.

### 3.7 Modality Keywords
Carry binding logical force ONLY in **STRICT UPPERCASE** inside `Rule:`, `Invariant:`, `Exception:`, and `Procedure:` blocks:

| Keyword | Logical Force | Assay Enforcement | Norma Folio Rendering |
| :--- | :--- | :--- | :--- |
| `MUST` | Mandatory obligation / requirement | Enforced strictly in `verify` & `emit` | Bold small-caps (primary dark accent) |
| `MUST NOT` | Absolute prohibition | Violation fails `verify` | Bold small-caps (crimson accent) |
| `SHOULD` | Default requirement; override needs rationale | `lint` warns if overridden without `Decision:` | Bold small-caps (amber accent) |
| `MAY` | Explicit permission / optional transition | Modeled as permitted behavior | Bold small-caps (slate accent) |

* **Linter Rule:** Lowercase modal verbs (`must`, `shall`, `should`, `will`, `cannot`) inside `Rule:` or `Invariant:` emit `LINT-MODAL-WARN` with a 1-click upgrade action.

---

## 4. Universal Block Attributes

Any anchored core primitive may include indented (2-space) standardized metadata lines to express applicability, graph topology, and redaction safety without inventing new block types.

### 4.1 Temporal & Scope Applicability
* `When:` — Event, operating mode, or boolean condition activating the block (e.g., `When: [[Operating Mode]] is Degraded`).
* `Scope:` — Jurisdiction, environment, system zone, or subsystem boundary (e.g., `Scope: EEA, Production`).
* `Effective:` — ISO-8601 activation date (`YYYY-MM-DD`).
* `Until:` — ISO-8601 expiration / sunset date (`YYYY-MM-DD`).

### 4.2 Typed Graph Relations
Used by `link` to construct a strongly typed workspace graph (values are comma-separated `[#ID]` or `[#DOC_ID:ID]` references):
* `Refines:` — Decomposes a higher-level requirement, statute, or architecture goal.
* `Depends-On:` — Relies on another rule, entity, or `Assumption:` holding true.
* `Mitigates:` — Counteracts a defined hazard, risk, or failure mode.
* `Satisfies:` — Fulfills an upstream compliance or contractual obligation.
* `Contains:` — Structural parent-child composition.
* `Flows-To:` — Directed data, energy, custody, or payment flow (optional `via` protocol/channel note).
* `Cites:` — Informative or normative citation to an external reference `Entity:`.

### 4.3 Sanitization Fallback
* `Fallback:` — Proposed replacement text for redaction. Its clearance and authorization must be independently verified under every applicable scheme; its presence in a document is not approval.

---

## 5. The 16 Orthogonal Core Primitives

Every primitive or directive block starts at column 0 and ends at the next blank line, next column-0 block marker, or end of file. First-level continuation lines and attributes use 2 spaces; nested list entries add 2 spaces per level. A `Table:` block's indented Markdown table follows its attributes without a blank line.

---

### Layer 1: Ontology (Nouns, Values & Structure)

#### 1. `Define:` — Canonical Term, Value, Unit, or Formula
```markdown
Define: [[Monthly Uptime]]
  The percentage of total minutes in a calendar month during which
  [[Production Services]] respond to health probes within [[Probe Timeout]].
  Aliases: [[Uptime]], [[Monthly Availability]]
  Formula: ((total_minutes - unplanned_downtime) / total_minutes) * 100
  Unit: percent
```
* **Fields:** Required header `[[Term]]` + definition body (or `Value:`/`Formula:`). Optional: `Aliases:`, `Value:`, `Unit:`, `Range:`, `Formula:`, `Fallback:`.
* **Assay Contract:** Exports term and aliases into `symbol-table.md`. Redefining an imported term triggers `LINK-SHADOW-ERR`. `lint` validates dimensional/unit consistency (`LINT-UNIT-ERR`) across formulas and rules (e.g., prevents adding `calendar days` to `Business Days`).
* **Editor Contract:** `block_node(define)`. Styled dictionary card; value/unit/formula shown in a compact metadata strip. Trigger: `/define` or 1-click quick-fix on undefined `[[Term]]`.

#### 2. `Actor:` — Active Agent or Role
```markdown
Actor: [@Provider]
  Kind: legal-entity
  CloudCo AS, operator of the managed telemetry platform.
```
* **Fields:** Required header `[@Actor]` + description. Optional: `Kind:` (`person`, `role`, `legal-entity`, `system`, `regulator`, or profile-defined), `Contact:`, `Fallback:`.
* **Assay Contract:** Registers a valid bearer of obligations (`MUST`), permissions (`MAY`), approvals (`Approve:`), and procedural actions.
* **Editor Contract:** `block_node(actor)`. Compact role card with kind icon. Trigger: `/actor`.

#### 3. `Entity:` — Passive Asset, Component, Data, or External Reference
```markdown
[ENT-01] Entity: Telemetry Ingress Diode
  Kind: component
  Hardware one-way optical link separating OT control zone from IT analytics.
  Contains: [#ENT-02]
  Flows-To: [#ENT-05] (one-way UDP syslog)
```
```markdown
[REF-ISO] Entity: IEC 62443-3-3:2013
  Kind: external-ref
  URI: https://webstore.iec.ch/publication/7033
  Industrial communication networks — System security requirements.
```
* **Fields:** Optional `[ID]` (required if referenced via `[#ID]`), title, `Kind:` (`asset`, `component`, `data`, `interface`, `location`, `external-ref`, or profile-defined), description. Optional: `URI:`, `Owner: [@Actor]`, typed graph relations (`Contains:`, `Flows-To:`, `Cites:`), `Fallback:`.
* **Assay Contract:** Models anything acted upon without turning passive objects into obligation-bearing actors. `link` builds topology and traceability graphs from `Entity:` relations.
* **Editor Contract:** `block_node(entity)`. Clean object card with kind pill and clickable relation chips. Trigger: `/entity`.

---

### Layer 2: Norms (Obligations, Bounds & Remedies)

#### 4. `Rule:` — Binding Normative Requirement
```markdown
[SLA-01] Rule: [@Provider] MUST maintain at least 99.9% [[Monthly Uptime]]
  for all [[Production Services]].
  Scope: Production
  Effective: 2027-01-01
  Refines: [#MSA-2026:SVC-01]
```
* **Fields:** Required `[ID]`, at least one `[@Actor]`, at least one uppercase Modality keyword. Optional: portion mark, universal attributes, indented sub-clauses.
* **Assay Contract:** `parse` halts with `PARSE-ACTOR-ERR` if passive/actorless, or `PARSE-MODAL-ERR` if missing uppercase modality. `lint` checks for unquantified vague terms (`LINT-VAGUE-ERR` / `WARN`) and warns if zero `Check:` blocks verify `[ID]`.
* **Editor Contract:** `block_node(rule)`. Subtle tinted callout with left-gutter `[ID]`, classification pill, and right-margin verification dot (Green/Amber/Red). Trigger: `/rule` or highlight paragraph -> **Promote to Rule**.

#### 5. `Invariant:` — Unconditional Universal Constraint
```markdown
[SEC-01] Invariant: Data classified as [[EU PII]] MUST NOT be persisted
  outside [[EEA Regions]] under any operating mode.
```
* **Fields:** Required `[ID]` and `MUST` or `MUST NOT` modality (explicit `[@Actor]` optional if system-wide).
* **Assay Contract:** Highest-precedence norm. Cannot be targeted by `Exception:` or weakened by `Amend:` (`LINK-INV-OVERRIDE-ERR`). A reproduced violation halts with `VER-INV-ERR`; missing or incomplete independent evidence is `UNKNOWN` and halts with `VER-UNKNOWN-ERR`.
* **Editor Contract:** `block_node(invariant)`. High-contrast bordered card with shield/lock icon in gutter. Trigger: `/invariant`.

#### 6. `Exception:` — Scoped Override to a Rule
```markdown
[SLA-01-E1] Exception:
  Overrides: [#SLA-01]
  When: [[Scheduled Maintenance]] has at least 72 hours prior notice to [@Customer]
  Downtime during the approved window MUST NOT count against [[Monthly Uptime]].
```
* **Fields:** Required `[ID]`, `Overrides: [#TARGET-ID]` (must resolve to a `Rule:`, never an `Invariant:`), explicit triggering condition (`When:` or prose condition), and modified behavior.
* **Assay Contract:** `link` validates target exists and is not an `Invariant:`. `verify` checks exception precedence and flags overlapping conflicting exceptions.
* **Editor Contract:** `block_node(exception)`. Nested/indented card with clickable `"Overrides [#ID]"` chip. Trigger: `/exception`.

#### 7. `On-Violation:` — Mandatory Remedy, Cure, or Failure Fallback
```markdown
[SLA-01-V1] On-Violation: [#SLA-01]
  Cure-Window: 15 [[Business Days]]
  [@Provider] MUST issue a [[Service Credit]] per [#SLA-TBL-01].
  Escalation: If uncured after [[Cure-Window]], [@Customer] MAY execute [#PROC-TERM].
```
* **Fields:** Required `[ID]`, target `[#ID]` (`Rule:` or `Invariant:`), and mandatory consequence / fallback action. Optional: `Cure-Window:`, `Trigger: [#PROCEDURE-ID]`, `Escalation:`.
* **Assay Contract:** Links breach detection to deterministic recovery, penalties, or safe-state transitions. Profiles may require `On-Violation:` on every critical `Rule:`.
* **Editor Contract:** `block_node(on_violation)`. Attached remedy drawer/card visually paired with its target rule. Trigger: `/remedy` or `/on-violation`.

---

### Layer 3: Dynamics (State, Flow & Quantitative Logic)

#### 8. `State:` — Permitted Lifecycle & Transitions
```markdown
[LIFE-01] State: Agreement Lifecycle
  Subject: [#ENT-CONTRACT]
  Initial: Draft
  Terminal: Terminated, Expired
  Transitions:
    - Draft -> Active | On: [#APP-SIGN] | By: [@Provider], [@Customer]
    - Active -> Suspended | On: Uncured payment default > 30 days | By: [@Provider]
    - Suspended -> Active | On: Full balance settled | By: [@Provider]
    - Active -> Terminated | On: [#PROC-TERM] completed | By: [@Provider], [@Customer]
```
* **Fields:** Required `[ID]`, title, `Initial:`, `Transitions:` (`From -> To | On: trigger | By: [@Actor]`). Optional: `Subject:`, `Terminal:`, `Guard:`.
* **Assay Contract:** `lint` checks for unreachable states, deadlocks (non-terminal states with no outgoing transition), and undefined state names. `verify` validates `Rule:` and `Procedure:` transitions against declared edges.
* **Editor Contract:** `block_node(state)`. Renders as a compact interactive state diagram preview in Document Lens with 1-click transition table editing. Trigger: `/state`.

#### 9. `Procedure:` — Ordered Sequential Workflow
```markdown
[PROC-ROT] Procedure: Emergency Key Rotation
  Trigger: Suspected compromise of [#ENT-KEY]
  Timeout: 30 minutes
  1. [@SecOps] MUST isolate [#ENT-GW] from external ingress.
  2. [@SecOps] MUST generate replacement key inside [#ENT-HSM].
  3. [@Gateway] MUST verify new key signature before resuming traffic.
  On-Failure: [@SecOps] MUST keep [#ENT-GW] isolated and page [@IncidentLead].
```
* **Fields:** Required `[ID]`, title, `Trigger:`, numbered sequential steps (`1.`, `2.`, ...) where each step specifies an `[@Actor]` and action. Optional: `Timeout:`, branching (`If ... -> Goto Step N`), `On-Failure:` abort/recovery path.
* **Assay Contract:** Enforces step ordering, actor accountability per step, and explicit failure recovery (`lint` warns if `On-Failure:` is missing on safety/security profiles).
* **Editor Contract:** `block_node(procedure)`. Clean numbered runbook card with trigger header, step actor chips, and red-tinted failure bar. Trigger: `/procedure`.

#### 10. `Table:` — Normative Decision or Mapping Table
```markdown
[SLA-TBL-01] Table: Service Credit Tiers
  Match: first-match
  Inputs: [[Monthly Uptime]]
  Outputs: [[Service Credit]]
  | [[Monthly Uptime]] | [[Service Credit]] |
  | :--- | :--- |
  | >= 99.9% | 0% |
  | >= 99.0% and < 99.9% | 10% |
  | < 99.0% | 25% |
```
* **Fields:** Required `[ID]`, title, `Inputs:`, `Outputs:`, followed immediately by a standard Markdown table. Optional: `Match:` (`unique` [default], `first-match`, `collect-all`).
* **Assay Contract:** Promotes a Markdown table to executable logic. `lint` verifies **completeness** (no uncovered input gaps) and **disjointness** (no overlapping rows under `Match: unique`), halting with `LINT-TABLE-ERR` on defects.
* **Editor Contract:** `block_node(table)`. Standard WYSIWYG table with a top normative header bar showing Inputs/Outputs and green "Complete & Disjoint" badge. Trigger: `/table` or toggle *"Make Normative"* on any Markdown table.

---

### Layer 4: Governance & Lineage (Change, Rationale & Sign-Off)

#### 11. `Amend:` — Non-Destructive Upstream Modification
```markdown
[AMD-01] Amend: [#MSA-2026:PAY-02]
  Operation: replace
  Effective: 2027-01-01
  Rationale: Extended enterprise net-45 payment schedule.
  Content:
    [@Customer] MUST settle undisputed invoices within 45 [[Business Days]].
```
* **Fields:** Required `[ID]`, target `[#DOC_ID:ID]`, `Operation:` (`replace`, `append`, `repeal`), and `Content:` (required for `replace`/`append`). Optional: `Effective:`, `Until:`, `Rationale:`.
* **Assay Contract:** Modifies an imported rule in the active compilation graph without editing the immutable upstream file. Cannot weaken an upstream `Invariant:` (`LINK-INV-OVERRIDE-ERR`).
* **Editor Contract:** `block_node(amend)`. Displays a side-by-side inline diff card showing original upstream text vs. amended text. Trigger: `/amend`.

#### 12. `Decision:` — Binding Architectural, Legal, or Policy Choice
```markdown
[DEC-03] Decision: Enforce hardware data diode for OT telemetry export
  Status: accepted
  Date: 2026-11-15
  Decided-By: [@ChiefArchitect]
  Alternatives-Rejected:
    - Dual stateful firewalls (insufficient assurance against protocol tunneling)
  Rationale: Guarantees physical unidirectionality required by [#SEC-01].
```
* **Fields:** Required `[ID]`, title, `Status:` (`proposed`, `accepted`, `superseded`), `Rationale:`. Optional: `Date:`, `Decided-By: [@Actor]`, `Alternatives-Rejected:`, `Supersedes: [#ID]`.
* **Assay Contract:** Captures rationale and resolves `SHOULD`-deviation warnings when cited. Never alters normative obligations directly; links to affected rules via `Refines:` or `Depends-On:`.
* **Editor Contract:** `block_node(decision)`. Compact ADR/decision card collapsible in clean reading view. Trigger: `/decision`.

#### 13. `Assumption:` — Anchored External Premise
```markdown
[ASM-01] Assumption: Upstream grid power provides dual-feed redundancy
  Owner: [@FacilitiesLead]
  Review-By: 2027-06-01
  If-False: [#SLA-01] uptime commitment drops to 99.5%.
```
* **Fields:** Required `[ID]`, statement. Optional: `Owner: [@Actor]`, `Review-By:`, `If-False:` impact statement.
* **Assay Contract:** Rules link to premises via `Depends-On: [#ASM-01]`. If marked invalidated (or past `Review-By`), `link`/`lint` automatically flags every dependent rule in impact reports.
* **Editor Contract:** `block_node(assumption)`. Amber-accented premise badge with reverse-dependency counter (*"3 rules depend on this"*). Trigger: `/assumption`.

#### 14. `Open:` — Explicit Unresolved Blocker
```markdown
[TBD-04] Open: Confirm exact acoustic threshold for deep-water mode
  Owner: [@SystemsLead]
  Blocks: [#RAD-02]
  Due: 2026-12-20
```
* **Fields:** Required `[ID]`, open question or missing detail. Optional: `Owner: [@Actor]`, `Blocks: [#ID]`, `Due:`.
* **Assay Contract:** Permitted while `status: draft` or `review` (emits `LINT-OPEN-WARN`). Causes a hard compile error (`LINT-OPEN-ERR`) if `status: active`; unstructured placeholders require separate checks.
* **Editor Contract:** `block_node(open)`. Highlighted yellow task card with assignee chip and *"Resolve..."* button. Trigger: `/open` or `/tbd`.

#### 15. `Approve:` — Formal Attestation, Sign-Off, or Declassification
```markdown
[APP-01] Approve: [#RAD-02]
  Action: declassify
  From: RESTRICTED -> UNCLASSIFIED
  Approved-By: [@SecurityOfficer]
  Date: 2026-12-06
  Rationale: Sensor noise floor is publicly disclosed in datasheet v4.
```
* **Fields:** Required `[ID]`, target `[#ID]` (or `Document`), `Action:` (`release`, `sign`, `waive`, `declassify`, `qualify`), `Approved-By: [@Actor]`, `Date:`. Conditional: `From: LEVEL -> LEVEL` (required when `Action: declassify`), `Rationale:`.
* **Assay Contract:** Records a claimed approval. A trusted authority must independently authenticate the approver and verify authorization under each applicable scheme; the text alone cannot authorize release or declassification.
* **Editor Contract:** `block_node(approve)`. Stored in **Approvals & Audit** drawer (with optional signature stamp rendered at document end). Trigger: **Record Approval** button.

---

### Layer 5: Verification

#### 16. `Check:` — Executable Oracle Scenario
```markdown
[SLA-01-T1] Check: Planned maintenance with 96h notice triggers zero credit
  Verifies: [#SLA-01], [#SLA-01-E1], [#SLA-TBL-01]
  Given raw observed uptime before exclusions is 99.7%
  And 0.3% of total monthly minutes are downtime during [[Scheduled Maintenance]] with 96 hours notice
  When monthly billing reconciliation executes
  Then effective [[Monthly Uptime]] is 100.0%
  And [@Provider] owes 0% [[Service Credit]]
```
* **Fields:** Required `[ID]`, scenario title, `Verifies:` (`[#ID]` list), indented `Given` / (`When` optional) / (`And` optional) / `Then` clauses.
* **Assay Contract:** A proposed independent verifier must derive every `Then` assertion from supported semantics. Failure or ambiguity halts with `VER-ORACLE-ERR`; unsupported semantics or missing evidence yields `UNKNOWN` and halts with `VER-UNKNOWN-ERR`.
* **Editor Contract:** `block_node(check)`. Collapsed to a single **"Verified Example ✓"** strip in Document Lens; expandable inline or in Inspector Lens. Trigger: `/check` or AI *"Suggest Edge-Case Check"* action on any rule.

---

### Non-Binding Context (Prose & `Note:`)
* **Plain Markdown:** Headings, paragraphs, lists, tables, and blockquotes without a reserved keyword are **non-binding context**. They provide narrative clarity, participate in classification inheritance, and appear in human-facing exports, but impose no logical obligations during `verify`.
* **`Note:`** — Explicit non-binding rationale attached near a block (`Note: Aligns with EU change-freeze policy.`). Rendered as a toggleable margin comment or soft italic callout.

---

## 6. Optional Classification Profiles

Classification is an optional profile capability. Each organization or jurisdiction supplies its own level names, ordering, caveats, and runtime requirements in a profile or glossary. The bundled schemes are examples, not universal or approved policy.

### 6.1 `ClassificationScheme:` Directive
Defined in a reusable profile or glossary and referenced by `classification_scheme` or the namespace map `classification_schemes`:

```markdown
[NAT-SEC] ClassificationScheme: National Security Classification
  Levels:
    0: UNCLASSIFIED | Mark: (U) | AI-Runtime: any             | Color: green
    1: RESTRICTED   | Mark: (R) | AI-Runtime: air-gapped-only | Color: blue
    2: CONFIDENTIAL | Mark: (C) | AI-Runtime: air-gapped-only | Color: amber
    3: SECRET       | Mark: (S) | AI-Runtime: human-only      | Color: red
  Caveats: [NOFORN, REL-NATO, EYES-ONLY]
```
* **Levels:** Strictly ordered by integer rank `0..N`.
* **`AI-Runtime`:** Declares permitted execution boundary (`any`, `private-tenant`, `air-gapped-only`, `human-only`).
* **`Caveats`:** Non-hierarchical compartments checked by exact set inclusion.
* **Multiple Schemes:** Namespace every scheme on a document, including schemes from different nations, using `[A-Z][A-Z0-9-]*`. A namespace MUST resolve to the same scheme throughout a closure; use distinct namespaces for different schemes. Level names may contain spaces and Unicode, but cannot start with `#` or `@` or contain `[]{}:/|` or a backslash; caveat names additionally cannot contain commas. Matching is case-sensitive. A shared spelling such as `CONFIDENTIAL` does not imply equivalent meaning, rank, or authorization.

### 6.2 Inheritance, High-Water Mark & Stage 0 Gate
1. **Inheritance:** For each scheme independently, unmarked blocks inherit the highest applicable default or enclosing heading mark; an explicit mark cannot lower that inherited level.
2. **Stage 0 (`preflight` — Deterministic / Non-AI):** Scan the complete local closure, including scheme profiles and profile default imports. Files without their own scheme declarations are scanned against all schemes known in the closure. Compute a separate High-Water Mark and caveat union per scheme. Reject unsupported remote references, unknown or ambiguous marks, and malformed metadata. Compare the strongest runtime requirement across all discovered marks with the declared runtime; `human-only` blocks AI use. This check does not attest the actual backend or authorize dispatch.
3. **Ceiling Enforcement (`link`):** Compare each scheme's effective mark and caveats only to that scheme's declared ceiling and caveats. Missing cross-scheme mappings MUST NOT be guessed.
4. **No Silent Downgrade (`link`):** A downgrade is scoped to one scheme and requires authorization under that scheme's policy.

---

## 7. Precedence & Pluggable Domain Profiles

### 7.1 Precedence Resolution (`precedence:`)
When `link` detects conflicting normative rules across imported files, it resolves them strictly by the active document's `precedence` policy:
* `fail-closed` *(default)*: Halts with `LINK-CONFLICT-ERR` until resolved via `Amend:` or `Exception:`.
* `local-overrides-import`: Active document rules supersede imported rules (never overriding an `Invariant:`).
* `prohibition-wins`: `MUST NOT` overrides `MAY` / `MUST` conflicts deterministically.
* `[DOC-A, DOC-B, ...]`: Explicit rank order from highest to lowest authority.

### 7.2 `Profile:` Directive (Zero-Bloat Domain Specialization)
Domain conventions live in reusable plain-text `Profile:` files rather than expanding core syntax:

```markdown
[PROF-ARCH] Profile: Systems Architecture & Requirements
  Required-Frontmatter: [owner, classification]
  Allowed-Entity-Kinds: [system, subsystem, component, data-store, interface, external-ref]
  Default-Imports: [../glossary/iso-si-units.md]
  Lint-Rules:
    - Every [Invariant] MUST be verified by at least one [Check].
    - Every [Rule] referencing an [Entity] of Kind interface MUST declare a numeric latency or throughput bound.
    - Every [Procedure] MUST declare an On-Failure path.
  Default-Targets: [architecture-pdf, c4-diagram, compliance-matrix]
```
* **Editor Impact:** Loading a `Profile:` populates the slash-menu templates, pre-fills Entity `Kind:` dropdowns, and enables domain lint checklists—while using the exact same editor codebase and 16 core primitives.

---

## 8. Compilation Directives (`Target:`) & Provenance

`Target:` instructs Stage 5 (`emit`) what downstream artifacts to build from the verified graph.

```markdown
[OUT-02] Target: External Vendor Brief
  Format: pdf
  Output: dist/vendor-brief-v1.0.pdf
  Audience: external-vendor
  Max-Classification: UNCLASSIFIED
  Allowed-Caveats: []
  Sanitization: redact
  Include: prose, definitions, entities, rules, exceptions, tables
  Exclude: checks, notes, decisions, assumptions
```

### Proposed Sanitization Modes & Audit Requirements
* `Sanitization: fail` *(default)*: Halts with `EMIT-CLEARANCE-ERR` if any included block, inline span, or resolved term exceeds `Max-Classification` or carries a disallowed caveat.
* `Sanitization: redact`: Replaces over-classified blocks or spans with independently authorized, cleared fallback text (or `[REDACTED — LEVEL]`) and records every action in `build/sanitization-log.md`.
* `Sanitization: omit`: Removes over-classified blocks completely and runs a post-omission link check. Halts with `EMIT-DANGLING-ERR` if any surviving text still references an omitted `[#ID]` or `[[Term]]` (preventing metadata leakage).
* **Mandatory Provenance:** Every emitted normative statement MUST cite its upstream `[ID]` in `build/provenance.md` and pass independent fidelity and clearance checks. A citation or AI self-check alone is insufficient; unsupported or unverified output MUST NOT be published.

These are proposed requirements. The full sanitizer, provenance checker, and
trusted authorization workflow are not implemented. The bounded offline
preview records limited provenance but does not establish clearance.

---

## 9. Norma Folio Word Processor Implementation Contract

Any compliant projectional word processor (ProseMirror, TipTap, Lexical, or IDE extension) implements one canonical plain-text serializer over the AST below.

### 9.1 AST-to-Editor Node Registry

| Construct | Editor Node Kind | Inline Tokens Allowed? | Document Lens Presentation |
| :--- | :--- | :--- | :--- |
| Frontmatter | `doc_meta` | No | Top header bar + Properties & Security drawers |
| Headings / Prose | Standard Markdown | Yes | Clean Word-like typography |
| `Define:` / `Actor:` / `Entity:` | `block_node` (ontology) | Yes | Structured vocabulary / role / object cards |
| `Rule:` / `Invariant:` | `block_node` (anchored) | Yes + Modality | Gutter `[ID]` + `(LEVEL)` pill + pass/fail status dot |
| `Exception:` / `On-Violation:` | `block_node` (anchored) | Yes + Modality | Indented child card linked to target `[#ID]` |
| `State:` / `Procedure:` / `Table:` | `block_node` (structured) | Yes | Diagram preview / numbered runbook / WYSIWYG table |
| `Amend:` / `Decision:` / `Assumption:` / `Open:` | `block_node` (governance) | Yes | Diff card / ADR card / premise badge / yellow task card |
| `Approve:` | `block_node` (audit) | Yes | **Approvals & Audit** drawer + optional signature block |
| `Check:` | `block_node` (oracle) | Yes | Collapsible **"Verified Example ✓"** bar |
| `Target:` / `Profile:` / `ClassificationScheme:` | `block_node` (config) | No | Dedicated **Exports**, **Profile**, and **Security** drawers |
| `Note:` | `block_node` (note) | Yes | Toggleable margin bubble or italic callout |
| Unrecognized Markdown / Tags | `raw_block` | Verbatim | Preserved untouched; never stripped or reformatted |

### 9.2 Required View Lenses & Authoring UX
1. **Document Lens (Default):** Clean document experience hiding raw frontmatter, brackets, `Target:` blocks, and YAML noise. Shows top/bottom classification banners, inline hover chips, margin IDs, and green/amber/red status dots.
2. **Inspector Lens:** Document Lens + live right sidebar displaying **Symbol Table**, **Typed Dependency Graph**, **Diagnostics Panel**, and **Oracle Verification Traces**.
3. **Source Lens:** Raw UTF-8 plain text with syntax highlighting and identical inline diagnostics.
4. **"View As Clearance" Toggle:** Toolbar selector letting authors preview any declared `Target:` live—black-bar redacting or hiding over-classified blocks and `{LEVEL: ...}` spans directly inside Document Lens before export.
5. **Silent Scaffolding:** Users insert primitives via `/` commands or toolbar styles; `[ID]` anchors auto-mint silently; typing `[[`, `@`, or `[#` opens fuzzy workspace autocomplete; ceiling violations offer 1-click *Upgrade Ceiling*, *Insert Fallback*, or *Remove Reference*.

### 9.3 Canonical Serialization Rules (Diff-Clean Git Guarantee)
1. **Encoding & Line Endings:** UTF-8 without BOM; LF (`\n`) only.
2. **Indentation:** Two spaces for first-level block attributes, continuations, table rows, and `Check:` clauses; nested entries add two spaces per level.
3. **Spacing:** Exactly one blank line between top-level blocks; zero trailing spaces.
4. **Verbatim Preservation:** Unknown Markdown syntax or third-party blocks serialize byte-for-byte via `raw_block`.
5. **Deterministic Key Ordering:** Frontmatter keys follow Section 2 order; `Target:` keys follow `Format`, `Output`, `Audience`, `Max-Classification`, `Allowed-Caveats`, `Sanitization`, `Include`, `Exclude`.

### 9.4 Diagnostic Interchange Format & Error Code Registry
Stage tools never mutate source files directly. They emit plain-text diagnostics to `build/diagnostics.md`:

```markdown
- [SEVERITY] CODE | file:path.norma.md | anchor:[ID] | span:"exact substring"
  Message: Plain-language explanation of the defect.
  Fix: Optional exact replacement text or structured editor action.
```

| Stage | Standard Error / Warning Codes |
| :--- | :--- |
| **0. `preflight`** | `PRE-RUNTIME-ERR` (AI backend not cleared for file/import classification or `human-only` content) |
| **1. `parse`** | `PARSE-SYNTAX-ERR` (malformed block), `PARSE-ACTOR-ERR` (missing `[@Actor]`), `PARSE-MODAL-ERR` (missing uppercase modality) |
| **2. `link`** | `LINK-UNDEF-ERR` (unresolved symbol/ID), `LINK-SHADOW-ERR` (redefined import), `LINK-CONFLICT-ERR` (unresolved contradiction), `LINK-INV-OVERRIDE-ERR` (attempt to weaken `Invariant:`), `SEC-CEILING-ERR` (High-Water Mark exceeds ceiling/caveats), `SEC-DOWNGRADE-ERR` (unapproved downgrade) |
| **3. `lint`** | `LINT-OPEN-ERR` (`Open:` block in `active` doc), `LINT-VAGUE-ERR`/`WARN` (unquantified subjectivity), `LINT-MODAL-WARN` (lowercase modal verb), `LINT-UNIT-ERR` (unit mismatch), `LINT-TABLE-ERR` (decision table gap/overlap), `LINT-UNTESTED-WARN` (normative block with zero `Check:` coverage) |
| **4. `verify`** | `VER-ORACLE-ERR` (`Check:` failed or ambiguous), `VER-INV-ERR` (reproduced violation), `VER-UNKNOWN-ERR` (missing or unsupported independent evidence) |
| **5. `emit`** | `EMIT-CLEARANCE-ERR` (over-classified content under `Sanitization: fail`), `EMIT-DANGLING-ERR` (broken reference after `Sanitization: omit`), `EMIT-PROV-ERR` (uncited normative emission) |
