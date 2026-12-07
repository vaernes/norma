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

## Names

**Norma** is Latin for a carpenter's square, a tool for checking that lines
and angles are true, and is the root of *normative*: relating to binding rules,
laws, and standards. The name joins engineering precision with legal authority:
plain-text specifications that read like human prose while holding constraints,
references, and classification boundaries to account.

The companion names extend the same idea:

- **Assay**, the proposed compiler toolchain, is named for an analytical test
  that determines composition and purity.
- **Norma Folio**, the proposed word processor, pairs the rigor of a ruled
  standard with the familiar feel of a written document.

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
- **Norma Folio**: an experimental local block editor and source snapshot
  primitive, not the complete proposed projectional editor.

**Security limitation:** Preflight checks a *declared* runtime against the
document's classification profiles. A `PASS` does not verify the actual AI
backend or network isolation and does not authorize sending content to an AI
model. This project has no trusted AI host and must not be relied on for
classified handling, legal compliance, or safety guarantees.

The experimental [Folio source model](scripts/folio.py) opens UTF-8 bytes and
returns a new snapshot when one recognized block is replaced. It preserves the
block's prefix and final line ending, rejects edits that alter other blocks or
their interpretation, and exposes local structural diagnostics. It can save a
new copy exclusively without overwriting an existing file; on POSIX the copy is
owner-only. Saving requires a filesystem with hard-link support and a suitably
protected output parent. On other systems, protect the output with appropriate
permissions. The model does not resolve imports, evaluate classification,
verify requirements, or provide an editor UI. Its diagnostics are not a
security or compliance check.

## Try the experimental Folio editor

From the repository root, with the Python requirements installed:

```bash
python3 -m scripts.folio_server path/to/document.norma.md --save-as path/to/new-copy.norma.md
```

Open the complete URL printed by the command on the same machine; stop the
server with Ctrl+C. The token in that URL grants access to the document: do
not share it. The editor binds to loopback and offers block editing and a
source view for complete document editing. It reports local structural
diagnostics and saves only to the new file specified at startup. Existing files
are never overwritten. Apply or revert edits before switching views or saving.
The source view preserves consistent LF or CRLF line endings; files with mixed
or CR-only endings are read-only there. Imports, classification,
verification, redaction, and the full proposed Folio lenses are not implemented.
Do not rely on this prototype for classified content or clearance. Protect the
source and output; see the save-as constraints above.

## Install the skill

