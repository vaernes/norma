#!/usr/bin/env python3
"""Offline Norma authoring checks and a deliberately limited numeric verifier."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import yaml

if __package__:
    from .preflight import (
        Document,
        collect_closure,
        declared_schemes,
        local_reference,
        profile_default_imports,
        string_list,
    )
else:
    from preflight import (
        Document,
        collect_closure,
        declared_schemes,
        local_reference,
        profile_default_imports,
        string_list,
    )


KINDS = (
    "Define", "Actor", "Entity", "Rule", "Invariant", "Exception",
    "On-Violation", "State", "Procedure", "Table", "Amend", "Decision",
    "Assumption", "Open", "Approve", "Check", "Profile", "Target",
    "ClassificationScheme", "Note",
)
ANCHORED_KINDS = frozenset({
    "Rule", "Invariant", "Exception", "On-Violation", "State", "Procedure",
    "Table", "Amend", "Decision", "Assumption", "Open", "Approve", "Check",
})
ID_PATTERN = r"[A-Z][A-Z0-9-]{1,24}"
MARK_PATTERN = r"\[[^\[\]\r\n]+\]"
BLOCK_HEADER = re.compile(
    rf"^(?P<prefix>(?:{MARK_PATTERN}[ \t]+)*)(?P<kind>{'|'.join(KINDS)}):(?P<header>.*)$"
)
HEADING = re.compile(rf"^#{{1,6}}[ \t]+(?P<prefix>(?:{MARK_PATTERN}[ \t]+)+).*$")
TOKEN = re.compile(r"\[\[([^\[\]\r\n]+)\]\]|\[@([^\[\]\r\n]+)\]|\[#([^\[\]\r\n]+)\]")
TERM = re.compile(r"\[\[([^\[\]\r\n]+)\]\]")
ACTOR = re.compile(r"\[@([^\[\]\r\n]+)\]")
REFERENCE = re.compile(r"\[#([^\[\]\r\n]+)\]")
MODALITY = re.compile(r"\b(?:MUST|SHOULD|MAY)\b")
NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)"
NUMERIC_RULE = re.compile(
    rf"^\s*\[@([^\[\]\r\n]+)\]\s+MUST\s+\[\[([^\[\]\r\n]+)\]\]"
    rf"\s*(<=|>=|==|!=|<|>)\s*({NUMBER})\s*$"
)
NUMERIC_GIVEN = re.compile(rf"^  Given \[\[([^\[\]\r\n]+)\]\] = ({NUMBER})$")
NUMERIC_THEN = re.compile(r"^  Then \[#([^\[\]\r\n]+)\] is (satisfied|violated)$")


@dataclass(frozen=True)
class Block:
    path: Path
    kind: str
    line: int
    raw: str
    visible: str
    anchor: str | None = None
    header: str = ""


@dataclass(frozen=True)
class ParsedDocument:
    source: Document
    blocks: tuple[Block, ...]


@dataclass(frozen=True)
class Diagnostic:
    severity: str
    code: str
    path: Path
    line: int
    anchor: str | None
    span: str
    message: str
    fix: str = ""


@dataclass
class Symbols:
    ids: dict[str, list[Block]] = field(default_factory=dict)
    terms: dict[str, list[Block]] = field(default_factory=dict)
    actors: dict[str, list[Block]] = field(default_factory=dict)


@dataclass
class Workspace:
    entry: Path
    documents: dict[Path, ParsedDocument]
    scopes: dict[Path, frozenset[Path]]
    symbols: dict[Path, Symbols]
    diagnostics: list[Diagnostic]

    def resolve(self, path: Path, kind: str, name: str) -> list[Block]:
        if kind == "id":
            if ":" not in name:
                return self.symbols[path].ids.get(name, [])
            doc_id, anchor = name.split(":", 1)
            matches = []
            for candidate in sorted(self.scopes[path]):
                if self.documents[candidate].source.metadata.get("doc_id") == doc_id:
                    matches.extend(self.symbols[candidate].ids.get(anchor, []))
            return matches
        matches = []
        for candidate in sorted(self.scopes[path]):
            table = self.symbols[candidate].terms if kind == "term" else self.symbols[candidate].actors
            matches.extend(table.get(name, []))
        return matches


@dataclass(frozen=True)
class Verification:
    block: Block
    status: str
    detail: str


@dataclass
class Report:
    workspace: Workspace
    coverage: dict[Block, list[Block]]
    verification: list[Verification]

    @property
    def failed(self) -> bool:
        return any(item.severity == "ERROR" for item in self.workspace.diagnostics) or any(
            result.status != "PASS" for result in self.verification
        )


def escaped(text: str, position: int) -> bool:
    count = 0
    position -= 1
    while position >= 0 and text[position] == "\\":
        count += 1
        position -= 1
    return count % 2 == 1


def blank(text: str) -> str:
    return "".join(char if char in "\r\n" else " " for char in text)


def mask_inline_code(line: str) -> str:
    chars = list(line)
    runs = list(re.finditer(r"`+", line))
    index = 0
    while index < len(runs):
        opening = runs[index]
        if escaped(line, opening.start()):
            index += 1
            continue
        end = index + 1
        while end < len(runs):
            closing = runs[end]
            if len(closing.group()) == len(opening.group()) and not escaped(line, closing.start()):
                for position in range(opening.start(), closing.end()):
                    chars[position] = " "
                break
            end += 1
        index = end + 1 if end < len(runs) else index + 1
    return "".join(chars)


def visible_lines(lines: list[str]) -> list[str]:
    result = []
    fence: tuple[str, int] | None = None
    in_comment = False
    for line in lines:
        if fence:
            char, length = fence
            if re.fullmatch(rf" {{0,3}}{re.escape(char)}{{{length},}}[ \t]*\r?\n?", line):
                fence = None
            result.append(blank(line))
            continue
        opening = re.match(r"^ {0,3}(`{3,}|~{3,})", line) if not in_comment else None
        if opening:
            marker = opening.group(1)
            fence = (marker[0], len(marker))
            result.append(blank(line))
            continue
        masked = mask_inline_code(line)
        chars = list(masked)
        index = 0
        while index < len(masked):
            if in_comment:
                end = masked.find("-->", index)
                stop = len(masked) if end == -1 else end + 3
                chars[index:stop] = blank(masked[index:stop])
                index = stop
                if end != -1:
                    in_comment = False
            else:
                start = masked.find("<!--", index)
                if start == -1:
                    break
                index = start
                in_comment = True
        result.append("".join(chars))
    return result


def prefix_anchor(prefix: str, levels: set[str]) -> tuple[str | None, str | None]:
    marks = re.findall(MARK_PATTERN, prefix)
    if not marks:
        return None, None
    first = marks[0][1:-1]
    if ":" in first or "//" in first or first in levels:
        return None, None
    if re.fullmatch(ID_PATTERN, first):
        return first, None
    return None, marks[0]


def parse_document(source: Document, levels: set[str], diagnostics: list[Diagnostic]) -> ParsedDocument:
    lines = source.data.decode("utf-8").splitlines(keepends=True)
    visible = visible_lines(lines)
    blocks: list[Block] = []
    index = 0
    if lines and lines[0].strip() == "---":
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---") + 1
        blocks.append(Block(source.path, "Frontmatter", 1, "".join(lines[:end]), "".join(visible[:end])))
        index = end
    while index < len(lines):
        line = visible[index].rstrip("\r\n")
        match = BLOCK_HEADER.fullmatch(line)
        heading = HEADING.fullmatch(line) if not match else None
        if match:
            anchor, invalid = prefix_anchor(match.group("prefix"), levels)
            if invalid:
                diagnostics.append(Diagnostic(
                    "ERROR", "PARSE-SYNTAX-ERR", source.path, index + 1, None, invalid,
                    "Invalid block anchor.", "Use an uppercase ID of 2 to 25 letters, digits, or hyphens.",
                ))
            end = index + 1
            while end < len(lines) and lines[end].strip() and lines[end][0].isspace():
                end += 1
            blocks.append(Block(
                source.path, match.group("kind"), index + 1, "".join(lines[index:end]),
                "".join(visible[index:end]), anchor, match.group("header").strip(),
            ))
            index = end
        elif heading:
            anchor, _ = prefix_anchor(heading.group("prefix"), levels)
            if anchor and levels and len(re.findall(MARK_PATTERN, heading.group("prefix"))) == 1:
                diagnostics.append(Diagnostic(
                    "ERROR", "PARSE-SYNTAX-ERR", source.path, index + 1, anchor, f"[{anchor}]",
                    "The heading mark is ambiguous when a classification scheme applies.",
                    "Place an explicit portion mark after the heading ID.",
                ))
            blocks.append(Block(source.path, "Heading", index + 1, lines[index], visible[index], anchor))
            index += 1
        else:
            blocks.append(Block(source.path, "Raw", index + 1, lines[index], visible[index]))
            index += 1
    return ParsedDocument(source, tuple(blocks))


def diagnostic(block: Block, code: str, message: str, fix: str = "", severity: str = "ERROR") -> Diagnostic:
    return Diagnostic(severity, code, block.path, block.line, block.anchor, block.raw.splitlines()[0], message, fix)


def field_values(block: Block, name: str) -> list[str]:
    return [value.rstrip("\r") for value in re.findall(rf"(?m)^  {re.escape(name)}:[ \t]*(.*)$", block.visible)]


def has_field(block: Block, name: str) -> bool:
    values = field_values(block, name)
    return len(values) == 1 and bool(values[0].strip())


def token_list(value: str, token: re.Pattern[str]) -> list[str] | None:
    names = []
    position = 0
    while position < len(value):
        while position < len(value) and value[position].isspace():
            position += 1
        match = token.match(value, position)
        if match is None or not match.group(1).strip():
            return None
        names.append(match.group(1))
        position = match.end()
        while position < len(value) and value[position].isspace():
            position += 1
        if position == len(value):
            return names
        if value[position] != ",":
            return None
        position += 1
        if not value[position:].strip():
            return None
    return None


def statement(block: Block) -> str:
    parts = [block.header]
    for line in block.visible.splitlines()[1:]:
        if re.match(r"^  [A-Za-z][A-Za-z0-9-]*:", line):
            break
        parts.append(line)
    return "\n".join(parts)


def validate_document(document: ParsedDocument, diagnostics: list[Diagnostic]) -> None:
    metadata = document.source.metadata
    for key in ("spec_version", "doc_id", "title", "version", "status"):
        if key in metadata and (not isinstance(metadata[key], str) or not metadata[key]):
            diagnostics.append(Diagnostic(
                "ERROR", "PARSE-SYNTAX-ERR", document.source.path, 1, None, key,
                f"Frontmatter {key} must be a non-empty string.",
            ))
    doc_id = metadata.get("doc_id")
    if isinstance(doc_id, str) and not re.fullmatch(r"[A-Z0-9-]+", doc_id):
        diagnostics.append(Diagnostic(
            "ERROR", "PARSE-SYNTAX-ERR", document.source.path, 1, None, "doc_id",
            "doc_id must contain only uppercase letters, digits, and hyphens.",
        ))
    status = metadata.get("status")
    if isinstance(status, str) and status not in {"draft", "review", "active", "deprecated"}:
        diagnostics.append(Diagnostic(
            "ERROR", "PARSE-SYNTAX-ERR", document.source.path, 1, None, "status",
            "status must be draft, review, active, or deprecated.",
        ))

    for block in document.blocks:
        if block.kind in ANCHORED_KINDS and not block.anchor:
            diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", f"{block.kind} requires an [ID] anchor."))
        if block.kind == "Define" and not TERM.match(block.header):
            diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Define requires a [[Term]] header."))
        if block.kind == "Actor" and not ACTOR.match(block.header):
            diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Actor requires an [@Actor] header."))
        if block.kind == "Rule":
            text = statement(block)
            if not any(not escaped(text, match.start()) for match in ACTOR.finditer(text)):
                diagnostics.append(diagnostic(
                    block, "PARSE-ACTOR-ERR", "Rule requires an explicit actor.",
                    "Add the responsible [@Actor] to the rule.",
                ))
            if not MODALITY.search(TOKEN.sub(lambda match: blank(match.group()), text)):
                diagnostics.append(diagnostic(
                    block, "PARSE-MODAL-ERR", "Rule requires uppercase MUST, SHOULD, or MAY.",
                ))
        if block.kind == "Invariant" and not re.search(
            r"\bMUST\b", TOKEN.sub(lambda match: blank(match.group()), statement(block))
        ):
            diagnostics.append(diagnostic(block, "PARSE-MODAL-ERR", "Invariant requires MUST or MUST NOT."))
        if block.kind == "Exception":
            values = field_values(block, "Overrides")
            overrides = token_list(values[0], REFERENCE) if len(values) == 1 else None
            if not overrides or len(overrides) != 1:
                diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Exception requires one Overrides: [#ID]."))
        if block.kind == "On-Violation" and not any(
            not escaped(block.header, match.start()) for match in REFERENCE.finditer(block.header)
        ):
            diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "On-Violation requires a [#ID] target."))
        if block.kind == "Check":
            if not block.header:
                diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Check requires a scenario title."))
            values = field_values(block, "Verifies")
            if len(values) != 1 or not token_list(values[0], REFERENCE):
                diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Check requires a Verifies: [#ID] list."))
            if not re.search(r"(?m)^  Given[ \t]+\S", block.visible) or not re.search(
                r"(?m)^  Then[ \t]+\S", block.visible
            ):
                diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Check requires Given and Then clauses."))
        if block.kind == "Procedure":
            steps = re.findall(r"(?m)^  \d+\.[ \t]+(.+)$", block.visible)
            if not has_field(block, "Trigger") or not steps or any(
                not any(not escaped(step, match.start()) for match in ACTOR.finditer(step)) for step in steps
            ):
                diagnostics.append(diagnostic(
                    block, "PARSE-SYNTAX-ERR", "Procedure requires a Trigger and numbered steps with actors.",
                ))
        if block.kind == "Table":
            rows = [line for line in block.visible.splitlines() if re.fullmatch(r"  \|.*\|[ \t]*", line)]
            separator = r"^  \|(?:[ \t]*:?-+:?[ \t]*\|)+[ \t]*$"
            if not has_field(block, "Inputs") or not has_field(block, "Outputs") or len(rows) < 2 or not re.fullmatch(separator, rows[1]):
                diagnostics.append(diagnostic(
                    block, "PARSE-SYNTAX-ERR", "Table requires Inputs, Outputs, and an indented Markdown table.",
                ))
        if block.kind == "Target" and (not has_field(block, "Format") or not has_field(block, "Output")):
            diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Target requires Format and Output."))
        if block.kind == "Approve" and field_values(block, "Action") == ["declassify"]:
            if not all(has_field(block, name) for name in ("From", "Approved-By", "Date")):
                diagnostics.append(diagnostic(
                    block, "PARSE-SYNTAX-ERR", "Declassification requires From, Approved-By, and Date.",
                ))


def imports_for(document: Document, sources: dict[Path, Document]) -> set[Path]:
    paths: set[Path] = set()
    references = string_list(document.metadata["imports"], f"{document.path}: imports") if "imports" in document.metadata else []
    references += profile_default_imports(document.body, document.path)
    for reference in references:
        paths.add(local_reference(reference, document.path.parent)[0])
    profile = document.metadata.get("profile")
    if profile is not None:
        profile_path, _ = local_reference(profile, document.path.parent)
        paths.add(profile_path)
        for reference in profile_default_imports(sources[profile_path].body, profile_path):
            paths.add(local_reference(reference, profile_path.parent)[0])
    return paths


def scopes_for(sources: dict[Path, Document], diagnostics: list[Diagnostic]) -> dict[Path, frozenset[Path]]:
    direct = {path: imports_for(document, sources) for path, document in sources.items()}
    for path, children in direct.items():
        if sources[path].metadata.get("status") == "active":
            for child in sorted(children):
                if sources[child].metadata.get("status", "draft") == "draft":
                    diagnostics.append(Diagnostic(
                        "ERROR", "LINK-CONFLICT-ERR", path, 1, None, str(child),
                        "An active document cannot import a draft document.",
                    ))
    scopes = {}
    for path in sources:
        seen: set[Path] = set()
        pending = [path]
        while pending:
            current = pending.pop()
            if current not in seen:
                seen.add(current)
                pending.extend(direct[current] - seen)
        scopes[path] = frozenset(seen)
    return scopes


def add_symbol(table: dict[str, list[Block]], name: str, block: Block) -> None:
    entries = table.setdefault(name, [])
    if block not in entries:
        entries.append(block)


def build_symbols(documents: dict[Path, ParsedDocument], diagnostics: list[Diagnostic]) -> dict[Path, Symbols]:
    result = {}
    doc_ids: dict[str, Path] = {}
    for path, document in documents.items():
        doc_id = document.source.metadata.get("doc_id")
        if isinstance(doc_id, str):
            if doc_id in doc_ids:
                diagnostics.append(Diagnostic(
                    "ERROR", "LINK-CONFLICT-ERR", path, 1, None, doc_id,
                    f"Duplicate doc_id also declared in {doc_ids[doc_id]}.",
                ))
            else:
                doc_ids[doc_id] = path
        symbols = Symbols()
        for block in document.blocks:
            if block.anchor:
                add_symbol(symbols.ids, block.anchor, block)
            if block.kind == "Define":
                match = TERM.match(block.header)
                if match and match.group(1).strip():
                    add_symbol(symbols.terms, match.group(1), block)
                for value in field_values(block, "Aliases"):
                    aliases = token_list(value, TERM)
                    if aliases is None:
                        diagnostics.append(diagnostic(block, "PARSE-SYNTAX-ERR", "Aliases must be a list of [[Term]] tokens."))
                    else:
                        for alias in aliases:
                            add_symbol(symbols.terms, alias, block)
            if block.kind == "Actor":
                match = ACTOR.match(block.header)
                if match and match.group(1).strip():
                    add_symbol(symbols.actors, match.group(1), block)
        for anchor, blocks in symbols.ids.items():
            if len(blocks) > 1:
                diagnostics.append(diagnostic(blocks[1], "LINK-CONFLICT-ERR", f"Duplicate ID [{anchor}] in one document."))
        for name, blocks in symbols.terms.items():
            if len(blocks) > 1:
                diagnostics.append(diagnostic(blocks[1], "LINK-SHADOW-ERR", f"Term or alias [[{name}]] is defined more than once."))
        result[path] = symbols
    return result


def tokens(block: Block):
    for match in TOKEN.finditer(block.visible):
        if escaped(block.visible, match.start()):
            continue
        kind = "term" if match.group(1) is not None else "actor" if match.group(2) is not None else "id"
        name = match.group(1) or match.group(2) or match.group(3)
        line = block.line + block.visible.count("\n", 0, match.start())
        yield kind, name, match.group(), line


def link(workspace: Workspace) -> None:
    for path, document in workspace.documents.items():
        for name, definitions in workspace.symbols[path].terms.items():
            imported = [
                block for candidate in workspace.scopes[path] if candidate != path
                for block in workspace.symbols[candidate].terms.get(name, [])
            ]
            if imported:
                workspace.diagnostics.append(diagnostic(
                    definitions[0], "LINK-SHADOW-ERR", f"Term or alias [[{name}]] shadows an imported definition.",
                ))
        for block in document.blocks:
            for kind, name, span, line in tokens(block):
                matches = workspace.resolve(path, kind, name)
                if len(matches) != 1:
                    problem = "undefined" if not matches else "ambiguous"
                    workspace.diagnostics.append(Diagnostic(
                        "ERROR", "LINK-UNDEF-ERR", path, line, block.anchor, span,
                        f"Reference is {problem} in this document's import scope.",
                    ))
            if block.kind == "Exception":
                values = field_values(block, "Overrides")
                overrides = token_list(values[0], REFERENCE) if len(values) == 1 else None
                if overrides and len(overrides) == 1:
                    targets = workspace.resolve(path, "id", overrides[0])
                    if len(targets) == 1 and targets[0].kind != "Rule":
                        code = "LINK-INV-OVERRIDE-ERR" if targets[0].kind == "Invariant" else "LINK-CONFLICT-ERR"
                        workspace.diagnostics.append(diagnostic(
                            block, code, "Exception Overrides must target a Rule, never an Invariant.",
                        ))


def verifies(block: Block) -> list[str] | None:
    values = field_values(block, "Verifies")
    return token_list(values[0], REFERENCE) if len(values) == 1 else None


def build_coverage(workspace: Workspace) -> dict[Block, list[Block]]:
    coverage = {
        block: [] for document in workspace.documents.values() for block in document.blocks
        if block.kind in {"Rule", "Invariant"} and block.anchor
    }
    for document in workspace.documents.values():
        for block in document.blocks:
            if block.kind != "Check":
                continue
            for name in verifies(block) or []:
                targets = workspace.resolve(block.path, "id", name)
                if len(targets) == 1 and targets[0] in coverage and block not in coverage[targets[0]]:
                    coverage[targets[0]].append(block)
    for block, checks in coverage.items():
        if not checks:
            workspace.diagnostics.append(diagnostic(
                block, "LINT-UNTESTED-WARN", f"{block.kind} is not referenced by any Check.",
                "Add a Check with a Verifies reference.", "WARN",
            ))
    return coverage


def verify_check(workspace: Workspace, check: Block) -> Verification:
    unknown = "Outside the supported single-rule decimal model; no verification was performed."
    scope = workspace.scopes[workspace.entry] | workspace.scopes[check.path]
    if any(
        item.severity == "ERROR" and item.path in scope
        for item in workspace.diagnostics
    ):
        return Verification(check, "UNKNOWN", "Input has errors; no verification was performed.")
    lines = check.visible.splitlines()
    references = verifies(check)
    if not check.anchor or len(lines) != 4 or references is None or len(references) != 1:
        return Verification(check, "UNKNOWN", unknown)
    given = NUMERIC_GIVEN.fullmatch(lines[2])
    then = NUMERIC_THEN.fullmatch(lines[3])
    if not given or not then or then.group(1) != references[0]:
        return Verification(check, "UNKNOWN", unknown)
    targets = workspace.resolve(check.path, "id", references[0])
    if len(targets) != 1 or targets[0].kind != "Rule":
        return Verification(check, "UNKNOWN", unknown)
    rule = targets[0]
    scope_blocks = [
        block for path in scope for block in workspace.documents[path].blocks
    ]
    rules = [block for block in scope_blocks if block.kind == "Rule"]
    unsupported = {"Invariant", "Exception", "Amend", "State", "Procedure", "Table"}
    if rules != [rule] or any(block.kind in unsupported for block in scope_blocks):
        return Verification(check, "UNKNOWN", unknown)
    if len(rule.visible.splitlines()) != 1:
        return Verification(check, "UNKNOWN", unknown)
    expression = NUMERIC_RULE.fullmatch(rule.header)
    if not expression or expression.group(2) != given.group(1):
        return Verification(check, "UNKNOWN", unknown)
    actor = workspace.resolve(rule.path, "actor", expression.group(1))
    rule_terms = workspace.resolve(rule.path, "term", expression.group(2))
    check_terms = workspace.resolve(check.path, "term", given.group(1))
    if len(actor) != 1 or len(rule_terms) != 1 or check_terms != rule_terms:
        return Verification(check, "UNKNOWN", unknown)
    for line in rule_terms[0].visible.splitlines()[1:]:
        attribute = re.match(r"^  ([A-Za-z][A-Za-z0-9-]*):", line)
        if attribute and attribute.group(1) not in {"Unit", "Aliases"}:
            return Verification(check, "UNKNOWN", unknown)
    actual = Decimal(given.group(2))
    limit = Decimal(expression.group(4))
    operation = expression.group(3)
    satisfied = {
        "<": actual < limit,
        "<=": actual <= limit,
        "==": actual == limit,
        "!=": actual != limit,
        ">=": actual >= limit,
        ">": actual > limit,
    }[operation]
    expected = then.group(2) == "satisfied"
    status = "PASS" if satisfied == expected else "FAIL"
    detail = f"Decimal model: {actual} {operation} {limit} is {satisfied}; expected {then.group(2)}."
    return Verification(check, status, detail)


def check_file(entry: Path) -> Report:
    entry = entry.resolve()
    sources = collect_closure(entry)
    diagnostics: list[Diagnostic] = []
    declared = {path: declared_schemes(document, sources) for path, document in sources.items()}
    known = {}
    for schemes in declared.values():
        for alias, scheme in schemes.items():
            previous = known.get(alias)
            if previous and (previous.source, previous.identifier) != (scheme.source, scheme.identifier):
                raise ValueError(f"Classification namespace '{alias}' refers to multiple schemes")
            known[alias] = scheme
    documents = {}
    for path, source in sources.items():
        schemes = declared[path] or known
        levels = {level for scheme in schemes.values() for level in scheme.levels}
        documents[path] = parse_document(source, levels, diagnostics)
        validate_document(documents[path], diagnostics)
    scopes = scopes_for(sources, diagnostics)
    workspace = Workspace(entry, documents, scopes, build_symbols(documents, diagnostics), diagnostics)
    link(workspace)
    coverage = build_coverage(workspace)
    verification = []
    for document in documents.values():
        for block in document.blocks:
            if block.kind == "Check":
                verification.append(verify_check(workspace, block))
            elif block.kind == "Invariant":
                verification.append(Verification(block, "UNKNOWN", "Invariant proof is not implemented."))
    return Report(workspace, coverage, verification)


def display_path(path: Path) -> str:
    return os.path.relpath(path, Path.cwd())


def display_id(workspace: Workspace, block: Block) -> str:
    doc_id = workspace.documents[block.path].source.metadata.get("doc_id")
    label = block.anchor or f"line-{block.line}"
    return f"{doc_id}:{label}" if isinstance(doc_id, str) else f"{display_path(block.path)}:{label}"


def print_report(report: Report) -> None:
    print("Norma offline checker (supported subset only; not an Assay pipeline or security check)")
    for item in report.workspace.diagnostics:
        span = json.dumps(item.span, ensure_ascii=False)
        print(
            f"- [{item.severity}] {item.code} | file:{display_path(item.path)} | "
            f"anchor:[{item.anchor or 'DOC'}] | span:{span} | line:{item.line}"
        )
        print(f"  Message: {item.message}")
        if item.fix:
            print(f"  Fix: {item.fix}")
    print("\nTraceability (references only, not verification):")
    if not report.coverage:
        print("  No anchored rules or invariants.")
    for rule, checks in report.coverage.items():
        linked = ", ".join(f"[{display_id(report.workspace, check)}]" for check in checks) or "no Check"
        print(f"  [{display_id(report.workspace, rule)}] -> {linked}")
    print("\nIndependent verification (bounded decimal model only; not a proof of the document):")
    if not report.verification:
        print("  No checks or invariants to evaluate.")
    for result in report.verification:
        print(f"  [{display_id(report.workspace, result.block)}] {result.status}: {result.detail}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path, help="Local Norma Markdown entry document")
    args = parser.parse_args()
    try:
        report = check_file(args.document)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        print(f"[ERROR] PARSE-SYNTAX-ERR: {exc}", file=sys.stderr)
        return 1
    print_report(report)
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
