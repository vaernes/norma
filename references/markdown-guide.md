# Norma Markdown guide

Norma adds conventions to UTF-8 Markdown; it does not require a proprietary
file format. Headings, paragraphs, lists, and ordinary Markdown tables remain
available for non-binding context. Norma's identifiers, blocks, and
references carry the additional specification meaning described below.

The [gateway design example](../assets/examples/gateway-ssdd.norma.md) uses
these conventions. A normal Markdown viewer can display the source, but it
does not automatically resolve Norma references or validate their meaning.
For the complete rules, see the [language specification](language.spec.md).

## Document frontmatter

A `.norma.md` or `.md` file may begin with YAML frontmatter. For example, the
gateway design imports its system and subsystem specifications:

```yaml
---
spec_version: "1.0"
doc_id: EX-GW-SSDD
title: Fictional Gateway System Design Description
version: 0.1.0
status: draft
imports:
  - gateway-sss.norma.md
  - gateway-validator-sss.norma.md
---
```

| Key | Purpose |
| :--- | :--- |
| `spec_version` | Norma language version; quote it as a string. |
| `doc_id` | Unique document namespace, using uppercase letters, digits, and hyphens. |
| `title` | Human-readable document title. |
| `version` | Document version in `MAJOR.MINOR.PATCH` form. |
| `status` | `draft`, `review`, `active`, or `deprecated`. |
| `imports` | Optional list of referenced documents, relative to this file. |

