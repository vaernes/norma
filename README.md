# Norma

Norma is an agent skill for creating and maintaining plain-text specifications,
primarily systems engineering documents. It includes a specification language,
reusable profiles and examples, and a local preflight tool. The language uses
readable UTF-8 Markdown to capture requirements, definitions, actors,
interfaces, decisions, and checks with stable identifiers and references.
Profiles adapt it to other uses, such as legal agreements and operational
policies.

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
below. See the [language specification](references/language.spec.md) and
[examples](assets/examples/) for complete documents.

## Project status

Norma is a **prototype**, not a finished compiler or editor:

- **Norma skill**: instructions, language references, profiles, examples, and
  the local preflight script are bundled in this repository.
- **Norma language**: read or edit its Markdown documents in any text editor.
- **Assay**: the proposed compiler and verification toolchain. Its local Stage 0
  preflight policy check is implemented. A separate offline authoring checker
  supports limited parsing, linking, coverage, and numeric checks; it is not
  an implementation of the complete Assay stages or runner. Emission remains
  a specification.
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
the `Check:` blocks referencing each rule or invariant. Terms, aliases, and
actors resolve in the import scope; `[#ID]` is local and `[#DOC_ID:ID]`
addresses an imported document. Coverage is a reference count, not evidence
that a check passed. Plain Markdown may remain an unenveloped draft.

It does not modify inputs or write build artifacts. Diagnostics and results
printed to the terminal can contain sensitive source details. It is not a
classification or security check, does not run preflight or AI, and does not
authorize sending content to a model.

The exit code is `0` when the supported checks report no errors, failures, or
unknowns; `1` for an error, a failed assertion, or `UNKNOWN`; and `2` for
command-line usage errors. Warnings and a document with no checks do not fail
the command and do not imply verification. The telemetry example returns `1`
because its natural-language scenario and invariant cannot yet be verified.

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
`FAIL` means it disagrees. Other forms and all invariant proofs are `UNKNOWN`,
including scenarios with additional conditions or errors in scope. None of
these results proves that the model describes a real system or constitutes
full Assay verification.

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
| [scripts/](scripts/) | Stage 0 preflight and partial offline checker |
| [requirements.txt](requirements.txt) | Preflight's Python dependency |
| [tests/](tests/) | Preflight and example conformance tests |
