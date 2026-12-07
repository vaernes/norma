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
LOWER_MODALITY = re.compile(r"\b(?:must|shall|should|will|cannot|may[ \t]+not)\b")
NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)"
NUMERIC_AMOUNT = rf"({NUMBER})(?:[ \t]+(?P<unit>[A-Za-z][A-Za-z0-9._/-]*|%)|(?P<percent>%))?"
QUANTITY = re.compile(rf"({NUMBER})(%?)")
TABLE_COMPARISON = re.compile(rf"(<=|>=|==|<|>)[ \t]*({NUMBER})(%?)")
TABLE_GIVEN = re.compile(rf"^  Given \[\[([^\[\]\r\n]+)\]\] = ({NUMBER})(%?)$")
TABLE_THEN = re.compile(rf"^  Then \[\[([^\[\]\r\n]+)\]\] = ({NUMBER})(%?)$")
NUMERIC_RULE = re.compile(
    rf"^\s*\[@([^\[\]\r\n]+)\]\s+MUST\s+\[\[([^\[\]\r\n]+)\]\]"
    rf"\s*(<=|>=|==|!=|<|>)\s*{NUMERIC_AMOUNT}\s*$"
)
NUMERIC_INVARIANT = re.compile(
    rf"^\s*\[\[([^\[\]\r\n]+)\]\]\s+MUST\s+(<=|>=|==|!=|<|>)\s*{NUMERIC_AMOUNT}\s*$"
)
CLOSED_RANGE = re.compile(rf"\[[ \t]*({NUMBER})[ \t]*,[ \t]*({NUMBER})[ \t]*\]")
NUMERIC_GIVEN = re.compile(rf"^  Given \[\[([^\[\]\r\n]+)\]\] = {NUMERIC_AMOUNT}$")
NUMERIC_AND = re.compile(rf"^  And \[\[([^\[\]\r\n]+)\]\] = {NUMERIC_AMOUNT}$")
MODE_WHEN = re.compile(r"^  When: \[\[([A-Za-z][A-Za-z0-9 _-]*)\]\] is ([A-Za-z][A-Za-z0-9_-]*)$")
MODE_GIVEN = re.compile(r"^  Given \[\[([A-Za-z][A-Za-z0-9 _-]*)\]\] is ([A-Za-z][A-Za-z0-9_-]*)$")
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


@dataclass(frozen=True)
class TraceRelation:
    source: Block
    line: int
    relation: str
    reference: str
    status: str
    target: Block | None


@dataclass(frozen=True)
class Bound:
    value: Decimal
    inclusive: bool


@dataclass(frozen=True)
class Interval:
    lower: Bound | None = None
    upper: Bound | None = None

    def contains(self, value: Decimal) -> bool:
        if self.lower and (value < self.lower.value or (value == self.lower.value and not self.lower.inclusive)):
            return False
        if self.upper and (value > self.upper.value or (value == self.upper.value and not self.upper.inclusive)):
            return False
        return True


