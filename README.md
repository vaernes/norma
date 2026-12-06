# Norma (v1.0)

**Norma** is a plain-text specification language focused on systems engineering and adaptable to other domains through profiles. Optional classification profiles define organization- or jurisdiction-specific schemes, including multiple independent schemes on one document. Norma is paired with **Assay** and the **Norma Folio** editor contract.

Write system architectures and engineering requirements as UTF-8 Markdown (`.norma.md`), with profiles for other domains.

**Status:** This repository is a language and toolchain prototype. Only the local Stage 0 policy check is implemented; Stages 1–5, a trusted AI host, and Norma Folio are contracts, not implementations. Do not rely on this prototype for classified handling, legal compliance, or safety guarantees.

## Naming Architecture

- **Norma** — The plain-text language and repository standard (`.norma.md` / `.md`).
- **Assay** — The proposed Stage 0–5 compiler and verification toolchain (`tools/`).
- **Norma Folio** — The human-friendly multi-lens word processor contract (`spec/language.spec.md#9`).

## Repository Layout

```text
norma/
├── README.md
├── .gitignore
├── requirements.txt
├── .github/workflows/test.yml    # Regression tests on Python 3.10 and 3.14
├── docs/
│   └── architecture-overview.md  # Design rationale, 16-primitive kernel & Norma Folio lenses
├── spec/
│   └── language.spec.md          # Authoritative unabridged Norma v1.0 & Norma Folio Spec
├── tools/
│   ├── orchestrator.md           # Assay Stage 0 -> Stage 5 pipeline orchestrator
│   ├── preflight.tool.md         # Stage 0: Deterministic local security preflight gate (Non-AI)
│   ├── parse.tool.md             # Stage 1: Semantic parser contract
│   ├── link.tool.md              # Stage 2: Semantic linker & security lattice checker
│   ├── lint.tool.md              # Stage 3: Ambiguity, completeness & profile linter
│   ├── verify.tool.md            # Stage 4: Oracle verifier & invariant prover
│   └── emit.tool.md              # Stage 5: Target compiler, sanitizer & provenance auditor
├── skill/
│   └── SKILL.md                  # Portable AI Agent Skill definition for Norma & Assay
├── policy/
│   └── classification.md         # Compatibility reference for the former profile location
├── profiles/
│   ├── classification.md         # Optional illustrative classification schemes
│   ├── systems-architecture.md   # Domain Profile: Systems Architecture & Requirements
│   └── legal-contract.md         # Domain Profile: Legal Contracts & SLAs
├── glossary/
│   ├── iso-si-units.md           # Shared SI units and engineering terms
│   └── common-terms.md           # Shared commercial and SLA terms
├── examples/
│   ├── telem-gw-01.norma.md      # Illustrative National-Restricted engineering spec
│   ├── cloud-sla-01.norma.md     # Illustrative Corporate-Confidential legal SLA
│   └── multi-jurisdiction.norma.md # Engineering example with two independent schemes
├── scripts/
│   └── preflight.py              # Python Stage 0 deterministic preflight runner
└── tests/
    ├── test_preflight.py         # Policy, closure, and snapshot regression tests
    └── test_conformance.py       # Published grammar and example checks
```

## Quick Start: Push to a Private GitHub Repo

```bash
cd norma
git init -b main
git add .
git commit -m "chore: initialize Norma v1.0 specification, Assay toolchain, and skill"
gh repo create norma --private --source=. --remote=origin --push
```

## Running Assay Stage 0 Preflight Locally

Stage 0 runs locally without an LLM and checks a **declared** runtime against classification profiles. A `PASS` does not verify the actual backend, attest network isolation, or authorize sending content to an AI model. No trusted host is provided yet.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

# Policy check should PASS for a declared air-gapped runtime.
# This does not establish that the actual runtime is air-gapped.
NORMA_AI_RUNTIME=air-gapped-only python3 scripts/preflight.py examples/telem-gw-01.norma.md

# Should FAIL CLOSED (public 'any' runtime blocked from reading RESTRICTED content)
NORMA_AI_RUNTIME=any python3 scripts/preflight.py examples/telem-gw-01.norma.md
```

For multiple schemes, declare a namespace for each profile scheme and use
qualified marks. Levels and caveats are never compared across schemes:

```yaml
classification_schemes:
  COMPANY: ../profiles/classification.md#CORP-SEC
  COUNTRY: ../profiles/classification.md#NAT-SEC
classification:
  COMPANY: INTERNAL
  COUNTRY: RESTRICTED
default_portion:
  COMPANY: PUBLIC
  COUNTRY: UNCLASSIFIED
```

Use `[COMPANY:INTERNAL] [COUNTRY:RESTRICTED]` on a block or
`{COUNTRY:RESTRICTED: text}` for an inline span. The existing single-scheme
`classification_scheme` and unqualified marks remain supported.
The [multi-jurisdiction example](examples/multi-jurisdiction.norma.md) shows
two independent fictional national schemes.

The manifest records full SHA-256 hashes of the bytes scanned, but hashes alone
do not bind a later model request to those bytes. A future trusted host must
verify its actual backend and send the captured bytes from
`scripts.preflight.assess_sources`, not reopen mutable paths. Treat diagnostics
and manifests as potentially sensitive; classification marks are not access
controls or encryption.

## Tests

Run `python -m unittest discover -s tests -v` after installing the requirements.
The examples and classification profiles are fictional fixtures, not verified
deployments, approved policies, or legal advice.

## Assay Pipeline Stages

| Stage | Contract | Executor | Primary Output |
| :--- | :--- | :--- | :--- |
| `0` | `tools/preflight.tool.md` | Deterministic local code | `build/preflight-manifest.md` |
| `1` | `tools/parse.tool.md` | Planned AI-assisted stage | `build/parsed/<doc_id>.parsed.md` |
| `2` | `tools/link.tool.md` | Planned AI-assisted stage | `build/symbol-table.md`, `build/dep-graph.md`, `build/linked-model.md` |
| `3` | `tools/lint.tool.md` | Planned AI-assisted stage | `build/lint-report.md` |
| `4` | `tools/verify.tool.md` | Planned independent checker + AI assistance | `build/verification-trace.md` |
| `5` | `tools/emit.tool.md` | Planned deterministic guard + AI assistance | `dist/*`, `build/provenance.md`, `build/sanitization-log.md` |