Norma follows the [Agent Skills](https://agentskills.io) format. The entire
repository is the skill: keep `SKILL.md`, `scripts/`, `references/`, `assets/`,
and `requirements.txt` together in a folder named `norma`.

Choose a location supported by your agent. Workspace paths are relative to the
root of the workspace where you want to use the skill.

| Agent | User-wide | Workspace |
| :--- | :--- | :--- |
| [GitHub Copilot in VS Code](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference#_skill-locations) | `~/.copilot/skills/norma` | `.github/skills/norma` |
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/norma` | `.agents/skills/norma` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `~/.gemini/skills/norma` | `.gemini/skills/norma` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/norma` | `.claude/skills/norma` |
| [Cursor](https://cursor.com/docs/context/skills) | `~/.cursor/skills/norma` | `.cursor/skills/norma` |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/skills.md) | `~/.hermes/skills/norma` | `.hermes/skills/norma` |

Codex and Gemini CLI can share one copy in `~/.agents/skills/norma` or
`.agents/skills/norma`. Hermes requires project skills to be trusted before
loading them; see its documentation for that step and external skill directories.
For another Agent Skills client, use its supported skill directory.

Clone into your chosen location. These examples use the user-wide Copilot
location; replace it with the path from the table for another agent or scope.
The destination must not already exist.

**Linux / macOS**

```bash
SKILL_DIR="$HOME/.copilot/skills/norma"
mkdir -p "$(dirname "$SKILL_DIR")"
git clone https://github.com/vaernes/norma.git "$SKILL_DIR"
```

**Windows PowerShell**

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $SkillDir) | Out-Null
git clone https://github.com/vaernes/norma.git $SkillDir
```

For a workspace installation, run from the workspace root and use an absolute
destination, for example `"$PWD/.github/skills/norma"` or
`(Join-Path (Get-Location).Path ".github/skills/norma")` in PowerShell. A nested
clone is a separate Git repository; use a submodule or copy its files without
`.git` if the skill should be tracked by the parent project.

Start a new agent session and ask it to use the Norma skill. In VS Code, you
can also select `/norma` in chat. The commands below use the user-wide Copilot
path; replace each `SKILL_DIR` or `$SkillDir` assignment with your chosen
installation path if different.

### Optional: enable the local tools

Reading and authoring Norma Markdown do not require Python. To run preflight,
the offline checker, or the bounded runner, use Python 3.10 or later with
`venv`, pip, and PyYAML. CI tests Python 3.10 and 3.14. Installing the
requirements needs access to a Python package source.

Check the Python version, then create a virtual environment in the skill
directory and install its requirements. If the reported version is older
than 3.10, use a newer interpreter in both commands. Do not continue if a
command fails.

**Linux / macOS**

```bash
SKILL_DIR="$HOME/.copilot/skills/norma"
python3 --version
python3 -m venv "$SKILL_DIR/.venv"
"$SKILL_DIR/.venv/bin/python" -m pip install -r "$SKILL_DIR/requirements.txt"
"$SKILL_DIR/.venv/bin/python" -c 'import sys, yaml; print(sys.version); print(yaml.__version__)'
```

**Windows PowerShell**

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
py -3 --version
py -3 -m venv "$SkillDir/.venv"
& "$SkillDir/.venv/Scripts/python.exe" -m pip install -r "$SkillDir/requirements.txt"
& "$SkillDir/.venv/Scripts/python.exe" -c 'import sys, yaml; print(sys.version); print(yaml.__version__)'
```

On Debian or Ubuntu, install `python3-venv` (or the matching `python3.X-venv`)
and `python3-pip` separately if `venv` or pip is unavailable. The final
command confirms that the environment can import PyYAML; see the preflight
example below to exercise the tool itself. The scripts can run from any
workspace; there is no installed `norma` command or standalone application.

## Run preflight

Preflight is a local classification-policy check, not a Python installation
check. For a smoke test, run the installed script against its fictional example
from an empty scratch workspace, using the Python environment set up above.

**Before running:** each invocation writes and overwrites
`build/preflight-manifest.md` and `build/diagnostics.md` in the current
working directory. Preserve any existing files first and protect the output as
potentially sensitive. The second example overwrites the first run's output.

```bash
SKILL_DIR="$HOME/.copilot/skills/norma"

# The fictional example permits this declaration (exit code 0).
NORMA_AI_RUNTIME=air-gapped-only "$SKILL_DIR/.venv/bin/python" \
  "$SKILL_DIR/scripts/preflight.py" "$SKILL_DIR/assets/examples/multi-jurisdiction.norma.md"

# It rejects the less restrictive declaration (exit code 1).
NORMA_AI_RUNTIME=any "$SKILL_DIR/.venv/bin/python" \
  "$SKILL_DIR/scripts/preflight.py" "$SKILL_DIR/assets/examples/multi-jurisdiction.norma.md"
```

In PowerShell:

```powershell
$SkillDir = Join-Path $HOME ".copilot/skills/norma"
$PreviousRuntime = $env:NORMA_AI_RUNTIME
try {
    $env:NORMA_AI_RUNTIME = "air-gapped-only"
    & "$SkillDir/.venv/Scripts/python.exe" "$SkillDir/scripts/preflight.py" "$SkillDir/assets/examples/multi-jurisdiction.norma.md"
    $LASTEXITCODE  # 0
    $env:NORMA_AI_RUNTIME = "any"
    & "$SkillDir/.venv/Scripts/python.exe" "$SkillDir/scripts/preflight.py" "$SkillDir/assets/examples/multi-jurisdiction.norma.md"
    $LASTEXITCODE  # 1
} finally {
    $env:NORMA_AI_RUNTIME = $PreviousRuntime
}
```

Replace the example path with your own document. Paths in its imports and
profile references are resolved relative to that document.
`NORMA_AI_RUNTIME` accepts `any`, `private-tenant`, `air-gapped-only`, or
`none`; it defaults to `any`. `none` fails the AI runtime policy check.
Preflight follows local imports and profile references, checks classification
marks, and does not support remote imports. Inspect the exit status, manifest
verdict, and diagnostics. Declaring `air-gapped-only` in the example does not
establish that the machine is air-gapped or authorize AI use.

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

Pass `--traceability` to inventory `Cites:`, `Refines:`, and `Satisfies:`
references across the local import closure. Text output lists each relation;
JSON output adds a `relations` array containing the source, field line, relation
name, original reference, resolution status, and resolved target when present.
Invalid relation lists produce `LINK-RELATION-ERR`; unresolved or ambiguous
references also fail linking. The inventory records references, not whether
they are appropriate, complete, or evidence of satisfaction. On an input
error the opt-in JSON `relations` array is empty.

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

The numeric statement must be on one line and use `<`, `<=`, `==`, `!=`, `>=`, or `>`
with a signed decimal literal. The scenario has exactly one `Verifies:`,
one `Given`, and one `Then`, in that order. The `Then` may say `is satisfied`
or `is violated`. Numbers are compared exactly as decimals and, when unlabelled,
assumed to use the term's unit if specified. A rule bound, `Given`, or numeric
`And` may include a simple unit label, such as `500 ms` or `10%`; it must match the
term's `Unit:` exactly (`%` requires `percent`). A missing or mismatched
declaration yields `UNKNOWN`. The checker does not convert units or validate
dimensions. The term must not have a fixed `Value:`,
`Range:`, `Formula:`, or other attributes besides `Unit:` and `Aliases:`;
attributes must be nonempty and not repeated.
The visible entry and check scopes cannot contain exceptions, amendments,
states, procedures, or tables. Independent numeric invariants may be combined
with rules under the restrictions described below. A single rule may use imports.
Multiple rules may use local imports but not profiles or precedence: every
rule must use this numeric form, each must refer to a distinct resolved term
(including aliases), and no other semantic block types may be present.
This is syntactic isolation, not proof that the real-world quantities are
independent. A rule may also have exactly one condition of this form:

```markdown
Define: [[Operating Mode]]
  Assumed operating mode.

[REQ-01] Rule: [@Gateway] MUST [[Load]] <= 10
  When: [[Operating Mode]] is Active

[CHECK-01] Check: Load bound in Active mode
  Verifies: [#REQ-01]
  Given [[Operating Mode]] is Active
  And [[Load]] = 5
  Then [#REQ-01] is satisfied
```

The condition and `Given` must resolve to the same defined term and use the
same simple mode value; the numeric term must be distinct from all condition
terms. The mode definition may have only `Aliases:` attributes. An absent,
different, or unsupported condition yields `UNKNOWN`, not a result for an
inactive rule. The mode is an assumed symbolic fact; the checker does not
evaluate a state machine or establish that a real system is in that mode.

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

The checker can prove or refute independent invariants over explicit closed
decimal ranges:

```markdown
Define: [[Load]]
  Input load.
  Range: [0, 100]
  Unit: percent

[INV-01] Invariant: [[Load]] MUST <= 100
```

`Range: [minimum, maximum]` is an inclusive model assumption. The invariant
must be on one line and use `<`, `<=`, `==`, `!=`, `>=`, or `>` with a
decimal literal in the same unit. The bound may use an explicit unit under the
same matching rules as numeric scenarios. Each invariant must resolve to a distinct
definition, with no extra definitions, across local imports. Multiple
invariants must all use the supported model. Profiles, precedence, other norms
(except the isolated numeric rules described below),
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

Parsing requires the compilation envelope. Linking and later stages support
**independent numeric rules, independent single-line numeric invariants, or
independent numeric tables across local imports**. Rules and invariants may be
combined only when every rule and invariant uses its own distinct definition.
Supported rule conditions may share mode definitions, but mode terms must be
distinct from every numeric term; extra definitions are unsupported. Tables cannot be
combined with rules or invariants. Norm anchors
must be unique across the closure; each imported document also needs the
compilation envelope. Profiles, classification schemes, precedence,
exceptions, amendments, states, and procedures are unsupported. Targets are
allowed only in the entry document. Each rule must use a distinct resolved term
and have at least one supported `Check:`; every check must pass. A table also
needs a supported check; passing checks do not establish table completeness.
When using multiple tables, all input and output terms must resolve to
distinct definitions with only `Unit:` or `Aliases:` attributes; formulas
are unsupported in that case.
An invariant must be proved over the closed range described above. A numeric
rule may use the bounded `When:` condition described above. The verification
trace associates each rule or table with its checks.
The [offline table example](assets/examples/offline-table.norma.md) exercises
three service-credit scenarios. The [offline mixed example](assets/examples/offline-mixed.norma.md)
combines conditional timing checks with an independent range proof.
The emitter accepts one anchored `Target:` with `Format: md`, an `Output:`
under `dist/`, optional `Sanitization: fail`, and `Include: rules`,
`Include: invariants`, `Include: rules, invariants`, or `Include: tables`
matching the source. Other target options fail closed.
Unsupported constructs, failed checks, violated invariants, and unknown
verification stop the pipeline.

The preview preserves the numeric statement and supported condition, or
includes the table source, along with referenced term definitions (including
any declared unit). It omits other document context; consult the source. It
records hashes of every source snapshot and the output and is **not cleared for
distribution**. There is no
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

## License

Norma is licensed under the [Apache License 2.0](LICENSE).