@dataclass
class Report:
    workspace: Workspace
    coverage: dict[Block, list[Block]]
    verification: list[Verification]

    @property
    def failed(self) -> bool:
        return any(item.severity == "ERROR" for item in self.workspace.diagnostics) or any(
            result.status != ("PROVED" if result.block.kind == "Invariant" else "PASS")
            for result in self.verification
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


def lint_workspace(workspace: Workspace) -> None:
    for document in workspace.documents.values():
        status = document.source.metadata.get("status", "draft")
        for block in document.blocks:
            if block.kind == "Open" and isinstance(status, str) and status in {"active", "draft", "review"}:
                active = status == "active"
                workspace.diagnostics.append(diagnostic(
                    block, "LINT-OPEN-ERR" if active else "LINT-OPEN-WARN",
                    "Unresolved Open block in an active document." if active else "Unresolved Open block.",
                    "Resolve the open item before activating the document.",
                    "ERROR" if active else "WARN",
                ))
            if block.kind not in {"Rule", "Invariant", "Exception", "Procedure"}:
                continue
            text = TOKEN.sub(lambda match: blank(match.group()), block.visible)
            for match in LOWER_MODALITY.finditer(text):
                line = block.line + text.count("\n", 0, match.start())
                workspace.diagnostics.append(Diagnostic(
                    "WARN", "LINT-MODAL-WARN", block.path, line, block.anchor, match.group(),
                    "Lowercase modality in a normative block is ambiguous.",
                    "Review the wording and choose the intended uppercase modality.",
                ))


def build_coverage(workspace: Workspace, *, include_tables: bool = False) -> dict[Block, list[Block]]:
    kinds = {"Rule", "Invariant"} | ({"Table"} if include_tables else set())
    coverage = {
        block: [] for document in workspace.documents.values() for block in document.blocks
        if block.kind in kinds and block.anchor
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


def tighter_lower(first: Bound | None, second: Bound | None) -> Bound | None:
    if first is None:
        return second
    if second is None:
        return first
    if second.value > first.value or (second.value == first.value and not second.inclusive):
        return second
    return first


def tighter_upper(first: Bound | None, second: Bound | None) -> Bound | None:
    if first is None:
        return second
    if second is None:
        return first
    if second.value < first.value or (second.value == first.value and not second.inclusive):
        return second
    return first


def interval_nonempty(interval: Interval) -> bool:
    if interval.lower is None or interval.upper is None:
        return True
    return interval.lower.value < interval.upper.value or (
        interval.lower.value == interval.upper.value
        and interval.lower.inclusive
        and interval.upper.inclusive
    )


def parse_interval(condition: str, suffix: str) -> Interval | None:
    lower = upper = None
    for comparison in re.split(r"[ \t]+and[ \t]+", condition):
        match = TABLE_COMPARISON.fullmatch(comparison.strip())
        if not match or match.group(3) != suffix:
            return None
        operation, number = match.group(1), Decimal(match.group(2))
        if operation in {">", ">=", "=="}:
            lower = tighter_lower(lower, Bound(number, operation != ">"))
        if operation in {"<", "<=", "=="}:
            upper = tighter_upper(upper, Bound(number, operation != "<"))
    return Interval(lower, upper)


def table_cells(line: str) -> list[str] | None:
    match = re.fullmatch(r"  \|(.*)\|[ \t]*", line)
    if not match:
        return None
    cells = [cell.strip() for cell in match.group(1).split("|")]
    return cells if len(cells) == 2 else None


def table_term_unit(term: Block, allow_formula: bool) -> tuple[bool, str | None]:
    allowed = {"Unit", "Aliases"} | ({"Formula"} if allow_formula else set())
    seen: set[str] = set()
    unit = None
    for line in term.visible.splitlines()[1:]:
        attribute = re.match(r"^  ([A-Za-z][A-Za-z0-9-]*):[ \t]*(.*)$", line)
        if not attribute:
            continue
        name, value = attribute.group(1), attribute.group(2).strip()
        if name not in allowed or name in seen or not value:
            return False, None
        seen.add(name)
        if name == "Unit":
            unit = value
    return True, unit


def verify_table(
    workspace: Workspace, check: Block, table: Block, lines: list[str], scope: frozenset[Path],
) -> Verification:
    def unknown(reason: str) -> Verification:
        return Verification(check, "UNKNOWN", f"{reason}; no table verification was performed.")

    given = TABLE_GIVEN.fullmatch(lines[2])
    then = TABLE_THEN.fullmatch(lines[3])
    if not given or not then or not table.anchor or not table.header:
        return unknown("The scenario is outside the supported numeric table model")
    if any(
        block.kind == "Amend"
        for path in scope for block in workspace.documents[path].blocks
    ):
        return unknown("Amendments in scope are not supported")

    inputs = field_values(table, "Inputs")
    outputs = field_values(table, "Outputs")
    modes = field_values(table, "Match")
    if len(inputs) != 1 or len(outputs) != 1 or len(modes) > 1:
        return unknown("The table must have one input, one output, and at most one match mode")
    input_token = TERM.fullmatch(inputs[0].strip())
    output_token = TERM.fullmatch(outputs[0].strip())
    mode = modes[0].strip() if modes else "unique"
    if not input_token or not output_token or mode not in {"unique", "first-match"}:
        return unknown("The table's input, output, or match mode is unsupported")
    input_terms = workspace.resolve(table.path, "term", input_token.group(1))
    output_terms = workspace.resolve(table.path, "term", output_token.group(1))
    if (
        len(input_terms) != 1 or len(output_terms) != 1 or input_terms == output_terms
        or workspace.resolve(check.path, "term", given.group(1)) != input_terms
        or workspace.resolve(check.path, "term", then.group(1)) != output_terms
    ):
        return unknown("The table and scenario must resolve to the same distinct input and output terms")
    input_supported, input_unit = table_term_unit(input_terms[0], allow_formula=True)
    output_supported, output_unit = table_term_unit(output_terms[0], allow_formula=False)
    input_suffix, output_suffix = given.group(3), then.group(3)
    if (
        not input_supported or not output_supported
        or (input_suffix == "%" and input_unit != "percent")
        or (output_suffix == "%" and output_unit != "percent")
    ):
        return unknown("The term definitions or units are unsupported")

    rows = []
    for line in table.visible.splitlines()[1:]:
        if re.fullmatch(r"  (?:Match|Inputs|Outputs):[ \t]*.*", line) and not rows:
            continue
        cells = table_cells(line)
        if cells is None:
            return unknown("The table contains unsupported attributes or rows")
        rows.append(cells)
    if len(rows) < 3 or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1]):
        return unknown("The table requires a two-column header, separator, and data row")
    header_input = TERM.fullmatch(rows[0][0])
    header_output = TERM.fullmatch(rows[0][1])
    if (
        not header_input or not header_output
        or workspace.resolve(table.path, "term", header_input.group(1)) != input_terms
        or workspace.resolve(table.path, "term", header_output.group(1)) != output_terms
    ):
        return unknown("The table headers must identify its input and output terms")

    parsed_rows: list[tuple[Interval, Decimal]] = []
    for index, (condition, output) in enumerate(rows[2:], 1):
        interval = parse_interval(condition, input_suffix)
        quantity = QUANTITY.fullmatch(output)
        if not interval or not quantity or quantity.group(2) != output_suffix:
            return unknown(f"Table row {index} contains an unsupported condition, output, or unit")
        if not interval_nonempty(interval):
            return unknown(f"Table row {index} has an empty condition")
        parsed_rows.append((interval, Decimal(quantity.group(1))))

    if mode == "unique":
        for index, (interval, _) in enumerate(parsed_rows):
            for other_index in range(index + 1, len(parsed_rows)):
                other = parsed_rows[other_index][0]
                intersection = Interval(
                    tighter_lower(interval.lower, other.lower),
                    tighter_upper(interval.upper, other.upper),
                )
                if interval_nonempty(intersection):
                    return unknown(f"Unique table rows {index + 1} and {other_index + 1} overlap")

    value = Decimal(given.group(2))
    matches = [(index, output) for index, (interval, output) in enumerate(parsed_rows, 1) if interval.contains(value)]
    if not matches:
        return unknown("No table row matches the supplied input")
    row, actual = matches[0]
    expected = Decimal(then.group(2))
    status = "PASS" if actual == expected else "FAIL"
    detail = (
        f"Table [{table.anchor}] ({mode}): {value}{input_suffix} matched row {row} "
        f"and produced {actual}{output_suffix}; expected {expected}{output_suffix}."
    )
    return Verification(check, status, detail)


