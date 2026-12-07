#!/usr/bin/env python3
"""Run a fail-closed, offline subset of the proposed Assay stages."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

import yaml

if __package__:
    from . import check, preflight
else:
    import check
    import preflight


STAGES = ("preflight", "parse", "link", "lint", "verify", "emit")
REQUIRED_ENVELOPE = ("spec_version", "doc_id", "title", "version", "status")
ALLOWED_LINK_BLOCKS = frozenset({
    "Frontmatter", "Raw", "Heading", "Note", "Define", "Actor", "Rule", "Invariant", "Check", "Target",
})
RELATIONS = frozenset({
    "Refines", "Depends-On", "Mitigates", "Satisfies", "Contains", "Flows-To",
    "Cites", "Overrides", "Verifies",
})


def diagnostic_text(item: check.Diagnostic) -> str:
    span = json.dumps(item.span, ensure_ascii=False)
    lines = [
        f"- [{item.severity}] {item.code} | file:{check.display_path(item.path)} | "
        f"anchor:[{item.anchor or 'DOC'}] | span:{span} | line:{item.line}",
        f"  Message: {item.message}",
    ]
    if item.fix:
        lines.append(f"  Fix: {item.fix}")
    return "\n".join(lines)


def write_diagnostics(build: Path, preflight_diagnostics: tuple[str, ...], diagnostics: list[check.Diagnostic]) -> None:
    entries = [*preflight_diagnostics, *(diagnostic_text(item) for item in diagnostics)]
    body = "\n\n".join(entries) if entries else "_No diagnostics._"
    (build / "diagnostics.md").write_text(f"# Assay Diagnostics\n\n{body}\n", encoding="utf-8")


def add_error(
    diagnostics: list[check.Diagnostic], code: str, message: str, path: Path,
    block: check.Block | None = None, span: str = "",
) -> None:
    diagnostics.append(check.Diagnostic(
        "ERROR", code, path, block.line if block else 1, block.anchor if block else None,
        block.raw.splitlines()[0] if block else span, message,
    ))


def has_errors(diagnostics: list[check.Diagnostic]) -> bool:
    return any(item.severity == "ERROR" for item in diagnostics)


def yaml_section(name: str, value: object) -> str:
    payload = yaml.safe_dump(value, allow_unicode=True, sort_keys=False)
    longest = max((len(match.group()) for match in re.finditer(r"`+", payload)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"## {name}\n\n{fence}yaml\n{payload}{fence}\n"


def parsed_artifact(document: check.ParsedDocument) -> str:
    sections: dict[str, list[dict[str, object]]] = {
        "Prose-Index": [], "Ontology": [], "Norms": [], "Dynamics": [],
        "Governance": [], "Checks": [], "Directives": [], "Raw-Blocks": [],
    }
    categories = {
        "Heading": "Prose-Index", "Note": "Prose-Index",
        "Define": "Ontology", "Actor": "Ontology", "Entity": "Ontology",
        "Rule": "Norms", "Invariant": "Norms", "Exception": "Norms", "On-Violation": "Norms",
        "State": "Dynamics", "Procedure": "Dynamics", "Table": "Dynamics",
        "Amend": "Governance", "Decision": "Governance", "Assumption": "Governance",
        "Open": "Governance", "Approve": "Governance", "Check": "Checks",
        "Profile": "Directives", "Target": "Directives", "ClassificationScheme": "Directives",
    }
    frontmatter = ""
    for block in document.blocks:
        if block.kind == "Frontmatter":
            frontmatter = block.raw
            continue
        record: dict[str, object] = {
            "kind": block.kind,
            "anchor": block.anchor,
            "file": check.display_path(block.path),
            "line_start": block.line,
            "line_end": block.line + len(block.raw.splitlines()) - 1,
            "classification": {},
            "tokens": [
                {"kind": kind, "value": name, "line": line}
                for kind, name, _, line in check.tokens(block)
            ],
            "raw": block.raw,
        }
        sections[categories.get(block.kind, "Raw-Blocks")].append(record)
    result = "# Partial Offline Parse\n\nThis is not a complete Assay Stage 1 result.\n\n"
    result += yaml_section("Envelope", {"metadata": document.source.metadata, "raw": frontmatter})
    for name, records in sections.items():
        result += "\n" + yaml_section(name, records)
    return result


def validate_envelopes(
    documents: dict[Path, check.ParsedDocument], diagnostics: list[check.Diagnostic],
) -> None:
    doc_ids: set[str] = set()
    for path, document in documents.items():
        metadata = document.source.metadata
        for key in REQUIRED_ENVELOPE:
            if key not in metadata:
                add_error(diagnostics, "PARSE-SYNTAX-ERR", f"Compilation requires frontmatter {key}.", path, span=key)
        if metadata.get("spec_version") != "1.0":
            add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", "Only spec_version '1.0' is supported.", path)
        version = metadata.get("version")
        if isinstance(version, str) and not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version):
            add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", "Only numeric MAJOR.MINOR.PATCH versions are supported.", path)
        doc_id = metadata.get("doc_id")
        if isinstance(doc_id, str) and re.fullmatch(r"[A-Z0-9-]+", doc_id):
            if doc_id in doc_ids:
                add_error(diagnostics, "LINK-CONFLICT-ERR", f"Duplicate doc_id {doc_id}.", path, span=doc_id)
            doc_ids.add(doc_id)


def validate_link_subset(
    workspace: check.Workspace, diagnostics: list[check.Diagnostic],
) -> list[check.Block]:
    entry = workspace.entry
    documents = workspace.documents
    if len(documents) != 1:
        add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", "The offline linker supports one document without imports or profiles.", entry)
    metadata = documents[entry].source.metadata
    unsupported_metadata = set(metadata) - set(REQUIRED_ENVELOPE) - {"owner"}
    if unsupported_metadata:
        add_error(
            diagnostics, "ASSAY-UNSUPPORTED-ERR",
            f"Unsupported frontmatter fields: {', '.join(sorted(unsupported_metadata))}.", entry,
        )
    norms = []
    for document in documents.values():
        for block in document.blocks:
            if block.kind not in ALLOWED_LINK_BLOCKS:
                add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", f"{block.kind} is not supported by the offline linker.", block.path, block)
            if block.kind in {"Rule", "Invariant"}:
                norms.append(block)
                pattern = check.NUMERIC_RULE if block.kind == "Rule" else check.NUMERIC_INVARIANT
                if len(block.visible.splitlines()) != 1 or not pattern.fullmatch(block.header):
                    add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", "Only single-line numeric norms are supported.", block.path, block)
    if not norms or (len(norms) > 1 and (
        any(norm.kind != "Rule" for norm in norms) or not check.independent_numeric_rules(workspace, norms)
    )):
        add_error(
            diagnostics, "ASSAY-UNSUPPORTED-ERR",
            "The offline pipeline requires independent numeric rules with distinct terms or one numeric invariant.",
            entry,
        )
    return norms


def markdown_cell(value: object) -> str:
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def symbol_artifact(workspace: check.Workspace) -> str:
    rows = ["# Partial Offline Symbol Table", "", "| Kind | Symbol | Definition | Consumers |", "| :--- | :--- | :--- | :--- |"]
    consumers: dict[check.Block, set[str]] = {}
    for document in workspace.documents.values():
        for block in document.blocks:
            for kind, name, _, line in check.tokens(block):
                for definition in workspace.resolve(block.path, kind, name):
                    consumers.setdefault(definition, set()).add(f"{check.display_path(block.path)}:{line}")
    for path, symbols in workspace.symbols.items():
        for kind, table in (("ID", symbols.ids), ("Term", symbols.terms), ("Actor", symbols.actors)):
            for name, definitions in sorted(table.items()):
                for definition in definitions:
                    values = (
                        kind, name, f"{check.display_path(path)}:{definition.line}",
                        ", ".join(sorted(consumers.get(definition, set()))),
                    )
                    rows.append("| " + " | ".join(markdown_cell(value) for value in values) + " |")
    return "\n".join(rows) + "\n"


def graph_artifact(workspace: check.Workspace) -> str:
    edges: list[tuple[str, str, str]] = []
    for document in workspace.documents.values():
        doc_id = document.source.metadata["doc_id"]
        for block in document.blocks:
            if not block.anchor:
                continue
            for line in block.visible.splitlines()[1:]:
                match = re.match(r"^  ([A-Za-z][A-Za-z0-9-]*):[ \t]*(.*)$", line)
                if match and match.group(1) in RELATIONS:
                    for reference in check.REFERENCE.finditer(match.group(2)):
                        if not check.escaped(match.group(2), reference.start()):
                            edges.append((f"{doc_id}:{block.anchor}", match.group(1), reference.group(1)))
    rows = ["# Partial Offline Dependency Graph", "", "| Source | Relation | Target |", "| :--- | :--- | :--- |"]
    rows.extend("| " + " | ".join(markdown_cell(value) for value in edge) + " |" for edge in edges)
    rows.extend(["", "## Reverse dependencies", ""])
    if not edges:
        rows.append("_None._")
    for source, relation, target in edges:
        rows.append(f"- `{markdown_cell(target)}` <- `{markdown_cell(source)}` ({markdown_cell(relation)})")
    return "\n".join(rows) + "\n"


def lint_artifact(coverage: dict[check.Block, list[check.Block]], diagnostics: list[check.Diagnostic]) -> str:
    covered = sum(bool(checks) for checks in coverage.values())
    total = len(coverage)
    errors = sum(item.severity == "ERROR" for item in diagnostics)
    warnings = sum(item.severity == "WARN" for item in diagnostics)
    kind = next(iter(coverage)).kind if coverage else "Norm"
    return (
        "# Partial Offline Lint Report\n\n"
        f"- Errors: {errors}\n- Warnings: {warnings}\n"
        f"- {kind} coverage: {covered}/{total}\n"
        "- Table completeness: not applicable to the supported subset.\n"
        "- Profile enforcement: no profile supported.\n"
    )


def verification_artifact(
    results: list[check.Verification], documents: dict[Path, check.ParsedDocument],
    coverage: dict[check.Block, list[check.Block]],
) -> str:
    lines = [
        "# Partial Offline Verification Trace", "",
        "Checks are bounded numeric scenarios, not proofs of a real system.", "",
        "## Source snapshots", "",
    ]
    for path, document in documents.items():
        digest = hashlib.sha256(document.source.data).hexdigest()
        lines.append(f"- `{markdown_cell(check.display_path(path))}`: `{digest}`")
    lines.extend(["", "## Rule coverage", ""])
    rules = [(norm, checks) for norm, checks in coverage.items() if norm.kind == "Rule"]
    if not rules:
        lines.append("_None._")
    for norm, checks in rules:
        labels = ", ".join(f"[{item.anchor or 'DOC'}]" for item in checks) or "none"
        lines.append(f"- [{norm.anchor}] checks: {labels}")
    checks = [result for result in results if result.block.kind == "Check"]
    invariants = [result for result in results if result.block.kind == "Invariant"]
    lines.extend(["", "## Checks", ""])
    if not results:
        lines.append("- UNKNOWN: No independently executable checks.")
    elif not checks:
        lines.append("_None._")
    for result in checks:
        lines.append(
            f"- [{result.block.anchor or 'DOC'}] {result.status}: {result.detail} "
            f"(source: {markdown_cell(check.display_path(result.block.path))}:{result.block.line})"
        )
    lines.extend(["", "## Invariants", ""])
    if not invariants:
        lines.append("_None._")
    for result in invariants:
        lines.append(
            f"- [{result.block.anchor or 'DOC'}] {result.status}: {result.detail} "
            f"(source: {markdown_cell(check.display_path(result.block.path))}:{result.block.line})"
        )
    return "\n".join(lines) + "\n"


def target_filename(target: check.Block, kind: str) -> tuple[str | None, str]:
    fields: dict[str, str] = {}
    for line in target.visible.splitlines()[1:]:
        match = re.fullmatch(r"  ([A-Za-z][A-Za-z0-9-]*):[ \t]*(.*)", line)
        if not match or match.group(1) in fields:
            return None, "Target contains unsupported or duplicate fields."
        fields[match.group(1)] = match.group(2).strip()
    if not target.anchor:
        return None, "Target requires an [ID] anchor."
    if set(fields) - {"Format", "Output", "Include", "Sanitization"}:
        return None, "Target contains fields not supported by the local emitter."
    expected_include = "rules" if kind == "Rule" else "invariants"
    if fields.get("Format") != "md" or fields.get("Include") != expected_include:
        return None, f"The local emitter requires Format: md and Include: {expected_include}."
    if fields.get("Sanitization", "fail") != "fail":
        return None, "Redaction and omission are not supported."
    output = fields.get("Output", "")
    match = re.fullmatch(r"dist/([A-Za-z0-9][A-Za-z0-9._-]*\.md)", output)
    if not match:
        return None, "Output must be a simple Markdown filename directly under dist/."
    return match.group(1), ""


def render_norm(norm: check.Block, proof: check.Verification | None) -> tuple[str | None, str]:
    pattern = check.NUMERIC_RULE if norm.kind == "Rule" else check.NUMERIC_INVARIANT
    expression = pattern.fullmatch(norm.header)
    if not expression or not norm.anchor:
        return None, "The norm is outside the supported numeric model."
    if norm.kind == "Rule":
        actor, term, operation, number = expression.groups()
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", actor):
            return None, "Actor names must use simple ASCII identifiers for Markdown output."
        statement = f"{actor} MUST {term} {operation} {number}"
        expected_actor, separator, remainder = statement.partition(" MUST ")
        expected_term, found, expected_number = remainder.rpartition(f" {operation} ")
        valid = bool(separator and found) and (expected_actor, expected_term, expected_number) == (actor, term, number)
    else:
        term, operation, number = expression.groups()
        statement = f"{term} MUST {operation} {number}"
        expected_term, separator, expected_number = statement.rpartition(f" MUST {operation} ")
        valid = bool(separator) and (expected_term, expected_number) == (term, number)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]*", term):
        return None, "Term names must use simple ASCII identifiers for Markdown output."
    if not valid:
        return None, "Deterministic fidelity validation failed."
    scope_note = ""
    if norm.kind == "Invariant":
        if proof is None or proof.status != "PROVED" or proof.block != norm:
            return None, "The invariant has no matching bounded proof."
        detail = proof.detail.replace(f"[[{term}]]", term)
        scope_note = f"> Verification scope: {detail} Not a real-world proof.\n\n"
    rendered = f"# Offline preview — not cleared for distribution\n\n{scope_note}## {norm.anchor}\n\n{statement}\n"
    return rendered, ""


def publish_new(path: Path, text: str) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    created = False
    linked = False
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            created = True
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        linked = True
        temporary.unlink()
        created = False
    finally:
        try:
            if created and linked:
                path.unlink(missing_ok=True)
        finally:
            if created:
                temporary.unlink(missing_ok=True)


def output_location(path: Path) -> Path:
    parent = path.parent.resolve(strict=True)
    if not path.name or path.name in {".", ".."} or not parent.is_dir():
        raise ValueError("Output directory must have an existing parent and a new name.")
    if os.name == "posix":
        for directory in (parent, *parent.parents):
            info = directory.stat()
            if info.st_uid not in {0, os.geteuid()}:
                raise ValueError(f"Output parent is owned by another user: {directory}")
            if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
                raise ValueError(f"Output parent is writable by other users: {directory}")
    return parent / path.name


def run(entry: Path, output: Path, through: str, runtime: str) -> int:
    entry = entry.resolve()
    assessment = preflight.assess_sources(entry, runtime, Path.cwd())
    sources = dict(assessment.documents)
    output = output_location(output)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    build = output / "build"
    build.mkdir(mode=0o700)
    diagnostics: list[check.Diagnostic] = []
    (build / "preflight-manifest.md").write_text(
        preflight.render_manifest(assessment, entry, runtime, Path.cwd()), encoding="utf-8"
    )
    write_diagnostics(build, assessment.diagnostics, diagnostics)
    if assessment.diagnostics:
        print(f"[Assay offline] Stopped at preflight; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    if through == "preflight":
        print("[Assay offline] Preflight completed; AI authorization was not granted.")
        return 0
    if assessment.high_water:
        add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", "Classification schemes are not supported by this offline pipeline.", entry)
        write_diagnostics(build, assessment.diagnostics, diagnostics)
        print(f"[Assay offline] Stopped at parse; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1

    documents = check.parse_sources(sources, diagnostics)
    validate_envelopes(documents, diagnostics)
    if has_errors(diagnostics):
        write_diagnostics(build, assessment.diagnostics, diagnostics)
        print(f"[Assay offline] Stopped at parse; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    parsed = build / "parsed"
    parsed.mkdir(mode=0o700)
    for document in documents.values():
        doc_id = document.source.metadata["doc_id"]
        (parsed / f"{doc_id}.parsed.md").write_text(parsed_artifact(document), encoding="utf-8")
    if through == "parse":
        print("[Assay offline] Partial parsing completed; no AI was invoked.")
        return 0

    workspace = check.link_sources(entry, sources, documents, diagnostics)
    norms = validate_link_subset(workspace, diagnostics)
    if has_errors(diagnostics):
        write_diagnostics(build, assessment.diagnostics, diagnostics)
        print(f"[Assay offline] Stopped at link; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    (build / "symbol-table.md").write_text(symbol_artifact(workspace), encoding="utf-8")
    (build / "dep-graph.md").write_text(graph_artifact(workspace), encoding="utf-8")
    (build / "linked-model.md").write_text(
        "# Partial Offline Linked Model\n\nNo classification scheme is active.\n\n"
        + "\n\n".join(f"- [{norm.anchor}] `{norm.header}`" for norm in norms) + "\n",
        encoding="utf-8",
    )
    if through == "link":
        print("[Assay offline] Partial linking completed; no AI was invoked.")
        return 0

    check.lint_workspace(workspace)
    coverage = check.build_coverage(workspace)
    (build / "lint-report.md").write_text(lint_artifact(coverage, diagnostics), encoding="utf-8")
    write_diagnostics(build, assessment.diagnostics, diagnostics)
    if has_errors(diagnostics):
        print(f"[Assay offline] Stopped at lint; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    if through == "lint":
        print("[Assay offline] Partial linting completed; warnings may remain.")
        return 0

    results = check.verify_workspace(workspace)
    (build / "verification-trace.md").write_text(verification_artifact(results, documents, coverage), encoding="utf-8")
    for norm in norms:
        if norm.kind == "Rule" and not coverage.get(norm):
            add_error(diagnostics, "VER-UNKNOWN-ERR", "The rule needs an independently executable Check.", entry, norm)
    if norms[0].kind == "Invariant" and not any(result.block == norms[0] for result in results):
        add_error(diagnostics, "VER-UNKNOWN-ERR", "The invariant needs an independent proof.", entry, norms[0])
    for result in results:
        expected = "PROVED" if result.block.kind == "Invariant" else "PASS"
        if result.status != expected:
            if result.status == "VIOLATED":
                code = "VER-INV-ERR"
            else:
                code = "VER-ORACLE-ERR" if result.status == "FAIL" else "VER-UNKNOWN-ERR"
            add_error(diagnostics, code, result.detail, result.block.path, result.block)
    if has_errors(diagnostics):
        write_diagnostics(build, assessment.diagnostics, diagnostics)
        print(f"[Assay offline] Stopped at verify; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    if through == "verify":
        print("[Assay offline] Bounded checks passed; this is not a proof of the document.")
        return 0

    targets = [block for document in documents.values() for block in document.blocks if block.kind == "Target"]
    if len(targets) != 1:
        add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", "The local emitter requires exactly one Target.", entry)
    filename, error = target_filename(targets[0], norms[0].kind) if len(targets) == 1 else (None, "")
    if error:
        add_error(diagnostics, "ASSAY-UNSUPPORTED-ERR", error, entry, targets[0])
    parts = []
    for norm in norms:
        proof = next((result for result in results if result.block == norm), None)
        rendered_norm, error = render_norm(norm, proof)
        if error or rendered_norm is None:
            add_error(diagnostics, "EMIT-PROV-ERR", error, entry, norm)
        else:
            parts.append(rendered_norm)
    if has_errors(diagnostics) or filename is None:
        write_diagnostics(build, assessment.diagnostics, diagnostics)
        print(f"[Assay offline] Stopped at emit; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    rendered = parts[0]
    if len(parts) > 1:
        rendered = (
            "# Offline preview — not cleared for distribution\n\n"
            "> Checks cover bounded numeric scenarios only, not the document or a real system.\n\n"
            + "\n".join(part.split("\n\n", 1)[1] for part in parts)
        )
    source_hash = hashlib.sha256(documents[entry].source.data).hexdigest()
    output_hash = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    dist = output / "dist"
    dist.mkdir(mode=0o700)
    (build / "provenance.md").write_text(
        "# Partial Offline Provenance\n\nValid only when the output exists and its hash matches.\n\n"
        f"- Target: [{targets[0].anchor}]\n- Output: `dist/{filename}`\n"
        + "".join(f"- Source: [{norm.anchor}] at {check.display_path(norm.path)}:{norm.line}\n" for norm in norms)
        + f"- Source SHA-256: `{source_hash}`\n- Output SHA-256: `{output_hash}`\n"
        "- Transformation: deterministic token removal and whitespace normalization.\n"
        "- Scope: bounded models only; no clearance or real-world proof.\n",
        encoding="utf-8",
    )
    (build / "sanitization-log.md").write_text(
        "# Partial Offline Sanitization Log\n\nNo classification scheme was declared. "
        "No clearance, redaction, or authorization was verified.\n",
        encoding="utf-8",
    )
    try:
        publish_new(dist / filename, rendered)
    except OSError as exc:
        (build / "provenance.md").unlink(missing_ok=True)
        (build / "sanitization-log.md").unlink(missing_ok=True)
        add_error(diagnostics, "EMIT-PROV-ERR", f"Could not write the output: {exc}", entry, targets[0])
        write_diagnostics(build, assessment.diagnostics, diagnostics)
        print(f"[Assay offline] Stopped at emit; see {build / 'diagnostics.md'}.", file=sys.stderr)
        return 1
    print(f"[Assay offline] Wrote {dist / filename}; not cleared for distribution.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path, help="Local Norma Markdown entry document")
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory for build and dist artifacts")
    parser.add_argument("--through", choices=STAGES, default="emit", help="Last offline stage to run")
    args = parser.parse_args()
    runtime = os.environ.get("NORMA_AI_RUNTIME", "any").strip()
    try:
        return run(args.document, args.output_dir, args.through, runtime)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        print(f"[Assay offline] ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
