---
name: norma
description: Author and review systems engineering specifications and designs, especially SSS and SSDD in an ISO/IEC 12207 lifecycle context. Use for Norma .norma.md files, requirements traceability, local Assay tools, and the proposed Assay and Norma Folio contracts. Profiles also support contracts and policies.
license: Apache-2.0
compatibility: "Local preflight, the offline checker, and the bounded runner require Python 3.10 or later and PyYAML; authoring uses plain Markdown."
---

# Norma

Help author and maintain plain-text Norma specifications, primarily
system/subsystem specifications (SSS) and system/subsystem design descriptions
(SSDD). Profiles adapt the language to other domains.
The only complete executable Assay stage is the local Stage 0 preflight
check. A separate offline checker implements limited authoring diagnostics,
reference linking, coverage, and a bounded numeric verification subset. A
local runner supports a narrower end-to-end Markdown preview. The full Assay stages, trusted runner, emission, and complete Norma Folio
editor remain proposed contracts. A local experimental editor provides block
and source editing with save-as; it is not a classification check.

## Resources

Resolve these links from the directory containing this `SKILL.md`, not from
the user's workspace. Read only the resources needed for the task:

- [Language specification](references/language.spec.md): syntax, diagnostics,
  serialization, and the proposed editor contract.
- [Markdown guide](references/markdown-guide.md): frontmatter, blocks, inline
  references, traceability fields, and examples.
- [Systems engineering guide](references/systems-engineering.md): SSS and SSDD
  authoring, traceability, standards context, and linked examples.
- [Profiles](assets/profiles/) and [glossaries](assets/glossary/): reusable
  domain and illustrative classification definitions.
- [Examples](assets/examples/): fictional documents illustrating the language.
- [Preflight script](scripts/preflight.py), its
  [contract](references/preflight.tool.md), and
  [Python requirements](requirements.txt).
- [Offline checker](scripts/check.py); see its usage and limits below.
- [Bounded offline runner](scripts/assay.py) and its
  [example](assets/examples/offline-numeric.norma.md).
- [Folio source model](scripts/folio.py): experimental lossless single-block
  edits and exclusive save-as; not an editor UI or a classification check.
- [Experimental local Folio editor](scripts/folio_server.py): run as
  `python -m scripts.folio_server <source> --save-as <new-file>` from the skill
  directory. The printed URL contains an access token; do not share it.
- [Orchestrator](references/orchestrator.md) and proposed
  [parse](references/parse.tool.md), [link](references/link.tool.md),
  [lint](references/lint.tool.md), [verify](references/verify.tool.md), and
  [emit](references/emit.tool.md) contracts.
- [Architecture rationale](references/architecture-overview.md).

Imports and profile paths inside a Norma document resolve relative to that
document. When copying bundled examples or profiles, preserve their related
asset directories or update those paths.

## Author or review a document

1. Establish the document's purpose, domain, and desired output. Consult the
   language specification and any applicable profile; use an organization's
   own classification scheme when required, not the fictional examples.
   For systems engineering, especially SSS or SSDD work, follow the
   [systems engineering guide](references/systems-engineering.md).
2. Keep narrative context as Markdown. Promote obligations to anchored
   `Rule:`, `Invariant:`, `Exception:`, or `On-Violation:` blocks; use
   `State:`, `Procedure:`, `Table:`, and governance blocks where appropriate.
3. Use explicit actors, stable identifiers, references, and uppercase
   modality. Add concrete `Check:` scenarios for critical rules and
   invariants. Add profiles and targets where relevant.
4. Follow the language's canonical serialization rules. Report ambiguity,
   unresolved references, unit mismatches, missing checks, or possible
   classification issues rather than silently inventing or changing facts.
   Do not lint ordinary prose or `Note:` blocks as formal obligations.
5. Treat any review as an assistant's assessment, not an implemented parser,
   full Assay stage, proof, clearance check, or completed compilation. If the
   offline checker was run, report its diagnostics and limited results accurately.

## Run local tools

For the commands below, set `SKILL_DIR` to the absolute path of the directory
containing this file. The examples use a `.venv` in that directory; an
equivalent Python 3.10+ environment with the [requirements](requirements.txt)
installed also works. If Python or a dependency is missing, report it rather
than claiming the tool ran. Authoring Markdown does not require Python.