def numeric_rule_parts(rule: Block) -> tuple[re.Match[str], re.Match[str] | None] | None:
    expression = NUMERIC_RULE.fullmatch(rule.header)
    lines = rule.visible.splitlines()
    if not expression or len(lines) not in {1, 2}:
        return None
    condition = MODE_WHEN.fullmatch(lines[1]) if len(lines) == 2 else None
    if len(lines) == 2 and condition is None:
        return None
    return expression, condition


def term_attributes_supported(term: Block, allowed: set[str]) -> bool:
    seen: set[str] = set()
    for line in term.visible.splitlines()[1:]:
        attribute = re.match(r"^  ([A-Za-z][A-Za-z0-9-]*):[ \t]*(.*)$", line)
        if attribute:
            name, value = attribute.group(1), attribute.group(2).strip()
            if name not in allowed or name in seen or not value:
                return False
            seen.add(name)
    return True


def numeric_unit_matches(expression: re.Match[str], term: Block) -> bool:
    unit = expression.group("unit") or expression.group("percent")
    if not unit:
        return True
    expected = "percent" if unit == "%" else unit
    declared = field_values(term, "Unit")
    return len(declared) == 1 and declared[0].strip() == expected


def invariant_model_term(workspace: Workspace, invariant: Block) -> Block | None:
    expression = NUMERIC_INVARIANT.fullmatch(invariant.header)
    if not expression or not invariant.anchor or len(invariant.visible.splitlines()) != 1:
        return None
    resolved = workspace.resolve(invariant.path, "term", expression.group(1))
    if (len(resolved) != 1 or not term_attributes_supported(resolved[0], {"Range", "Unit", "Aliases"})
            or not numeric_unit_matches(expression, resolved[0])):
        return None
    ranges = field_values(resolved[0], "Range")
    bounds = CLOSED_RANGE.fullmatch(ranges[0].strip()) if len(ranges) == 1 else None
    if not bounds or Decimal(bounds.group(1)) > Decimal(bounds.group(2)):
        return None
    return resolved[0]


