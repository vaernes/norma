# Norma Architecture & Design Rationale

## 1. Why Plain Text Needs a Next Level

Moving from Word, PDF, and Excel to plain Markdown makes documents readable by AI, but vanilla Markdown only encodes *appearance* (headings, bold, lists) rather than *meaning*. **Norma** elevates plain text into **Executable Prose** (Intent-as-Code): human-legible UTF-8 source files backed by a type system, a security lattice, a fail-closed AI toolchain (**Assay**), and a projectional word processor (**Norma Folio**).

| Dimension | Legacy Office (Word / PDF / Excel) | Docs-as-Code (Plain Markdown + Git) | Norma + Assay (Executable Prose) |
| :--- | :--- | :--- | :--- |
| **Core Unit** | Visual pages & cells | Unstructured text files | Typed, graph-linked semantic blocks |
| **Error Checking** | Spellcheck & manual review | Broken links & formatting linters | Ambiguity linting, unit checks, table proofs, oracle tests |
| **Security Model** | Passive page headers | External folder permissions | First-class portion marks, High-Water Mark, Stage 0 AI-Runtime gate |
| **Role of AI** | Summarizer / chatbot overlay | Search & drafting assistant | Modular Stage 1-5 compiler, linker, verifier, & sanitizer |
| **Change Tracking** | "Track Changes" redlines | Line-by-line text diffs | Semantic impact diffs & automated regression verification |
| **Outputs** | Static human document | Static HTML / PDF docs | Sanitized PDFs, OpenAPI, policies, diagrams, & provenance logs |

## 2. The Self-Hosting AI-as-Toolchain Model

Rather than building a monolithic rigid DSL or running ad-hoc chat prompts:

1. **The Source Document is Self-Contained:** Identity, imports, definitions, rules, verification oracles (`Check:`), security ceilings, and build `Target:` directives live together in plain text.
2. **Assay Stages are Declarative Tool Contracts:** Each compiler pass (`tools/preflight.tool.md` through `tools/emit.tool.md`) is itself a versioned plain-text specification defining strict Inputs, Expected AI Operations, Prohibitions, On-Disk Outputs, and Fail-Closed Exit Gates.
3. **Plain-Text Intermediate State on Disk:** Stages never pass hidden chat history. Stage 2 reads only the files Stage 1 wrote to `build/`. Every compilation step is inspectable, Git-diffable, and model-agnostic.
4. **Deterministic Boundary at Stage 0:** `scripts/preflight.py` executes locally without any LLM to enforce `AI-Runtime` clearance before classified bytes ever reach a model.

## 3. Why 16 Orthogonal Primitives + Pluggable Profiles

Auditing real-world legal contracts, legislation, systems architectures, engineering requirements, and SOPs shows that domain-specific bloat kills adoption. Norma stays minimal by separating a **16-primitive universal kernel** from **pluggable `Profile:` files**:

- **Layer 1 - Ontology (3):** `Define:`, `Actor:`, `Entity:`
- **Layer 2 - Norms (4):** `Rule:`, `Invariant:`, `Exception:`, `On-Violation:`
- **Layer 3 - Dynamics (3):** `State:`, `Procedure:`, `Table:`
- **Layer 4 - Governance & Lineage (5):** `Amend:`, `Decision:`, `Assumption:`, `Open:`, `Approve:`
- **Layer 5 - Verification (1):** `Check:`
- **Workspace & Build Directives (3):** `ClassificationScheme:`, `Profile:`, `Target:`

Domain conventions (such as legal cure-window rules or engineering latency bounds) live in plain-text `profiles/*.md` files, so one single word processor serves lawyers, architects, engineers, and policy authors alike.

## 4. Human Work Environment: Norma Folio

Non-engineers should never have to stare at YAML frontmatter, double brackets, or Git commands. **Norma Folio** uses **projectional editing over lossless plain text** with three lenses over the exact same `.norma.md` file:

1. **Document Lens (Default):** Clean Word/Notion-like experience with dynamic top/bottom classification banners, hoverable inline chips (`[[Term]]`, `[@Actor]`, `[#ID]`), gutter IDs, verification status dots, and a live **"View As Clearance"** redaction preview toggle.
2. **Inspector Lens:** Adds a live right-hand panel for the Symbol Table, Typed Dependency Graph, Diagnostics, and Oracle Verification Traces.
3. **Source Lens:** Raw UTF-8 plain text for engineers, code reviews, and CI pipelines with zero formatting drift on save.