The first five keys are required for a compilation unit. Plain Markdown
without frontmatter is an implicit draft for authoring and preflight, but is
not a compilation unit. The local tools support local imports, not remote
imports. Profiles, classification, ownership, and precedence are optional
frontmatter fields; see the [document envelope](language.spec.md#2-document-envelope-frontmatter).

## Blocks and indentation

A Norma block starts at the left margin with a keyword and, when required, an
anchor. Its description and attributes are indented by two spaces:

```markdown
[DES-VALIDATOR] Entity: Message validator
  Kind: component
  Passes valid sensor messages to the forwarding queue.
  Flows-To: [#DES-QUEUE]
  Satisfies: [#EX-GW-SSS:REQ-01], [#EX-GW-SSS:REQ-02]
```

Here `[DES-VALIDATOR]` identifies the block, `Entity:` identifies its type,
and the indented lines describe it and its relationships. This is an excerpt:
the referenced queue and imported requirements are defined in the linked
gateway examples.

Use one blank line between top-level blocks. A blank line ends a block;
nested lists use two additional spaces per level. Anchors start with an
uppercase letter and contain 2-25 uppercase letters, digits, or hyphens.
Keep them unique within the document and stable when blocks move. An
`Entity:` needs an anchor when it is referenced; blocks such as `Rule:`,
`Decision:`, `Open:`, and `Check:` require one.

The canonical format uses UTF-8 without a BOM, LF line endings, two-space
indentation, and no trailing spaces. Details are in the
[serialization rules](language.spec.md#93-canonical-serialization-rules-diff-clean-git-guarantee).

## Identifiers and references

| Syntax | Meaning |
| :--- | :--- |
| `[REQ-01] Rule:` | Anchor identifying a block in its document. |
| `[#REQ-01]` | Reference to an anchor in the current document. |
| `[#EX-GW-SSS:REQ-01]` | Reference to an anchor in the named document. |
| `[[Valid Sensor Message]]` | Reference to a term defined by `Define:`. |
| `[@Gateway]` | Reference to an actor declared by `Actor:`. |

For cross-document references, the part before `:` is the target's `doc_id`,
not its filename. Import the document into scope; a Markdown link to a file
does not import it. Term and actor references can resolve in local or imported
scope. Tokens must remain on one line. Escape a literal opening bracket as
`\[` when it would otherwise be interpreted as a Norma token.

These are Norma references, not ordinary Markdown links. The offline checker
reports unresolved or ambiguous supported references; it does not make them
clickable in an ordinary Markdown viewer.

## Relationship and applicability fields

Indented attributes make traceability explicit. Their references use the
syntax above, with multiple targets separated by commas.

| Field | Intended relationship |
| :--- | :--- |
| `Contains:` | A parent contains the referenced elements. |
| `Flows-To:` | Data, control, or another flow goes to the referenced element. |
| `Satisfies:` | A design or other element claims an allocation to an upstream obligation. |
| `Refines:` | A requirement refines an upstream requirement or goal. |
| `Depends-On:` | The block depends on another block or assumption. |
| `Cites:` | The block cites an external-reference entity. |
| `Mitigates:` | The block addresses a referenced hazard or risk. |
| `Verifies:` | A `Check:` identifies the blocks it addresses. |

Other fields such as `When:`, `Scope:`, `Effective:`, and `Until:` describe
applicability. Fields such as `Kind:`, `Status:`, and `Rationale:` describe
the particular block. A relationship is a declared link, not proof that a
requirement is satisfied.

## Requirements and checks

The [gateway specification](../assets/examples/gateway-sss.norma.md) defines
the actor, terms, interfaces, and sources used by this excerpt:

```markdown
[REQ-01] Rule: [@Gateway] MUST deliver each [[Valid Sensor Message]] to [#IF-01]
  within 500 ms after completely receiving it.
  When: [#MODE-01] is Active
  Cites: [#SOURCE-01]

[CHK-01] Check: Delivery at the limit
  Verifies: [#REQ-01]
  Given [@Gateway] is Active and completely receives the bytes 20 and 235
  When [#IF-01] receives the complete message 500 ms later
  Then [#REQ-01] is satisfied
```

`Rule:` requires an anchor, an actor, and an uppercase modality: `MUST`,
`MUST NOT`, `SHOULD`, or `MAY`. Modalities have formal force in normative
blocks, not in ordinary prose or `Note:` blocks. A `Check:` describes a
scenario and links it with `Verifies:`; it is not itself evidence that a
real system was tested.

## Block types

| Purpose | Keywords |
| :--- | :--- |
| Terms, actors, and elements | `Define:`, `Actor:`, `Entity:` |
| Obligations and remedies | `Rule:`, `Invariant:`, `Exception:`, `On-Violation:` |
| States, workflows, and decision tables | `State:`, `Procedure:`, `Table:` |
| Changes and governance | `Amend:`, `Decision:`, `Assumption:`, `Open:`, `Approve:` |
| Verification scenarios | `Check:` |

`Note:` is non-binding context. `Profile:` and `Target:` are directives;
`ClassificationScheme:` is an optional profile extension. An `Open:` records
unresolved work: it produces a warning in a draft or review document and an
error in an active document. An active document cannot import a draft.
See the [primitive definitions](language.spec.md#5-the-16-orthogonal-core-primitives)
for each block's fields and restrictions.

## Ordinary tables versus `Table:`

The traceability table in the gateway design is an ordinary Markdown table.
It presents references for readers, but it is not a Norma decision table.
For a structured decision table, use an anchored `Table:` block and keep its
indented rows contiguous with its attributes, as in this
[service-credit example](../assets/examples/cloud-sla-01.norma.md):

```markdown
[SLA-TBL-01] Table: Monthly Service Credit Tiers
  Match: first-match
  Inputs: [[Monthly Uptime]]
  Outputs: [[Service Credit]]
  | [[Monthly Uptime]] | [[Service Credit]] |
  | :--- | :--- |
  | >= 99.9% | 0% |
  | >= 99.0% and < 99.9% | 10% |
  | < 99.0% | 25% |
```

The offline checker evaluates only a restricted numeric table subset, not
every valid `Table:`. See the [supported numeric verification](../README.md#supported-numeric-verification)
for its precise limits.

## Optional classification

Classification is supplied by a project-specific scheme, not built into
every document. A portion mark such as `[NATION-A:CONTROLLED]` can follow a
block anchor; an inline span can use `{NATION-A:CONTROLLED: text}`. Both
depend on declared schemes. The
[multi-jurisdiction example](../assets/examples/multi-jurisdiction.norma.md)
uses fictional schemes, not approved policy. Marks are not access controls,
and a preflight `PASS` does not authorize an AI request.

## Checking a document

The [offline checker](../README.md#run-the-offline-checker) supports limited
parsing, reference resolution, `Check:` coverage, and bounded numeric
verification. It does not implement every language contract or construct a
complete design traceability matrix. The gateway's natural-language scenarios
produce `UNKNOWN`, not a passed system test. The complete Assay pipeline and
complete Norma Folio editor remain proposed. An experimental local block
editor supports lossless single-block edits and save-as, but does not implement
the full editor contract or classification clearance.
