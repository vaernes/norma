---
name: norma
description: Author and maintain Norma specifications, systems engineering documents, contracts, and policies. Use for .norma.md files, local Assay preflight, or the proposed Assay and Norma Folio contracts.
compatibility: "Local preflight and the offline checker require Python 3.10 or later and PyYAML; authoring uses plain Markdown."
---

# Norma

Help author and maintain plain-text Norma specifications. Systems engineering
is the primary use case; profiles adapt the language to other domains.
The only complete executable Assay stage is the local Stage 0 preflight
check. A separate offline checker implements limited authoring diagnostics,
reference linking, coverage, and a bounded numeric verification subset. The
full Assay stages, runner, emission, and Norma Folio remain proposed contracts.

## Resources

Resolve these links from the directory containing this `SKILL.md`, not from
the user's workspace. Read only the resources needed for the task:

- [Language specification](references/language.spec.md): syntax, diagnostics,
  serialization, and the proposed editor contract.
- [Profiles](assets/profiles/) and [glossaries](assets/glossary/): reusable
  domain and illustrative classification definitions.
- [Examples](assets/examples/): fictional documents illustrating the language.
- [Preflight script](scripts/preflight.py), its
  [contract](references/preflight.tool.md), and
  [Python requirements](requirements.txt).
- [Offline checker](scripts/check.py); see its usage and limits below.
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

## Run the offline checker

Use the installed skill's Python environment, for example on Linux or macOS:

```bash
"$SKILL_DIR/.venv/bin/python" "$SKILL_DIR/scripts/check.py" path/to/document.norma.md
```

Use an equivalent command on other platforms. The checker reads local files
and prints diagnostics and traceability without writing build artifacts.
Report `UNKNOWN` or `FAIL` rather than claiming verification; either causes exit
code 1, as do structural or linking errors. A `PASS` applies only to the
bounded numeric model, not to the document or a real system. That model
supports one one-line `[@Actor] MUST [[Term]] <comparison> decimal` rule and
a single `Given`/`Then` scenario; qualifiers and invariant proofs are
`UNKNOWN`.

## Run local preflight

Run [preflight](scripts/preflight.py) locally when requested or needed. It
needs Python 3.10+ with the [requirements](requirements.txt) installed.
Set `SKILL_DIR` to the installed directory containing this file; select the
runtime declaration supplied by the user, or use the tool's `any` default.
For example, from the user's workspace on Linux or macOS:

```bash
NORMA_AI_RUNTIME=any "$SKILL_DIR/.venv/bin/python" \
  "$SKILL_DIR/scripts/preflight.py" path/to/document.norma.md
```

Use an equivalent Python environment and command on other platforms. Report
missing dependencies or execution errors instead of claiming the check ran.
The script writes and overwrites `build/preflight-manifest.md` and
`build/diagnostics.md` in the current working directory; preserve existing
outputs if necessary. Check the exit status, manifest verdict, and diagnostics.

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
