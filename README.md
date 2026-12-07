# Norma

Norma is an agent skill for creating and maintaining plain-text systems
engineering documents, especially system/subsystem specifications (SSS) and
system/subsystem design descriptions (SSDD). It includes a specification
language, reusable profiles and examples, and a local preflight tool. The
language uses readable UTF-8 Markdown to capture requirements, definitions,
actors, interfaces, decisions, and checks with stable identifiers and
references. Profiles adapt it to other uses, such as legal agreements and
operational policies.

Norma documents can start as ordinary Markdown and gain structure gradually.
For example:

```markdown
Define: [[Response Limit]]
  Maximum time from receipt of a health probe to a response.
  Value: 250
  Unit: ms

Actor: [@Gateway]
  Kind: system
  Gateway serving health probes.

[REQ-01] Rule: [@Gateway] MUST respond within [[Response Limit]].

[CHECK-01] Check: Response within the limit
  Verifies: [#REQ-01]
  Given [@Gateway] receives a health probe
  When [@Gateway] responds after 200 ms
  Then [#REQ-01] is satisfied
```

This is a syntax illustration: the offline checker does not evaluate this
natural-language `Check:`. It evaluates only the small numeric subset described
below. The [Markdown guide](references/markdown-guide.md) explains Norma's
frontmatter, blocks, references, and traceability fields. See the
[language specification](references/language.spec.md) and
[examples](assets/examples/) for complete documents.

## Systems engineering documents

The [systems engineering guide](references/systems-engineering.md) explains
how to separate SSS requirements from SSDD design and trace requirements to
design and verification. Linked, fictional system and subsystem examples
exercise requirement refinement, component allocation, and planned checks.
The guide discusses ISO/IEC/IEEE 12207 lifecycle processes, ISO/IEC/IEEE 15289
information items, and the supplied MIL-STD-498 outlines. It is a starting
point, not a prescribed ISO template or a claim of standards conformance.

## Project status

Norma is a **prototype**, not a finished compiler or editor:

- **Norma skill**: instructions, language references, profiles, examples, and
  the local preflight script are bundled in this repository.
- **Norma language**: read or edit its Markdown documents in any text editor.
- **Assay**: the proposed compiler and verification toolchain. Its local Stage 0
  preflight policy check is implemented. A separate offline authoring checker
  supports limited parsing, linking, linting, numeric checks, and invariant
  proofs. A bounded local runner can produce stage artifacts and a Markdown
  preview for a very small subset; it does not implement the complete Assay
  stages or trusted host.
- **Norma Folio**: a proposed projectional editor contract, not an
  implemented application.

**Security limitation:** Preflight checks a *declared* runtime against the
document's classification profiles. A `PASS` does not verify the actual AI
backend or network isolation and does not authorize sending content to an AI
model. This project has no trusted AI host and must not be relied on for
classified handling, legal compliance, or safety guarantees.

## Install the skill

The entire repository is the skill: keep `SKILL.md`, `scripts/`, `references/`,
`assets/`, and `requirements.txt` together in a folder named `norma`. For
GitHub Copilot in VS Code, install it for your user account:

**Linux / macOS**

```bash
mkdir -p ~/.copilot/skills
git clone https://github.com/vaernes/norma.git ~/.copilot/skills/norma
```

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Force (Join-Path $HOME ".copilot/skills") | Out-Null
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
git clone https://github.com/vaernes/norma.git $SkillDir
```

For a workspace-only installation, use `.github/skills/norma` inside the
target workspace instead. A nested clone is a separate Git repository; use a
submodule or copy its files without `.git` if the skill should be tracked by
the parent project. For other agents, place the same `norma` folder in their
supported skills directory. Start a new Copilot session and use `/norma`, or
ask the agent to use the Norma skill. See the
[VS Code Agent Skills documentation](https://code.visualstudio.com/docs/agent-customization/agent-skills)
for supported locations.

### Optional: enable the local tools

Reading and authoring Norma Markdown do not require Python. The preflight and
offline checker require Python 3.10 or later, pip, and PyYAML. CI tests Python
3.10 and 3.14.
On Debian or Ubuntu, install `python3-venv` (or the matching `python3.X-venv`)
and `python3-pip` separately if `venv` or pip is unavailable.

For the user-wide installation above, create a virtual environment:

**Linux / macOS**

```bash
python3 -m venv ~/.copilot/skills/norma/.venv
~/.copilot/skills/norma/.venv/bin/python -m pip install -r ~/.copilot/skills/norma/requirements.txt
```

**Windows PowerShell**

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
py -3 -m venv "$SkillDir/.venv"
& "$SkillDir/.venv/Scripts/python.exe" -m pip install -r "$SkillDir/requirements.txt"
```