def independent_numeric_rules(workspace: Workspace, rules: list[Block]) -> bool:
    terms: set[Block] = set()
    modes: set[Block] = set()
    for rule in rules:
        parts = numeric_rule_parts(rule)
        if parts is None:
            return False
        expression, condition = parts
        actors = workspace.resolve(rule.path, "actor", expression.group(1))
        resolved = workspace.resolve(rule.path, "term", expression.group(2))
        if len(actors) != 1 or len(resolved) != 1 or resolved[0] in terms:
            return False
        if (not term_attributes_supported(resolved[0], {"Unit", "Aliases"})
                or not numeric_unit_matches(expression, resolved[0])):
            return False
        terms.add(resolved[0])
        if condition:
            mode = workspace.resolve(rule.path, "term", condition.group(1))
            if len(mode) != 1 or not term_attributes_supported(mode[0], {"Aliases"}):
                return False
            modes.add(mode[0])
    return bool(rules) and not terms.intersection(modes)


def independent_mixed_numeric_models(workspace: Workspace, blocks: list[Block]) -> bool:
    allowed = {"Frontmatter", "Raw", "Heading", "Note", "Define", "Actor", "Rule", "Invariant", "Check", "Target"}
    if any(block.kind not in allowed for block in blocks):
        return False
    if any(
        key in workspace.documents[path].source.metadata
        for path in {block.path for block in blocks} for key in ("profile", "profiles", "precedence")
    ):
        return False
    norms = [block for block in blocks if block.kind in {"Rule", "Invariant"}]
    if not any(block.kind == "Rule" for block in norms) or not any(block.kind == "Invariant" for block in norms):
        return False
    terms: set[Block] = set()
    modes: set[Block] = set()
    for norm in norms:
        if not norm.anchor:
            return False
        if norm.kind == "Rule":
            parts = numeric_rule_parts(norm)
            if parts is None:
                return False
            expression, condition = parts
            if len(workspace.resolve(norm.path, "actor", expression.group(1))) != 1:
                return False
            if condition:
                mode = workspace.resolve(norm.path, "term", condition.group(1))
                if len(mode) != 1 or not term_attributes_supported(mode[0], {"Aliases"}):
                    return False
                modes.add(mode[0])
            term_name = expression.group(2)
            allowed_attributes = {"Unit", "Aliases"}
        else:
            term = invariant_model_term(workspace, norm)
            if term is None or term in terms:
                return False
            terms.add(term)
            continue
        resolved = workspace.resolve(norm.path, "term", term_name)
        if len(resolved) != 1 or resolved[0] in terms:
            return False
        term = resolved[0]
        if not term_attributes_supported(term, allowed_attributes) or not numeric_unit_matches(expression, term):
            return False
        terms.add(term)
    return not terms.intersection(modes) and sum(block.kind == "Define" for block in blocks) == len(terms | modes)


