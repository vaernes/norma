# Norma

Norma is a plain-text specification language for creating and maintaining
systems engineering documents. It uses readable UTF-8 Markdown to capture
requirements, definitions, actors, interfaces, decisions, and checks with
stable identifiers and references. Domain profiles adapt the same language to
other uses, such as legal agreements and operational policies.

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

This is a syntax illustration: automated evaluation of `Check:` blocks is
not yet implemented. See the [language specification](spec/language.spec.md)
and [examples](examples/) for complete documents.

## Project status

Norma is a **prototype**, not a finished compiler or editor:

- **Norma**: the language specification, profiles, glossaries, and examples
  are available now. Read or edit documents in any text editor.
- **Assay**: the proposed compiler and verification toolchain. Only its local
  Stage 0 preflight policy check is implemented. Parsing, linking, linting,
  verification, and emission are specifications, not runnable stages.
- **Norma Folio**: a proposed projectional editor contract, not an
  implemented application.
- **Agent skill**: optional instructions for an AI assistant; the skill does
  not implement the missing toolchain stages.

**Security limitation:** Preflight checks a *declared* runtime against the
document's classification profiles. A `PASS` does not verify the actual AI
backend or network isolation and does not authorize sending content to an AI
model. This project has no trusted AI host and must not be relied on for
classified handling, legal compliance, or safety guarantees.

## Install

No installation is needed to read or write Norma Markdown. To install and run
preflight, use Python 3.10 or later with pip and virtual environment support;
Git is needed to clone the repository. CI tests Python 3.10 and 3.14. On Debian
or Ubuntu, install `python3-venv` (or the matching `python3.X-venv`) and
`python3-pip` separately if `venv` or pip is unavailable.

Clone the repository:

```bash
git clone https://github.com/vaernes/norma.git
cd norma
```

Create a virtual environment and install the Python dependency:

**Linux / macOS**

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The tool runs from the checkout; there is no installed `norma` command or
standalone application.

## Run preflight

With the virtual environment active and from the repository root:

```bash
# The fictional example's policy permits a declared air-gapped runtime.
NORMA_AI_RUNTIME=air-gapped-only python scripts/preflight.py examples/multi-jurisdiction.norma.md

# The same example rejects a declared public runtime (exit code 1).
NORMA_AI_RUNTIME=any python scripts/preflight.py examples/multi-jurisdiction.norma.md
```

In PowerShell, set the environment variable before each command instead:

```powershell
$env:NORMA_AI_RUNTIME = "air-gapped-only"
python scripts/preflight.py examples/multi-jurisdiction.norma.md
$env:NORMA_AI_RUNTIME = "any"
python scripts/preflight.py examples/multi-jurisdiction.norma.md
```

`NORMA_AI_RUNTIME` accepts `any`, `private-tenant`, `air-gapped-only`, or
`none`; it defaults to `any`. `none` fails the AI runtime policy check.
Preflight follows local imports and profile references, checks classification
marks, and writes `build/preflight-manifest.md` and `build/diagnostics.md` in
the current working directory. Each run overwrites these files; treat them as
potentially sensitive. Remote imports are not supported.

The manifest includes full SHA-256 hashes of the scanned bytes, but a hash
alone does not bind a later AI request to those bytes. See the
[preflight contract](tools/preflight.tool.md) and
[orchestrator contract](tools/orchestrator.md) for the intended trust boundary.

## Classification profiles

Classification is optional and is supplied by a profile or glossary, not
built into the language. Organizations and jurisdictions can define their
own names, levels, caveats, and runtime policies. A document can use multiple
independent schemes; their levels are not ranked against each other.

For example, this frontmatter excerpt declares two fictional national
schemes for a document in `examples/`. Paths are relative to the document:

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
supported. See the [multi-jurisdiction example](examples/multi-jurisdiction.norma.md).

The bundled [classification profiles](profiles/classification.md) are
illustrative, not approved corporate or national policies. Classification
marks are not access controls or encryption.

## Optional: install the VS Code agent skill

The [Norma skill](skill/SKILL.md) contains instructions for a compatible AI
agent. To use it with GitHub Copilot in VS Code, open the Norma checkout as the
workspace and copy the entire `skill/` directory to
`.github/skills/norma/`, with `SKILL.md` directly inside `norma/`. If that
destination does not already exist, on Linux or macOS you can run:

```bash
mkdir -p .github/skills/norma
cp -R skill/. .github/skills/norma/
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path .github/skills | Out-Null
Copy-Item -Recurse .\skill .\.github\skills\norma
```

Start a new Copilot session and use `/norma`, or ask Copilot to use the Norma
skill. Keep the checkout open: the skill refers to the repository's
specification, contracts, and scripts. See the
[VS Code Agent Skills documentation](https://code.visualstudio.com/docs/agent-customization/agent-skills)
for other agents and locations.

## Tests

After installing the requirements, run:

```bash
python -m unittest discover -s tests -v
```

The examples and classification profiles are fictional fixtures, not
verified deployments, approved policies, or legal advice.

## Repository guide

| Path | Contents |
| :--- | :--- |
| [spec/](spec/) | Language specification and Norma Folio contract |
| [docs/](docs/) | Architecture and design rationale |
| [tools/](tools/) | Assay stage and orchestrator contracts |
| [profiles/](profiles/) and [glossary/](glossary/) | Reusable domain and classification definitions |
| [examples/](examples/) | Engineering, multi-jurisdiction, and legal examples |
| [scripts/](scripts/) | Implemented Stage 0 preflight tool |
| [skill/](skill/) | Optional agent skill instructions |
| [tests/](tests/) | Preflight and example conformance tests |
