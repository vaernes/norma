# Norma (v1.0)

**Norma** is a plain-text specification language with a built-in security classification lattice, paired with **Assay** (a fail-closed Stage 0-5 AI compiler toolchain) and **Norma Folio** (the multi-lens projectional word processor contract).

Write system architectures, engineering requirements, legal contracts, and operational policies as clean UTF-8 Markdown (`.norma.md`) while treating ambiguity, contradictions, and classification leaks as fail-closed compile-time errors.

## Naming Architecture

- **Norma** — The plain-text language and repository standard (`.norma.md` / `.md`).
- **Assay** — The Stage 0-5 fail-closed compiler & verification toolchain (`tools/`).
- **Norma Folio** — The human-friendly multi-lens word processor contract (`spec/language.spec.md#9`).

## Repository Layout

```text
norma/
├── README.md
├── .gitignore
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
│   └── classification.md         # Corporate ([CORP-SEC]) & National ([NAT-SEC]) lattices
├── profiles/
│   ├── systems-architecture.md   # Domain Profile: Systems Architecture & Requirements
│   └── legal-contract.md         # Domain Profile: Legal Contracts & SLAs
├── glossary/
│   ├── iso-si-units.md           # Shared SI units and engineering terms
│   └── common-terms.md           # Shared commercial and SLA terms
├── examples/
│   ├── telem-gw-01.norma.md      # Complete v1.0 National-Restricted engineering spec
│   └── cloud-sla-01.norma.md     # Complete v1.0 Corporate-Confidential legal SLA
└── scripts/
    └── preflight.py              # Zero-dependency Python Stage 0 deterministic preflight runner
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

Stage 0 executes locally without any LLM to enforce classification and `AI-Runtime` clearance boundaries before any document bytes reach an AI model:

```bash
# Should PASS (air-gapped runtime cleared for RESTRICTED)
NORMA_AI_RUNTIME=air-gapped-only python3 scripts/preflight.py examples/telem-gw-01.norma.md

# Should FAIL CLOSED (public 'any' runtime blocked from reading RESTRICTED content)
NORMA_AI_RUNTIME=any python3 scripts/preflight.py examples/telem-gw-01.norma.md
```

## Assay Pipeline Stages

| Stage | Contract | Executor | Primary Output |
| :--- | :--- | :--- | :--- |
| `0` | `tools/preflight.tool.md` | Deterministic local code | `build/preflight-manifest.md` |
| `1` | `tools/parse.tool.md` | AI | `build/parsed/<doc_id>.parsed.md` |
| `2` | `tools/link.tool.md` | AI | `build/symbol-table.md`, `build/dep-graph.md`, `build/linked-model.md` |
| `3` | `tools/lint.tool.md` | AI | `build/lint-report.md` |
| `4` | `tools/verify.tool.md` | AI | `build/verification-trace.md` |
| `5` | `tools/emit.tool.md` | AI | `dist/*`, `build/provenance.md`, `build/sanitization-log.md` |