def verify_check(workspace: Workspace, check: Block) -> Verification:
    unknown = "Outside the supported numeric models; no verification was performed."
    scope = workspace.scopes[workspace.entry] | workspace.scopes[check.path]
    if any(
        item.severity == "ERROR" and item.path in scope
        for item in workspace.diagnostics
    ):
        return Verification(check, "UNKNOWN", "Input has errors; no verification was performed.")
    lines = check.visible.splitlines()
    references = verifies(check)
    if not check.anchor or len(lines) not in {4, 5} or references is None or len(references) != 1:
        return Verification(check, "UNKNOWN", unknown)
    targets = workspace.resolve(check.path, "id", references[0])
    if len(targets) != 1:
        return Verification(check, "UNKNOWN", unknown)
    if targets[0].kind == "Table":
        if len(lines) != 4:
            return Verification(check, "UNKNOWN", unknown)
        return verify_table(workspace, check, targets[0], lines, scope)
    if targets[0].kind != "Rule":
        return Verification(check, "UNKNOWN", unknown)
    rule = targets[0]
    parts = numeric_rule_parts(rule)
    if parts is None:
        return Verification(check, "UNKNOWN", unknown)
    expression, condition = parts
    if condition:
        if len(lines) != 5:
            return Verification(check, "UNKNOWN", unknown)
        mode_given = MODE_GIVEN.fullmatch(lines[2])
        given = NUMERIC_AND.fullmatch(lines[3])
        then = NUMERIC_THEN.fullmatch(lines[4])
        modes = workspace.resolve(rule.path, "term", condition.group(1))
        observed_modes = workspace.resolve(check.path, "term", mode_given.group(1)) if mode_given else []
        if (len(modes) != 1 or observed_modes != modes or mode_given is None
                or mode_given.group(2) != condition.group(2)
                or not term_attributes_supported(modes[0], {"Aliases"})):
            return Verification(check, "UNKNOWN", unknown)
    else:
        if len(lines) != 4:
            return Verification(check, "UNKNOWN", unknown)
        given = NUMERIC_GIVEN.fullmatch(lines[2])
        then = NUMERIC_THEN.fullmatch(lines[3])
    if not given or not then or then.group(1) != references[0]:
        return Verification(check, "UNKNOWN", unknown)
    scope_blocks = [
        block for path in scope for block in workspace.documents[path].blocks
    ]
    rules = [block for block in scope_blocks if block.kind == "Rule"]
    invariants = [block for block in scope_blocks if block.kind == "Invariant"]
    unsupported = {"Exception", "Amend", "State", "Procedure", "Table"}
    if rule not in rules or any(block.kind in unsupported for block in scope_blocks):
        return Verification(check, "UNKNOWN", unknown)
    if invariants and not independent_mixed_numeric_models(workspace, scope_blocks):
        return Verification(check, "UNKNOWN", unknown)
    if len(rules) > 1 and not invariants and (
        any(block.kind not in {
            "Frontmatter", "Raw", "Heading", "Note", "Define", "Actor", "Rule", "Check", "Target",
        } for block in scope_blocks)
        or any(
            key in workspace.documents[path].source.metadata
            for path in scope for key in ("profile", "profiles", "precedence")
        )
        or not independent_numeric_rules(workspace, rules)
    ):
        return Verification(check, "UNKNOWN", unknown)
    if expression.group(2) != given.group(1):
        return Verification(check, "UNKNOWN", unknown)
    actor = workspace.resolve(rule.path, "actor", expression.group(1))
    rule_terms = workspace.resolve(rule.path, "term", expression.group(2))
    check_terms = workspace.resolve(check.path, "term", given.group(1))
    if len(actor) != 1 or len(rule_terms) != 1 or check_terms != rule_terms:
        return Verification(check, "UNKNOWN", unknown)
    if condition and modes == rule_terms:
        return Verification(check, "UNKNOWN", unknown)
    if not term_attributes_supported(rule_terms[0], {"Unit", "Aliases"}):
        return Verification(check, "UNKNOWN", unknown)
    if not numeric_unit_matches(given, rule_terms[0]) or not numeric_unit_matches(expression, rule_terms[0]):
        return Verification(check, "UNKNOWN", "An explicit unit does not match the term's declared unit.")
    given_unit = given.group("unit") or given.group("percent")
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
    if given_unit:
        detail += f" Explicit unit: {given_unit}."
    bound_unit = expression.group("unit") or expression.group("percent")
    if bound_unit:
        detail += f" Bound unit: {bound_unit}."
    if condition:
        detail = f"Assumed [[{condition.group(1)}]] is {condition.group(2)}. {detail}"
    return Verification(check, status, detail)


