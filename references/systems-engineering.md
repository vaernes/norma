# Systems engineering: SSS and SSDD

Use this guide when authoring or reviewing a system/subsystem specification
(SSS), a system/subsystem design description (SSDD), or related systems
engineering material. These are working conventions, not mandatory section
headings. Preserve an existing or contractually required document structure.

## Standards context

[ISO/IEC/IEEE 12207](https://standards.ieee.org/ieee/12207/11416/) describes
software life cycle processes; it is not itself an SSS or SSDD template.
[ISO/IEC/IEEE 15289](https://standards.ieee.org/ieee/15289/7196/) addresses
life cycle information-item content. Its 2019 edition maps to 12207:2017;
do not assume that mapping applies unchanged to another edition. For broader
systems life cycles, the project may also apply ISO/IEC/IEEE 15288.

The supplied [MIL-STD-498 SSS outline](https://github.com/bradfa/MIL-STD-498/blob/master/SSS.html.md)
and [SSDD outline](https://github.com/bradfa/MIL-STD-498/blob/master/SSDD.html.md)
illustrate qualification planning and traceability between requirements and
design components. They are reference transcriptions, not ISO/IEC 12207
templates; consult the applicable authoritative documents for contractual use.

Confirm the applicable editions, contractual data-item descriptions, tailoring,
and any required outline with the user. If these are unknown, identify the
uncertainty and draft without claiming an exact standards mapping. Use
authorized project sources and applicable standards; do not invent clause
references or claim conformance without an appropriate assessment.

## Establish the baseline

- Confirm the system or subsystem of interest, scope, stakeholders, operating
  environment, document type, and intended audience. Ask what SSS and SSDD
  mean in the project if their meaning or required format is unclear.
- Identify the source baselines, interfaces, constraints, and approval status.
  Preserve existing identifiers and provenance when updating a document.
- Separate supplied facts from assumptions and open questions. Record missing
  information as an `Open:` item in a draft rather than inventing details.
  Apply only classification schemes authorized for the project.

## SSS: requirements

Describe what the system must achieve and the boundaries within which it must
operate. As applicable, cover the system context, operational modes, external
interfaces, functional behavior, performance, environmental constraints,
safety, security, and other quality requirements.

Write each requirement as a uniquely identified, focused, verifiable `Rule:`
or, where appropriate, `Invariant:`. Identify its source, applicability, units,
and acceptance criteria. Record design constraints that are genuine
requirements, but keep implementation choices distinct from the requirements.
For each requirement, identify a suitable verification method, such as test,
analysis, inspection, or demonstration, and the conditions and expected
result. Use `Check:` scenarios where useful; a scenario is a plan, not
evidence that a system passed.

## SSDD: design

Describe how the proposed or selected design addresses the SSS. As applicable,
cover system decomposition, component responsibilities, behavior and modes,
internal and external interfaces, data or control flows, and allocation of
requirements to design elements. Capture significant design decisions,
alternatives and rationale, constraints, risks, and unresolved details.
Distinguish proposed decisions and derived requirements from approved
baselines, and identify how the design will be evaluated against the SSS.

## Traceability and review

Maintain both forward and backward traceability among the available artifacts:

| Source or need | SSS requirement | SSDD allocation | Verification method and criteria | Evidence and status |
| :--- | :--- | :--- | :--- | :--- |
| Source identifier | Requirement identifier | Design element or decision | Planned check or procedure | Not run, result, or evidence reference |

Report missing sources, unallocated requirements, unverified requirements,
and design elements without an identified rationale. If a link is not
applicable, record why instead of inventing one. A design allocation or
reference does not establish that the requirement is satisfied.

For Norma documents:

- Give each document a distinct `doc_id` and keep anchored IDs stable.
  Import referenced documents and use `[#DOC_ID:ID]` for cross-document links.
- Use `Cites:` for a source, `Refines:` for an upstream requirement,
  `Satisfies:` for an intended design allocation, and `Depends-On:` for
  dependencies where appropriate. A `Check:` uses `Verifies:` to identify
  what it addresses. These links express intent, not independent evidence.
-   The offline checker resolves supported references and counts `Check:`
  links. Its optional `--traceability` inventory lists `Cites:`, `Refines:`,
  and `Satisfies:` links across imports, but does not construct a complete
  SSS-to-SSDD matrix or assess its adequacy. Its `UNKNOWN` result is not a test
  result. Review completeness, traceability, and real-world verification
  evidence separately.

## Exercising the skill

The fictional [gateway SSS](../assets/examples/gateway-sss.norma.md) and
[gateway SSDD](../assets/examples/gateway-ssdd.norma.md) connect three system
requirements to design allocations and planned tests. The
[validator SSS](../assets/examples/gateway-validator-sss.norma.md) refines two
gateway requirements, and the [validator SSDD](../assets/examples/gateway-validator-ssdd.norma.md)
allocates those subsystem requirements to components. Some timing details and
all real-world evidence remain open.

Run the offline checker on either SSDD using the installed skill's Python
environment as described in `SKILL.md`. Keep the example files together so
their relative imports resolve. The natural-language checks return `UNKNOWN`
and the checker exits 1; this is expected, not a passed system test. The
repository's example tests additionally check source/refinement links,
bidirectional allocations, and the traceability tables. These are illustrative
drafts, not verified designs or standards-compliant templates.
