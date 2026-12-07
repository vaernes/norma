#!/usr/bin/env python3
"""
Norma / Assay — Stage 0 Deterministic Security Preflight Gate (Non-AI).
Implements references/preflight.tool.md against references/language.spec.md v1.0.

Usage:
    NORMA_AI_RUNTIME=air-gapped-only python3 scripts/preflight.py assets/examples/telem-gw-01.norma.md
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from urllib.parse import urlsplit

import yaml

RUNTIME_RANK = {
    "none": -1,
    "any": 0,
    "private-tenant": 1,
    "air-gapped-only": 2,
    "human-only": 99,
}
ACTIVE_RUNTIMES = frozenset({"none", "any", "private-tenant", "air-gapped-only"})


@dataclass(frozen=True)
class Level:
    rank: int
    runtime: str


@dataclass(frozen=True)
class Scheme:
    identifier: str
    source: Path
    levels: dict[str, Level]
    caveats: frozenset[str]


@dataclass(frozen=True)
class Document:
    path: Path
    data: bytes
    metadata: dict
    body: str


@dataclass(frozen=True)
class Assessment:
    documents: Mapping[Path, Document]
    high_water: dict[str, tuple[Scheme, str, set[str]]]
    diagnostics: tuple[str, ...]
    required_runtime: str


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        self.flatten_mapping(node)
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValueError("YAML mapping keys must be strings")
            if key in mapping:
                raise ValueError(f"Duplicate YAML key: {key}")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if text.lstrip(" \t\r\n").startswith("\ufeff"):
        raise ValueError("UTF-8 BOM is not permitted")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        first_content = next((line.strip() for line in lines if line.strip()), "")
        if first_content == "---" or re.match(r"^---(?:\s|#)", first_content):
            raise ValueError("Frontmatter must start with an exact delimiter on line 1")
        return {}, text
    if lines[0] != "---":
        raise ValueError("The opening frontmatter delimiter must be on line 1")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("Unterminated YAML frontmatter")

    meta = yaml.load("\n".join(lines[1:end_idx]), Loader=UniqueKeyLoader)
    if meta is None:
        meta = {}
    if not isinstance(meta, dict):
        raise ValueError("YAML frontmatter must be a mapping")
    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def local_reference(reference: str, base_dir: Path) -> tuple[Path, str]:
    parsed = urlsplit(reference)
    if parsed.scheme or parsed.netloc or parsed.query or not parsed.path:
        raise ValueError(f"Only local file references are supported: {reference}")
    return (base_dir / parsed.path).resolve(), parsed.fragment


def string_list(value: object, description: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValueError(f"{description} must be a list of non-empty strings")
    return value


def scheme_references(metadata: dict, path: Path) -> dict[str, str]:
    if "classification_scheme" in metadata and "classification_schemes" in metadata:
        raise ValueError(f"{path}: use classification_scheme or classification_schemes, not both")
    if "classification_scheme" in metadata:
        value = metadata["classification_scheme"]
        if not isinstance(value, str) or not value:
            raise ValueError(f"{path}: classification_scheme must be a file reference")
        return {"": value}
    if "classification_schemes" not in metadata:
        return {}
    value = metadata["classification_schemes"]
    if not isinstance(value, dict) or not value:
        raise ValueError(f"{path}: classification_schemes must be a non-empty mapping")
    for alias, reference in value.items():
        if not isinstance(alias, str) or not re.fullmatch(r"[A-Z][A-Z0-9-]*", alias):
            raise ValueError(f"{path}: invalid classification scheme namespace {alias!r}")
        if not isinstance(reference, str) or not reference:
            raise ValueError(f"{path}: classification scheme references must be strings")
    return value


def profile_default_imports(body: str, path: Path) -> list[str]:
    lines = body.splitlines()
    references: list[str] = []
    in_profile = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if re.match(r"^(?:\[[A-Z][A-Z0-9-]*\]\s+)?Profile:", line):
            in_profile = True
        elif line and not line[0].isspace():
            in_profile = False
        match = re.match(r"^  Default-Imports:\s*(.*)$", line) if in_profile else None
        if match:
            if match.group(1):
                value = yaml.load(match.group(1), Loader=UniqueKeyLoader)
            else:
                children = []
                index += 1
                while index < len(lines) and (not lines[index].strip() or lines[index].startswith("    ")):
                    if lines[index].strip():
                        children.append(lines[index][2:])
                    index += 1
                index -= 1
                parsed = yaml.load("imports:\n" + "\n".join(children), Loader=UniqueKeyLoader)
                value = parsed["imports"]
            references.extend(string_list(value, f"{path}: Default-Imports"))
        index += 1
    return references


def collect_closure(entry: Path) -> dict[Path, Document]:
    documents: dict[Path, Document] = {}
    visiting: set[Path] = set()

    def walk(path: Path) -> None:
        resolved = path.resolve()
        if resolved in visiting:
            raise ValueError(f"Import cycle detected involving {resolved}")
        if resolved in documents:
            return
        visiting.add(resolved)
        data = resolved.read_bytes()
        metadata, body = parse_frontmatter(data.decode("utf-8"))
        document = Document(resolved, data, metadata, body)
        references: list[str] = []
        if "imports" in metadata:
            references.extend(string_list(metadata["imports"], f"{resolved}: imports"))
        if "profile" in metadata:
            profile = metadata["profile"]
            if not isinstance(profile, str) or not profile:
                raise ValueError(f"{resolved}: profile must be a file reference")
            references.append(profile)
        references.extend(scheme_references(metadata, resolved).values())
        references.extend(profile_default_imports(body, resolved))
        for reference in references:
            child, _ = local_reference(reference, resolved.parent)
            walk(child)
        visiting.remove(resolved)
        documents[resolved] = document

    walk(entry)
    return documents


def parse_scheme(document: Document, match: re.Match[str]) -> Scheme:
    remaining = document.body[match.end() :]
    next_block = re.search(r"(?m)^(?=\S)", remaining)
    block = remaining[: next_block.start()] if next_block else remaining
    identifier = match.group(1)
    levels: dict[str, Level] = {}
    ranks: set[int] = set()
    level_re = re.compile(
        r" {4}(\d+):[ ]*([^|]+?)[ ]*\|[ ]*Mark:[ ]*([^|]+?)[ ]*"
        r"\|[ ]*AI-Runtime:[ ]*([a-z-]+)(?:[ ]*\|.*)?[ ]*"
    )
    in_levels = False
    seen_levels = False
    for line in block.splitlines():
        if re.fullmatch(r"  Levels:\s*", line):
            if seen_levels:
                raise ValueError(f"{document.path}: duplicate Levels in scheme '{identifier}'")
            seen_levels = True
            in_levels = True
            continue
        if not in_levels or not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^  [^\d\s]", line):
            in_levels = False
            continue
        row = level_re.fullmatch(line)
        if row is None:
            raise ValueError(f"{document.path}: malformed level in scheme '{identifier}'")
        rank = int(row.group(1))
        name, mark, runtime = (row.group(i).strip() for i in (2, 3, 4))
        if not name or name.startswith(("#", "@")) or any(char in name for char in "[]{}:/|\\") or not mark:
            raise ValueError(f"{document.path}: invalid level in scheme '{identifier}'")
        if name in levels or rank in ranks:
            raise ValueError(f"{document.path}: duplicate level in scheme '{identifier}'")
        if runtime not in RUNTIME_RANK or runtime == "none":
            raise ValueError(f"{document.path}: unknown AI-Runtime '{runtime}'")
        levels[name] = Level(rank, runtime)
        ranks.add(rank)
    if not seen_levels or not levels or sorted(ranks) != list(range(len(ranks))):
        raise ValueError(f"{document.path}: scheme '{identifier}' needs consecutive levels starting at 0")

    caveats: frozenset[str] = frozenset()
    caveat_lines = re.findall(r"(?m)^  Caveats:\s*(.*)$", block)
    if len(caveat_lines) > 1:
        raise ValueError(f"{document.path}: duplicate Caveats in scheme '{identifier}'")
    if caveat_lines:
        value = yaml.load(caveat_lines[0], Loader=UniqueKeyLoader)
        caveats = frozenset(string_list(value, f"{document.path}: Caveats"))
        if any(any(char in caveat for char in ",[]{}:/|") for caveat in caveats):
            raise ValueError(f"{document.path}: invalid caveat in scheme '{identifier}'")
    return Scheme(identifier, document.path, levels, caveats)


def load_classification_scheme(reference: str, base_dir: Path, documents: dict[Path, Document]) -> Scheme:
    path, requested_id = local_reference(reference, base_dir)
    pattern = re.compile(r"(?m)^\[([A-Z][A-Z0-9-]*)\]\s+ClassificationScheme:[^\n]*$")

    def find(current: Path, visited: set[Path]) -> list[Scheme]:
        if current in visited:
            raise ValueError(f"Classification scheme import cycle involving {current}")
        document = documents[current]
        matches = [match for match in pattern.finditer(document.body) if not requested_id or match.group(1) == requested_id]
        if matches:
            return [parse_scheme(document, match) for match in matches]
        imports = string_list(document.metadata["imports"], f"{current}: imports") if "imports" in document.metadata else []
        found: list[Scheme] = []
        for item in imports:
            child, _ = local_reference(item, current.parent)
            found.extend(find(child, visited | {current}))
        return found

    matches = find(path, set())
    if len(matches) != 1:
        raise ValueError(f"ClassificationScheme '{reference}' must resolve to exactly one scheme")
    return matches[0]


def declared_schemes(document: Document, documents: dict[Path, Document]) -> dict[str, Scheme]:
    schemes: dict[str, Scheme] = {}
    for alias, reference in scheme_references(document.metadata, document.path).items():
        scheme = load_classification_scheme(reference, document.path.parent, documents)
        namespace = alias or scheme.identifier
        schemes[namespace] = scheme
    return schemes


def scan_marks(document: Document, schemes: dict[str, Scheme]) -> list[tuple[str, str, set[str], str]]:
    findings: list[tuple[str, str, set[str], str]] = []

    def per_scheme(key: str) -> dict:
        if key not in document.metadata:
            return {}
        value = document.metadata[key]
        if isinstance(value, dict):
            unknown = set(value) - set(schemes)
            if unknown:
                raise ValueError(f"{document.path}: unknown scheme namespaces {sorted(unknown)} in {key}")
            return value
        if len(schemes) != 1:
            raise ValueError(f"{document.path}: {key} requires an unambiguous classification scheme")
        return {next(iter(schemes)): value}

    classifications = per_scheme("classification")
    defaults = per_scheme("default_portion")
    raw_caveats = per_scheme("caveats")
    document_caveats: dict[str, set[str]] = {}
    for alias, value in raw_caveats.items():
        document_caveats[alias] = set(string_list(value, f"{document.path}: caveats for {alias}"))

    def add(alias: str, level: object, caveats: set[str], span: str) -> None:
        if alias not in schemes:
            raise ValueError(f"{document.path}: unknown classification scheme '{alias}' in {span}")
        scheme = schemes[alias]
        if not isinstance(level, str) or level not in scheme.levels:
            raise ValueError(f"{document.path}: unknown classification level {level!r} in {span}")
        combined = caveats | document_caveats.get(alias, set())
        unknown = combined - scheme.caveats
        if unknown:
            raise ValueError(f"{document.path}: unknown caveats {sorted(unknown)} in {span}")
        findings.append((alias, level, combined, span))

    for alias, scheme in schemes.items():
        if alias in classifications:
            add(alias, classifications[alias], set(), f"classification:{alias}")
        default = defaults.get(alias)
        if default is None and alias not in defaults:
            default = next(name for name, level in scheme.levels.items() if level.rank == 0)
        add(alias, default, set(), f"default_portion:{alias}")

    def resolve(label: str, caveats: set[str], span: str, required: bool) -> None:
        label = label.strip()
        if ":" in label:
            alias, level = (part.strip() for part in label.split(":", 1))
            if alias in schemes or required:
                add(alias, level, caveats, span)
            return
        matches = [alias for alias, scheme in schemes.items() if label in scheme.levels]
        if len(matches) > 1:
            raise ValueError(f"{document.path}: ambiguous classification mark {span}")
        if matches:
            add(matches[0], label, caveats, span)
        elif required:
            raise ValueError(f"{document.path}: unknown classification mark {span}")

    def split_mark(value: str) -> tuple[str, set[str]]:
        label, separator, caveat_text = value.partition("//")
        caveats = {item.strip() for item in caveat_text.split(",") if item.strip()}
        if separator and not caveats:
            raise ValueError(f"{document.path}: empty classification caveat")
        return label.strip(), caveats

    if schemes:
        for line in document.body.splitlines():
            prefix = re.match(r"^\s*(?:#{1,6}\s+)?(?:\[[A-Z][A-Z0-9-]*\]\s+)?", line)
            remaining = line[prefix.end() :]
            while True:
                opening = re.match(r"(?:\\\\)*\[", remaining)
                if opening is None:
                    break
                end = remaining.find("]", opening.end())
                if end == -1:
                    raise ValueError(f"{document.path}: unclosed portion mark")
                remaining = remaining[end + 1 :].lstrip()

    bracket_re = re.compile(r"(?<!\\)(?<!\[)(?:\\\\)*\[([^\[\]\n]+)\](?!\])")
    for match in bracket_re.finditer(document.body):
        content = match.group(1).strip()
        if content.startswith(("@", "#")) or content.lower().startswith(("http://", "https://")):
            continue
        line_start = document.body.rfind("\n", 0, match.start()) + 1
        prefix = document.body[line_start : match.start()]
        after_anchor = bool(re.fullmatch(
            r"\s*(?:#{1,6}\s+)?\[[A-Z][A-Z0-9-]*\]\s+(?:\[[^\[\]]+\]\s+)*", prefix
        ))
        at_start = bool(re.fullmatch(r"\s*(?:#{1,6}\s+)?", prefix))
        in_heading = bool(re.fullmatch(r"\s*#{1,6}\s+", prefix))
        remainder = document.body[match.end() :].split("\n", 1)[0].lstrip()
        if in_heading and remainder.startswith("("):
            continue
        ambiguous_heading = bool(schemes and in_heading and not remainder.startswith("["))
        label, caveats = split_mark(content)
        qualified = ":" in label and bool(re.fullmatch(r"[A-Z][A-Z0-9-]*", label.split(":", 1)[0]))
        resolve(
            label, caveats, match.group(0),
            after_anchor or bool(caveats) or (at_start and qualified) or ambiguous_heading,
        )

    def closing_brace(start: int) -> int:
        depth = 1
        backslashes = 0
        for index in range(start + 1, len(document.body)):
            char = document.body[index]
            if char == "\n":
                break
            if char == "\\":
                backslashes += 1
                continue
            if backslashes % 2 == 0:
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        return index
            backslashes = 0
        raise ValueError(f"{document.path}: unclosed classified span")

    for match in re.finditer(r"(?<!\\)(?:\\\\)*\{([^{}\n:]+):", document.body):
        first = match.group(1).strip()
        if first in schemes:
            end = closing_brace(document.body.index("{", match.start(), match.end()))
            colon = document.body.find(":", match.end(), end)
            if colon == -1:
                raise ValueError(f"{document.path}: malformed classified span {match.group(0)}")
            label, caveats = split_mark(document.body[match.end() : colon])
            resolve(f"{first}:{label}", caveats, document.body[match.start() : colon + 1], True)
        else:
            label, caveats = split_mark(first)
            known = any(label in scheme.levels for scheme in schemes.values())
            looks_like_level = (
                bool(label)
                and all(char.isalnum() or char in " -_" for char in label)
                and not any(char.islower() for char in label)
            )
            if known or caveats or schemes or looks_like_level:
                closing_brace(document.body.index("{", match.start(), match.end()))
                resolve(label, caveats, match.group(0), True)
    return findings


def assess_sources(entry: Path, active_runtime: str, repo_root: Path) -> Assessment:
    if active_runtime not in ACTIVE_RUNTIMES:
        raise ValueError(f"Unknown or unavailable NORMA_AI_RUNTIME '{active_runtime}'")
    entry = entry.resolve()
    diagnostics: list[str] = []
    documents = collect_closure(entry)
    declared = {path: declared_schemes(document, documents) for path, document in documents.items()}
    known_schemes: dict[str, Scheme] = {}
    for schemes in declared.values():
        for alias, scheme in schemes.items():
            previous = known_schemes.get(alias)
            if previous and (previous.source, previous.identifier) != (scheme.source, scheme.identifier):
                raise ValueError(f"Classification namespace '{alias}' refers to multiple schemes")
            known_schemes[alias] = scheme
    high_water: dict[str, tuple[Scheme, str, set[str]]] = {}
    required_runtime = "any"

    for document in documents.values():
        schemes = declared[document.path] or known_schemes
        for alias, level, caveats, span in scan_marks(document, schemes):
            scheme = schemes[alias]
            info = scheme.levels[level]
            if alias in high_water:
                previous_scheme, previous_level, previous_caveats = high_water[alias]
                if (previous_scheme.source, previous_scheme.identifier) != (scheme.source, scheme.identifier):
                    raise ValueError(f"Classification namespace '{alias}' refers to multiple schemes")
                if previous_scheme.levels[previous_level].rank > info.rank:
                    level = previous_level
                caveats = caveats | previous_caveats
            high_water[alias] = (scheme, level, caveats)
            if RUNTIME_RANK[info.runtime] > RUNTIME_RANK[required_runtime]:
                required_runtime = info.runtime
            if info.runtime == "human-only" or RUNTIME_RANK[active_runtime] < RUNTIME_RANK[info.runtime]:
                rel = os.path.relpath(document.path, repo_root)
                diagnostics.append(
                    f'- [ERROR] PRE-RUNTIME-ERR | file:{rel} | anchor:[DOC] | span:"{span}"\n'
                    f"  Message: Required AI-Runtime ({info.runtime}) for {alias} exceeds active runtime ({active_runtime}).\n"
                    "  Fix: Use an appropriately controlled runtime or handle the content manually."
                )
    if not high_water and active_runtime == "none":
        diagnostics.append(
            f'- [ERROR] PRE-RUNTIME-ERR | file:{os.path.relpath(entry, repo_root)} | anchor:[DOC] | span:"NORMA_AI_RUNTIME"\n'
            "  Message: No AI runtime is available for this policy check.\n"
            "  Fix: Keep the document offline or declare an appropriately controlled runtime."
        )
    return Assessment(MappingProxyType(documents), high_water, tuple(diagnostics), required_runtime)


def render_manifest(assessment: Assessment, entry: Path, active_runtime: str, repo_root: Path) -> str:
    documents = assessment.documents
    high_water = assessment.high_water
    required_runtime = assessment.required_runtime
    verdict = "PASS" if not assessment.diagnostics else "FAIL"
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest_lines = [
        "# Assay Stage 0 Preflight Manifest",
        "",
        f"- **Timestamp (UTC):** {now}",
        f"- **Entry File:** `{os.path.relpath(entry, repo_root)}`",
        f"- **Required AI-Runtime:** `{required_runtime}`",
        f"- **Declared NORMA_AI_RUNTIME:** `{active_runtime}`",
        "- **Runtime Identity Verified:** **NO**",
        "- **AI Authorization:** **NOT GRANTED**",
        f"- **Gate Verdict:** **{verdict}**",
        "",
        "## Classification High-Water Marks",
        "",
        "| Scheme | High-Water Mark | Caveats |",
        "| :--- | :--- | :--- |",
    ]
    for alias, (_, level, caveats) in sorted(high_water.items()):
        manifest_lines.append(f"| `{alias}` | `{level}` | `{sorted(caveats)}` |")
    manifest_lines.extend(["", "## Resolved File Closure", "", "| File | SHA-256 |", "| :--- | :--- |"])
    for document in documents.values():
        digest = hashlib.sha256(document.data).hexdigest()
        manifest_lines.append(f"| `{os.path.relpath(document.path, repo_root)}` | `{digest}` |")
    return "\n".join(manifest_lines) + "\n"


def run_preflight(entry: Path, active_runtime: str, repo_root: Path, build_dir: Path) -> int:
    assessment = assess_sources(entry, active_runtime, repo_root)
    high_water = assessment.high_water
    diagnostics = assessment.diagnostics
    required_runtime = assessment.required_runtime
    verdict = "PASS" if not diagnostics else "FAIL"
    (build_dir / "preflight-manifest.md").write_text(
        render_manifest(assessment, entry, active_runtime, repo_root), encoding="utf-8"
    )
    diag_header = "# Assay Diagnostics\n\n"
    if diagnostics:
        unique_diags = list(dict.fromkeys(diagnostics))
        (build_dir / "diagnostics.md").write_text(diag_header + "\n\n".join(unique_diags) + "\n", encoding="utf-8")
    else:
        (build_dir / "diagnostics.md").write_text(diag_header + "_Zero diagnostics emitted in Stage 0._\n", encoding="utf-8")

    summary = ", ".join(f"{alias}:{level}" for alias, (_, level, _) in sorted(high_water.items())) or "NONE"
    print(f"[Assay Stage 0 Preflight] {verdict} | HWM={summary} | Required={required_runtime} | Declared={active_runtime} | Runtime unverified")
    return 0 if verdict == "PASS" else 1


def main() -> int:
    if len(sys.argv) < 2:
        print(
            "Usage: NORMA_AI_RUNTIME=<none|any|private-tenant|air-gapped-only> "
            f'python3 "{sys.argv[0]}" <entry.norma.md>'
        )
        return 2

    entry = Path(sys.argv[1]).resolve()
    active_runtime = os.environ.get("NORMA_AI_RUNTIME", "any").strip()
    repo_root = Path.cwd()
    build_dir = repo_root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    try:
        return run_preflight(entry, active_runtime, repo_root, build_dir)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        message = str(exc).replace("\n", " ")
        diagnostic = (
            f'- [ERROR] PARSE-SYNTAX-ERR | file:{entry} | anchor:[DOC] | span:"frontmatter or classification"\n'
            f"  Message: {message}\n"
            "  Fix: Correct the document or classification scheme and retry.\n"
        )
        (build_dir / "diagnostics.md").write_text("# Assay Diagnostics\n\n" + diagnostic, encoding="utf-8")
        (build_dir / "preflight-manifest.md").write_text(
            "# Assay Stage 0 Preflight Manifest\n\n"
            "- **Runtime Identity Verified:** **NO**\n"
            "- **AI Authorization:** **NOT GRANTED**\n"
            "- **Gate Verdict:** **FAIL**\n",
            encoding="utf-8",
        )
        print(f"[Assay Stage 0 Preflight] FAIL | {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