def independent_invariant_models(workspace: Workspace, blocks: list[Block], invariants: list[Block]) -> bool:
    definitions = [block for block in blocks if block.kind == "Define"]
    if not invariants or len(definitions) != len(invariants):
        return False
    terms: set[Block] = set()
    for invariant in invariants:
        term = invariant_model_term(workspace, invariant)
        if term is None or term in terms:
            return False
        terms.add(term)
    return True


def verify_invariant(workspace: Workspace, invariant: Block) -> Verification:
    unknown = "Outside the supported closed-range invariant model; no proof was performed."
    scope = workspace.scopes[workspace.entry] | workspace.scopes[invariant.path]
    if any(item.severity == "ERROR" and item.path in scope for item in workspace.diagnostics):
        return Verification(invariant, "UNKNOWN", "Input has errors; no proof was performed.")
    if any(
        key in workspace.documents[path].source.metadata
        for path in scope for key in ("profile", "profiles", "precedence")
    ):
        return Verification(invariant, "UNKNOWN", unknown)
    allowed = {"Frontmatter", "Raw", "Heading", "Note", "Define", "Actor", "Check", "Target", "Invariant"}
    blocks = [block for path in scope for block in workspace.documents[path].blocks]
    invariants = [block for block in blocks if block.kind == "Invariant"]
    rules = [block for block in blocks if block.kind == "Rule"]
    if rules and not independent_mixed_numeric_models(workspace, blocks):
        return Verification(invariant, "UNKNOWN", unknown)
    if rules:
        allowed.add("Rule")
    if (
        not invariant.anchor or len(invariant.visible.splitlines()) != 1
        or any(block.kind not in allowed for block in blocks)
        or (not rules and len(invariants) == 1 and sum(block.kind == "Define" for block in blocks) != 1)
        or (not rules and len(invariants) > 1 and not independent_invariant_models(workspace, blocks, invariants))
    ):
        return Verification(invariant, "UNKNOWN", unknown)
    expression = NUMERIC_INVARIANT.fullmatch(invariant.header)
    if not expression:
        return Verification(invariant, "UNKNOWN", unknown)
    terms = workspace.resolve(invariant.path, "term", expression.group(1))
    if len(terms) != 1:
        return Verification(invariant, "UNKNOWN", unknown)
    seen: set[str] = set()
    for line in terms[0].visible.splitlines()[1:]:
        attribute = re.match(r"^  ([A-Za-z][A-Za-z0-9-]*):[ \t]*(.*)$", line)
        if attribute:
            name, value = attribute.group(1), attribute.group(2).strip()
            if name not in {"Range", "Unit", "Aliases"} or name in seen or not value:
                return Verification(invariant, "UNKNOWN", unknown)
            seen.add(name)
    if not numeric_unit_matches(expression, terms[0]):
        return Verification(invariant, "UNKNOWN", "The invariant unit does not match the term's declared unit.")
    ranges = field_values(terms[0], "Range")
    bounds = CLOSED_RANGE.fullmatch(ranges[0].strip()) if len(ranges) == 1 else None
    if not bounds:
        return Verification(invariant, "UNKNOWN", unknown)
    lower, upper = Decimal(bounds.group(1)), Decimal(bounds.group(2))
    if lower > upper:
        return Verification(invariant, "UNKNOWN", "The declared range is empty; no proof was performed.")
    operation, limit = expression.group(2), Decimal(expression.group(3))
    counterexample: Decimal | None = None
    if operation == "<" and upper >= limit:
        counterexample = upper
    elif operation == "<=" and upper > limit:
        counterexample = upper
    elif operation == ">" and lower <= limit:
        counterexample = lower
    elif operation == ">=" and lower < limit:
        counterexample = lower
    elif operation == "==":
        if lower != limit:
            counterexample = lower
        elif upper != limit:
            counterexample = upper
    elif operation == "!=" and lower <= limit <= upper:
        counterexample = limit
    model = f"Closed decimal model [[{expression.group(1)}]] in [{lower}, {upper}]"
    bound_unit = expression.group("unit") or expression.group("percent")
    if bound_unit:
        model += f" (bound unit: {bound_unit})"
    if counterexample is None:
        return Verification(invariant, "PROVED", f"{model}: every value satisfies {operation} {limit}.")
    satisfies = {
        "<": counterexample < limit,
        "<=": counterexample <= limit,
        "==": counterexample == limit,
        "!=": counterexample != limit,
        ">=": counterexample >= limit,
        ">": counterexample > limit,
    }[operation]
    if not lower <= counterexample <= upper or satisfies:
        return Verification(invariant, "UNKNOWN", "The proposed counterexample could not be reproduced.")
    return Verification(invariant, "VIOLATED", f"{model}: counterexample {counterexample} violates {operation} {limit}.")