For a workspace installation, substitute its skill directory in these
commands. The script is in the skill folder and can run from any workspace;
there is no installed `norma` command or standalone application.

## Run preflight

From the workspace where you want the output, use the installed skill's
Python environment and script. These commands use the user-wide installation
and its fictional example:

```bash
SKILL_DIR="$HOME/.copilot/skills/norma"

# The fictional example's policy permits a declared air-gapped runtime.
NORMA_AI_RUNTIME=air-gapped-only "$SKILL_DIR/.venv/bin/python" \
  "$SKILL_DIR/scripts/preflight.py" "$SKILL_DIR/assets/examples/multi-jurisdiction.norma.md"

# The same example rejects a declared public runtime (exit code 1).
NORMA_AI_RUNTIME=any "$SKILL_DIR/.venv/bin/python" \
  "$SKILL_DIR/scripts/preflight.py" "$SKILL_DIR/assets/examples/multi-jurisdiction.norma.md"
```

In PowerShell:

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
$env:NORMA_AI_RUNTIME = "air-gapped-only"
& "$SkillDir/.venv/Scripts/python.exe" "$SkillDir/scripts/preflight.py" "$SkillDir/assets/examples/multi-jurisdiction.norma.md"
$env:NORMA_AI_RUNTIME = "any"
& "$SkillDir/.venv/Scripts/python.exe" "$SkillDir/scripts/preflight.py" "$SkillDir/assets/examples/multi-jurisdiction.norma.md"
```

Replace the example path with your own document. Paths in its imports and
profile references are resolved relative to that document.
`NORMA_AI_RUNTIME` accepts `any`, `private-tenant`, `air-gapped-only`, or
`none`; it defaults to `any`. `none` fails the AI runtime policy check.
Preflight follows local imports and profile references, checks classification
marks, and writes `build/preflight-manifest.md` and `build/diagnostics.md` in
the current working directory. Each run overwrites these files; treat them as
potentially sensitive. Remote imports are not supported.

The manifest includes full SHA-256 hashes of the scanned bytes, but a hash
alone does not bind a later AI request to those bytes. See the
[preflight contract](references/preflight.tool.md) and
[orchestrator contract](references/orchestrator.md) for the intended trust boundary.

## Run the offline checker

From any workspace, run the checker with the installed skill's Python
environment. For example, on Linux or macOS:

```bash
SKILL_DIR="$HOME/.copilot/skills/norma"
"$SKILL_DIR/.venv/bin/python" "$SKILL_DIR/scripts/check.py" \
  "$SKILL_DIR/assets/examples/telem-gw-01.norma.md"
```

In PowerShell:

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
& "$SkillDir/.venv/Scripts/python.exe" "$SkillDir/scripts/check.py" `
  "$SkillDir/assets/examples/telem-gw-01.norma.md"