## Run the offline checker

Use the installed skill's Python environment, for example on Linux or macOS:

```bash
"$SKILL_DIR/.venv/bin/python" "$SKILL_DIR/scripts/check.py" path/to/document.norma.md
```

Use an equivalent command on other platforms. The checker reads local files
and prints diagnostics and traceability without writing build artifacts.
Pass `--format json` for machine-readable diagnostics, coverage, and results.
Pass `--traceability` to inventory `Cites:`, `Refines:`, and `Satisfies:`
references across imports; links are not evidence of satisfaction or completeness.
Report `UNKNOWN` or `FAIL` rather than claiming verification; either causes exit
code 1, as do structural or linking errors and `VIOLATED` invariants. A `PASS`
or `PROVED` applies only to its bounded numeric model, not to the document or
a real system. Supported models include independent numeric rules with optional
bounded mode assumptions, a one-input,
one-output numeric table, and independent numeric invariants over explicit
closed `Range: [minimum, maximum]`. A table-only result does not verify other
rules or invariants; unsupported conditions, ambiguous matches, and unsupported
proofs are `UNKNOWN`.

## Run local preflight

Run [preflight](scripts/preflight.py) locally when requested or needed. It
checks a declared runtime against classification policy, not the Python
installation. Select the runtime declaration supplied by the user, or use the
tool's `any` default. The script writes and overwrites
`build/preflight-manifest.md` and `build/diagnostics.md` in the current
working directory; preserve existing outputs if necessary.

For example, from the user's workspace on Linux or macOS:

```bash
NORMA_AI_RUNTIME=any "$SKILL_DIR/.venv/bin/python" \
  "$SKILL_DIR/scripts/preflight.py" path/to/document.norma.md
```

Use an equivalent Python environment and command on other platforms. Report
execution errors instead of claiming the check ran. Check the exit status,
manifest verdict, and diagnostics.

## Run the bounded offline pipeline

For the supported subset, use a **new** output directory under a private parent:

```bash
OUTPUT_PARENT="$(mktemp -d)"
"$SKILL_DIR/.venv/bin/python" "$SKILL_DIR/scripts/assay.py" \
  path/to/document.norma.md --output-dir "$OUTPUT_PARENT/run"
```

Use `--through preflight|parse|link|lint|verify|emit` to stop early. Later
stages support independent numeric rules across local imports, each with a
distinct resolved term, unique anchor, and supported `Check:` blocks,
independent numeric invariants proved over closed ranges, or independent
numeric tables with distinct input and output terms and no formulas. Rules and
invariants may be combined only if each norm has a distinct numeric definition
and condition terms are distinct from numeric terms, with no extra definitions.
Tables cannot be
combined with other norms. Every rule or table needs a check and every check
must pass; table checks do not prove completeness.
Supported rule conditions require an identical assumed mode in the scenario;
`When: [[Mode]] is Active` requires `Given [[Mode]] is Active`, followed by
`And [[Value]] = 5`. They do not evaluate state machines or establish real
system state. Explicit units on numeric bounds and scenario inputs must match
the term's declared unit; no unit conversion or dimensional validation occurs.
Profiles, classification schemes, and other complex constructs stop the pipeline. The
emitter supports one Markdown `Target:` with `Include: rules`,
`Include: invariants`, or `Include: tables` matching the source and a simple
`dist/` filename. A combined rule/invariant model requires
`Include: rules, invariants`.
Artifacts under the new output directory may contain sensitive details. The
output is a local preview, not an authorized or cleared publication. The
preview includes referenced term definitions, but omits other document context;
consult the source. The runner cannot determine whether an unmarked document
is classified.

## Security and verification limits

- Classification is optional and schemes are independent. Never downgrade
  content without authorization under every applicable scheme.
- A preflight `PASS` compares a declared runtime with policy; it does not
  verify the backend or authorize sending content to an AI model. This skill
  has no trusted AI host. Do not process classified content based on a
  preflight `PASS`.
- The offline checker is not a classification check and its terminal output
  can contain sensitive source details. It does not authorize AI use.
- Do not claim that proposed stages ran or that AI-only checks are proofs.
  Verification and emission require the independent checks and trusted
  boundary described by their contracts.
- Do not silently modify source documents or weaken an `Invariant:` through
  an exception, amendment, or precedence rule.