def parse_sources(sources: dict[Path, Document], diagnostics: list[Diagnostic]) -> dict[Path, ParsedDocument]:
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
    return documents


def link_sources(
    entry: Path, sources: dict[Path, Document], documents: dict[Path, ParsedDocument],
    diagnostics: list[Diagnostic],
) -> Workspace:
    scopes = scopes_for(sources, diagnostics)
    workspace = Workspace(entry, documents, scopes, build_symbols(documents, diagnostics), diagnostics)
    link(workspace)
    return workspace


def verify_workspace(workspace: Workspace) -> list[Verification]:
    verification = []
    for document in workspace.documents.values():
        for block in document.blocks:
            if block.kind == "Check":
                verification.append(verify_check(workspace, block))
            elif block.kind == "Invariant":
                verification.append(verify_invariant(workspace, block))
    return verification


def check_sources(entry: Path, sources: dict[Path, Document]) -> Report:
    diagnostics: list[Diagnostic] = []
    documents = parse_sources(sources, diagnostics)
    workspace = link_sources(entry, sources, documents, diagnostics)
    lint_workspace(workspace)
    coverage = build_coverage(workspace)
    return Report(workspace, coverage, verify_workspace(workspace))


def check_file(entry: Path) -> Report:
    entry = entry.resolve()
    return check_sources(entry, collect_closure(entry))


def display_path(path: Path) -> str:
    return os.path.relpath(path, Path.cwd())


def display_id(workspace: Workspace, block: Block) -> str:
    doc_id = workspace.documents[block.path].source.metadata.get("doc_id")
    label = block.anchor or f"line-{block.line}"
    return f"{doc_id}:{label}" if isinstance(doc_id, str) else f"{display_path(block.path)}:{label}"