```

The checker reads local imports, profiles, and profile default imports. It
reports supported structural errors, unresolved or ambiguous references, and
the `Check:` blocks referencing each rule or invariant. It also reports
unresolved `Open:` blocks according to document status and warns about
lowercase modality in normative blocks. Terms, aliases, and actors resolve in
the import scope; `[#ID]` is local and `[#DOC_ID:ID]` addresses an imported
document. Coverage is a reference count, not evidence that a check passed.
Plain Markdown may remain an unenveloped draft.

It does not modify inputs or write build artifacts. Diagnostics and results
printed to the terminal can contain sensitive source details. It is not a
classification or security check, does not run preflight or AI, and does not
authorize sending content to a model.

The exit code is `0` when the supported checks report no errors, failures,
violated invariants, or unknowns; `1` otherwise; and `2` for command-line
usage errors. Warnings and a document with no checks do not fail the command
and do not imply verification. The telemetry example returns `1` because its
natural-language scenario and invariant cannot yet be verified.

For machine-readable output, pass `--format json`:

```bash
"$SKILL_DIR/.venv/bin/python" "$SKILL_DIR/scripts/check.py" --format json \
  "$SKILL_DIR/assets/examples/cloud-sla-01.norma.md"
```

The JSON object uses `schema_version: 1` and contains `entry`, `failed`,
`diagnostics`, `coverage`, and `verification`. Paths are relative to the
current working directory. Diagnostics contain `severity`, `code`, `file`,
`line`, `anchor`, `span`, `message`, and `fix`; `line` and `anchor` can be
null, and `fix` can be empty. Coverage entries contain `file`, `line`,
`doc_id`, `anchor`, `kind`, and a `checks` list of the same location fields.
Verification entries contain those location fields plus `status` and
`detail`. `doc_id` and `anchor` can be null for drafts or invalid blocks.
Check statuses are `PASS`, `FAIL`, or `UNKNOWN`; invariant statuses are
`PROVED`, `VIOLATED`, or `UNKNOWN`.
Input-reading failures also produce this JSON shape, with a diagnostic and
empty coverage and verification lists. Command-line usage errors are
reported by argparse as text on stderr.

JSON mode uses the same exit codes as text mode. In CI, redirect stdout if a
report file is needed, and protect it as potentially sensitive. A false
`failed` value indicates only that this checker's supported subset found no
failure or unknown; it is not proof of the document.

### Supported numeric verification

The independent evaluator accepts this deliberately restricted form:

```markdown
Actor: [@Gateway]
  Kind: system

Define: [[Load]]
  Input load.
  Unit: percent

[REQ-01] Rule: [@Gateway] MUST [[Load]] <= 10

[CHECK-01] Check: Load bound
  Verifies: [#REQ-01]
  Given [[Load]] = 5
  Then [#REQ-01] is satisfied
```

The rule must be on one line and use `<`, `<=`, `==`, `!=`, `>=`, or `>`
with a signed decimal literal. The scenario has exactly one `Verifies:`,
one `Given`, and one `Then`, in that order. The `Then` may say `is satisfied`
or `is violated`. Numbers are compared exactly as decimals and assumed to
use the term's unit, if specified; the checker does not convert or validate
units. The term must not have a fixed `Value:`,
`Range:`, `Formula:`, or other attributes besides `Unit:` and `Aliases:`.
The visible entry and check scopes may contain only one rule and no
invariants, exceptions, amendments, states, procedures, or tables.

`PASS` means only that this bounded comparison agrees with the scenario;
`FAIL` means it disagrees.

The checker can also evaluate one-input, one-output numeric tables using
dedicated table-only scenarios, such as the checks alongside the service-credit
table in [cloud-sla-01.norma.md](assets/examples/cloud-sla-01.norma.md):

```markdown
[SLA-TBL-T1] Check: Target uptime receives no credit
  Verifies: [#SLA-TBL-01]
  Given [[Monthly Uptime]] = 99.9%
  Then [[Service Credit]] = 0%
```

The table must have exactly two columns headed by its `Inputs:` and `Outputs:`
term references. Each condition is a decimal comparison (`<`, `<=`, `==`,
`>=`, or `>`), optionally combined with `and`; each output is a decimal.
The scenario must contain exactly one table reference, one `Given` input,
and one `Then` output. Plain numbers are assumed to use their terms' units.
For `%`, the corresponding term must declare `Unit: percent`, and every
value in that column must use `%`; units are not converted.

`Match: first-match` uses the first matching row. `Match: unique` (the default)
returns `UNKNOWN` if any supported rows overlap, including at a shared
inclusive boundary. A missing match, unsupported row or attribute, unsupported
unit, or amendment in scope also produces `UNKNOWN`. Input formulas are not
evaluated: the `Given` value is an assumption. The input term may have
`Unit:`, `Aliases:`, and `Formula:` attributes; the output term may have
`Unit:` and `Aliases:`. Other attributes, including fixed values and ranges,
are unsupported. This evaluates the specified input only; it does not
establish that the table is complete for all inputs.

Other scenarios are `UNKNOWN`, including checks with additional conditions
or errors in scope. A table-only `PASS` does not pass other rules or
invariants. None of these results proves that the model describes a real
system or constitutes full Assay verification.

### Supported numeric invariant proofs

The checker can prove or refute a single invariant over an explicit closed
decimal range:

```markdown
Define: [[Load]]
  Input load.
  Range: [0, 100]
  Unit: percent

[INV-01] Invariant: [[Load]] MUST <= 100
```

`Range: [minimum, maximum]` is an inclusive model assumption. The invariant
must be on one line and use `<`, `<=`, `==`, `!=`, `>=`, or `>` with a
decimal literal in the same unit. The model supports one document, one
definition, and one invariant; imports, profiles, precedence, other norms,
additional definition attributes, and applicability qualifiers are
unsupported. `PROVED` means the comparison holds for every decimal in the
declared range. `VIOLATED` includes an independently reproduced
counterexample; unsupported or empty models are `UNKNOWN`. The proof is
relative to the stated range, not a proof about a real system.

## Run the bounded offline pipeline

The local [Assay runner](scripts/assay.py) exercises a restricted deterministic
subset of preflight, parsing, linking, linting, verification, and Markdown
preview. It does not invoke AI and is **not** the complete Assay orchestrator.
For example, from a workspace on Linux or macOS:

```bash
SKILL_DIR="$HOME/.copilot/skills/norma"
OUTPUT_PARENT="$(mktemp -d)"
"$SKILL_DIR/.venv/bin/python" "$SKILL_DIR/scripts/assay.py" \
  "$SKILL_DIR/assets/examples/offline-numeric.norma.md" \
  --output-dir "$OUTPUT_PARENT/run"
```

In PowerShell:

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
$OutputParent = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $OutputParent | Out-Null
& "$SkillDir/.venv/Scripts/python.exe" "$SkillDir/scripts/assay.py" `
  "$SkillDir/assets/examples/offline-numeric.norma.md" `
  --output-dir (Join-Path $OutputParent "run")
```

`--output-dir` must name a **new** directory with an existing parent; existing
files are never overwritten. On POSIX, the resolved parent and its ancestors
must be owned by the current user or root and not writable by other users,
except for a sticky directory such as `/tmp`. The runner creates private
directories with owner-only permissions on POSIX; on other systems protect the
output directory using appropriate permissions. Writing the preview requires
a filesystem supporting hard links. Artifacts are written under the output
directory's `build/` and the preview under `dist/`. Treat both as potentially
sensitive. Use
`--through preflight|parse|link|lint|verify|emit` to stop after a stage;
the default is `emit`.

Parsing requires the compilation envelope. Linking and later stages currently
support **one document with one single-line numeric rule or invariant**; imports,
profiles, classification schemes, precedence, tables, exceptions, amendments,
states, and procedures are unsupported. A rule needs at least one supported
`Check:`; an invariant must be proved over the closed range described above.
The emitter accepts one anchored `Target:` with `Format: md`, an `Output:`
under `dist/`, optional `Sanitization: fail`, and either `Include: rules` or
`Include: invariants` matching the source. Other target options fail closed.
Unsupported constructs, failed checks, violated invariants, and unknown
verification stop the pipeline.

The preview preserves the numeric statement and records source and
output hashes, but it is **not cleared for distribution**. There is no
classification sanitizer, trusted AI host, independent clearance, or real-world
proof. Use only data you are permitted to process locally: the absence of
classification marks does not prove a document is unclassified. A preflight
`PASS` does not authorize an AI request.

## Classification profiles

Classification is optional and is supplied by a profile or glossary, not
built into the language. Organizations and jurisdictions can define their
own names, levels, caveats, and runtime policies. A document can use multiple
independent schemes; their levels are not ranked against each other.

For example, this frontmatter excerpt declares two fictional national
schemes for a document in `assets/examples/`. Paths are relative to the document:

```yaml
classification_schemes:
  NATION-A: ../profiles/classification.md#NATION-A
  NATION-B: ../profiles/classification.md#NATION-B
classification:
  NATION-A: CONTROLLED
  NATION-B: RESTRICTED
default_portion:
  NATION-A: OPEN
  NATION-B: UNCLASSIFIED
```

Use qualified marks such as `[NATION-A:CONTROLLED] [NATION-B:RESTRICTED]`
on a block, or `{NATION-B:RESTRICTED: text}` for an inline span. The
single-scheme `classification_scheme` field and unqualified marks are also
supported. See the [multi-jurisdiction example](assets/examples/multi-jurisdiction.norma.md).

The bundled [classification profiles](assets/profiles/classification.md) are
illustrative, not approved corporate or national policies. Classification
marks are not access controls or encryption.

## Upgrading from the old layout

The former `skill/SKILL.md` is now [SKILL.md](SKILL.md). The language
specification and `tools/` contracts moved to [references/](references/);
examples, profiles, glossaries, and policy files moved under [assets/](assets/).
Update external scripts, links, and document imports that used the old paths.
Bundled examples retain their relative profile and glossary imports.

## Tests

After installing the requirements, run from the skill directory:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

In PowerShell, run:

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The examples and classification profiles are fictional fixtures, not
verified deployments, approved policies, or legal advice.

## Repository guide

| Path | Contents |
| :--- | :--- |
| [SKILL.md](SKILL.md) | Skill entry point and workflows |
| [references/](references/) | Language, architecture, and Assay stage contracts |
| [assets/](assets/) | Profiles, glossaries, policies, and example documents |
| [scripts/](scripts/) | Stage 0 preflight, partial checker, and bounded offline runner |
| [requirements.txt](requirements.txt) | Preflight's Python dependency |
| [tests/](tests/) | Preflight and example conformance tests |