def traceability_relations(workspace: Workspace) -> list[TraceRelation]:
    relations: list[TraceRelation] = []
    for path in sorted(workspace.documents):
        for block in workspace.documents[path].blocks:
            for offset, line in enumerate(block.visible.splitlines()[1:], 1):
                match = re.fullmatch(r"  (Cites|Refines|Satisfies):[ \t]*(.*)", line)
                if not match:
                    continue
                name, value = match.groups()
                references = token_list(value, REFERENCE)
                if not references:
                    workspace.diagnostics.append(Diagnostic(
                        "ERROR", "LINK-RELATION-ERR", path, block.line + offset, block.anchor, line,
                        f"{name} requires a comma-separated list of references.",
                    ))
                    relations.append(TraceRelation(block, block.line + offset, name, value, "invalid", None))
                    continue
                for reference in references:
                    targets = workspace.resolve(path, "id", reference)
                    status = "resolved" if len(targets) == 1 else "unresolved" if not targets else "ambiguous"
                    relations.append(TraceRelation(
                        block, block.line + offset, name, reference, status,
                        targets[0] if len(targets) == 1 else None,
                    ))
    return relations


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
    print("\nIndependent verification (bounded numeric models only; not a proof of the document):")
    if not report.verification:
        print("  No checks or invariants to evaluate.")
    for result in report.verification:
        print(f"  [{display_id(report.workspace, result.block)}] {result.status}: {result.detail}")


def block_record(workspace: Workspace, block: Block) -> dict[str, object]:
    doc_id = workspace.documents[block.path].source.metadata.get("doc_id")
    return {
        "file": display_path(block.path),
        "line": block.line,
        "doc_id": doc_id if isinstance(doc_id, str) else None,
        "anchor": block.anchor,
        "kind": block.kind,
    }


def json_report(report: Report) -> dict[str, object]:
    return {
        "schema_version": 1,
        "entry": display_path(report.workspace.entry),
        "failed": report.failed,
        "diagnostics": [
            {
                "severity": item.severity, "code": item.code, "file": display_path(item.path),
                "line": item.line, "anchor": item.anchor, "span": item.span,
                "message": item.message, "fix": item.fix,
            }
            for item in report.workspace.diagnostics
        ],
        "coverage": [
            {
                **block_record(report.workspace, rule),
                "checks": [block_record(report.workspace, check) for check in checks],
            }
            for rule, checks in report.coverage.items()
        ],
        "verification": [
            {**block_record(report.workspace, result.block), "status": result.status, "detail": result.detail}
            for result in report.verification
        ],
    }


def json_input_error(entry: Path, exc: Exception) -> dict[str, object]:
    path = display_path(entry)
    return {
        "schema_version": 1,
        "entry": path,
        "failed": True,
        "diagnostics": [{
            "severity": "ERROR", "code": "PARSE-SYNTAX-ERR", "file": path,
            "line": None, "anchor": None, "span": "", "message": str(exc), "fix": "",
        }],
        "coverage": [],
        "verification": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format (default: text)")
    parser.add_argument("--traceability", action="store_true", help="Inventory Cites, Refines, and Satisfies references")
    parser.add_argument("document", type=Path, help="Local Norma Markdown entry document")
    args = parser.parse_args()
    try:
        report = check_file(args.document)
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        if args.format == "json":
            payload = json_input_error(args.document, exc)
            if args.traceability:
                payload["relations"] = []
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"[ERROR] PARSE-SYNTAX-ERR: {exc}", file=sys.stderr)
        return 1
    relations = traceability_relations(report.workspace) if args.traceability else None
    if relations is not None:
        report.verification = verify_workspace(report.workspace)
    if args.format == "json":
        payload = json_report(report)
        if relations is not None:
            payload["relations"] = [
                {
                    "source": block_record(report.workspace, item.source),
                    "line": item.line, "relation": item.relation, "reference": item.reference,
                    "status": item.status,
                    "target": block_record(report.workspace, item.target) if item.target else None,
                }
                for item in relations
            ]
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_report(report)
        if relations is not None:
            print("\nRelationship inventory (references only; not verification or a completeness assessment):")
            if not relations:
                print("  No Cites, Refines, or Satisfies fields.")
            for item in relations:
                target = f"[{display_id(report.workspace, item.target)}]" if item.target else json.dumps(item.reference, ensure_ascii=False)
                print(f"  [{display_id(report.workspace, item.source)}] {item.relation} {target} ({item.status}; line {item.line})")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
