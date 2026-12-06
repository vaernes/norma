#!/usr/bin/env python3
"""
Norma / Assay — Stage 0 Deterministic Security Preflight Gate (Non-AI).
Implements tools/preflight.tool.md against spec/language.spec.md v1.0.

Usage:
    NORMA_AI_RUNTIME=air-gapped-only python3 scripts/preflight.py examples/telem-gw-01.norma.md
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import sys
from pathlib import Path

RUNTIME_RANK = {
    "none": -1,
    "any": 0,
    "private-tenant": 1,
    "air-gapped-only": 2,
    "human-only": 99,
}


def parse_frontmatter(text: str) -> tuple[dict, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text

    meta: dict = {}
    current_list_key: str | None = None
    for raw in lines[1:end_idx]:
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if raw.startswith("  -") or raw.startswith("- "):
            if current_list_key is not None:
                val = raw.split("-", 1)[1].strip().strip('"').strip("'")
                meta[current_list_key].append(val)
            continue
        if ":" in raw:
            key, val = raw.split(":", 1)
            key = key.strip()
            val = val.strip()
            if val == "":
                meta[key] = []
                current_list_key = key
            elif val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                meta[key] = [
                    x.strip().strip('"').strip("'")
                    for x in inner.split(",")
                    if x.strip()
                ]
                current_list_key = None
            else:
                meta[key] = val.strip('"').strip("'")
                current_list_key = None
    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def load_classification_scheme(scheme_ref: str, base_dir: Path) -> tuple[str, dict, set[str]]:
    if "#" in scheme_ref:
        path_part, scheme_id = scheme_ref.split("#", 1)
    else:
        path_part, scheme_id = scheme_ref, ""

    scheme_path = (base_dir / path_part).resolve()
    text = scheme_path.read_text(encoding="utf-8")

    # Find matching ClassificationScheme block
    pattern = re.compile(
        r"^\[([A-Z0-9-]+)\]\s+ClassificationScheme:.*$", re.MULTILINE
    )
    matches = list(pattern.finditer(text))
    target_block = ""
    found_id = scheme_id
    for i, m in enumerate(matches):
        block_id = m.group(1)
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        if not scheme_id or block_id == scheme_id:
            target_block = text[start:end]
            found_id = block_id
            break

    if not target_block:
        raise ValueError(f"ClassificationScheme '{scheme_ref}' not found in {scheme_path}")

    levels: dict[str, dict] = {}
    level_re = re.compile(
        r"^\s+(\d+):\s*([A-Z0-9-]+)\s*\|\s*Mark:\s*([^|]+)\|\s*AI-Runtime:\s*([a-z-]+)",
        re.MULTILINE,
    )
    for lm in level_re.finditer(target_block):
        rank = int(lm.group(1))
        name = lm.group(2).strip()
        mark = lm.group(3).strip()
        ai_rt = lm.group(4).strip()
        levels[name] = {"rank": rank, "mark": mark, "ai_runtime": ai_rt}

    caveats: set[str] = set()
    cav_m = re.search(r"^\s+Caveats:\s*\[([^\]]*)\]", target_block, re.MULTILINE)
    if cav_m:
        caveats = {c.strip() for c in cav_m.group(1).split(",") if c.strip()}

    return found_id, levels, caveats


def collect_closure(entry: Path) -> list[Path]:
    visited: list[Path] = []
    visiting: set[Path] = set()
    seen: set[Path] = set()

    def walk(path: Path) -> None:
        resolved = path.resolve()
        if resolved in visiting:
            raise ValueError(f"Import cycle detected involving {resolved}")
        if resolved in seen:
            return
        visiting.add(resolved)
        text = resolved.read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(text)
        refs: list[str] = []
        if isinstance(meta.get("profile"), str):
            refs.append(meta["profile"])
        if isinstance(meta.get("imports"), list):
            refs.extend(meta["imports"])
        for ref in refs:
            if ref.startswith(("http://", "https://")):
                continue
            child = (resolved.parent / ref).resolve()
            if not child.exists():
                raise FileNotFoundError(f"Missing imported file: {child} (from {resolved})")
            walk(child)
        visiting.remove(resolved)
        seen.add(resolved)
        visited.append(resolved)

    walk(entry)
    return visited


def scan_marks(file_path: Path, levels: dict[str, dict]) -> list[tuple[str, set[str], str]]:
    text = file_path.read_text(encoding="utf-8")
    meta, body = parse_frontmatter(text)
    findings: list[tuple[str, set[str], str]] = []

    if meta.get("classification") in levels:
        cavs = set(meta.get("caveats", [])) if isinstance(meta.get("caveats"), list) else set()
        findings.append((meta["classification"], cavs, f"frontmatter:{meta['classification']}"))

    if meta.get("default_portion") in levels:
        findings.append((meta["default_portion"], set(), f"default_portion:{meta['default_portion']}"))

    level_alt = "|".join(sorted(levels.keys(), key=len, reverse=True))
    if not level_alt:
        return findings

    # Block / heading portion marks: [LEVEL] or [LEVEL // CAV1, CAV2]
    portion_re = re.compile(rf"\[({level_alt})(?:\s*//\s*([^\]]+))?\]")
    for m in portion_re.finditer(body):
        lvl = m.group(1)
        cavs = {c.strip() for c in m.group(2).split(",") if c.strip()} if m.group(2) else set()
        findings.append((lvl, cavs, m.group(0)))

    # Inline classified spans: {LEVEL: ...} or {LEVEL // CAV: ...}
    span_re = re.compile(rf"\{{({level_alt})(?:\s*//\s*([^:}}]+))?:")
    for m in span_re.finditer(body):
        lvl = m.group(1)
        cavs = {c.strip() for c in m.group(2).split(",") if c.strip()} if m.group(2) else set()
        findings.append((lvl, cavs, m.group(0)))

    return findings


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: NORMA_AI_RUNTIME=<any|private-tenant|air-gapped-only> python3 scripts/preflight.py <entry.norma.md>")
        return 2

    entry = Path(sys.argv[1]).resolve()
    active_runtime = os.environ.get("NORMA_AI_RUNTIME", "any").strip()
    if active_runtime not in RUNTIME_RANK:
        print(f"ERROR: Unknown NORMA_AI_RUNTIME '{active_runtime}'")
        return 2

    repo_root = Path.cwd()
    build_dir = repo_root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    diagnostics: list[str] = []
    closure = collect_closure(entry)

    entry_meta, _ = parse_frontmatter(entry.read_text(encoding="utf-8"))
    scheme_ref = entry_meta.get("classification_scheme")

    scheme_id = "NONE"
    levels: dict[str, dict] = {}
    if scheme_ref:
        scheme_id, levels, _ = load_classification_scheme(scheme_ref, entry.parent)

    hwm_rank = -1
    hwm_level = "UNCLASSIFIED"
    required_runtime = "any"
    all_caveats: set[str] = set()

    for path in closure:
        if levels:
            for lvl, cavs, span in scan_marks(path, levels):
                info = levels[lvl]
                all_caveats.update(cavs)
                if info["rank"] > hwm_rank:
                    hwm_rank = info["rank"]
                    hwm_level = lvl
                    required_runtime = info["ai_runtime"]
                req_rank = RUNTIME_RANK.get(info["ai_runtime"], 99)
                if info["ai_runtime"] == "human-only" or RUNTIME_RANK[active_runtime] < req_rank:
                    rel = os.path.relpath(path, repo_root)
                    diagnostics.append(
                        f'- [ERROR] PRE-RUNTIME-ERR | file:{rel} | anchor:[DOC] | span:"{span}"\n'
                        f'  Message: Required AI-Runtime ({info["ai_runtime"]}) for {lvl} exceeds active runtime ({active_runtime}).\n'
                        f'  Fix: Switch NORMA_AI_RUNTIME to {info["ai_runtime"]} (or handle manually if human-only).'
                    )

    verdict = "PASS" if not diagnostics else "FAIL"
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    manifest_lines = [
        "# Assay Stage 0 Preflight Manifest",
        "",
        f"- **Timestamp (UTC):** {now}",
        f"- **Entry File:** `{os.path.relpath(entry, repo_root)}`",
        f"- **Classification Scheme:** `{scheme_id}`",
        f"- **Computed High-Water Mark:** `{hwm_level}`",
        f"- **Discovered Caveats:** `{sorted(all_caveats)}`",
        f"- **Required AI-Runtime:** `{required_runtime}`",
        f"- **Active NORMA_AI_RUNTIME:** `{active_runtime}`",
        f"- **Gate Verdict:** **{verdict}**",
        "",
        "## Resolved File Closure",
        "",
        "| File | SHA-256 |",
        "| :--- | :--- |",
    ]
    for path in closure:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        manifest_lines.append(f"| `{os.path.relpath(path, repo_root)}` | `{digest}...` |")

    (build_dir / "preflight-manifest.md").write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

    diag_header = "# Assay Diagnostics\n\n"
    if diagnostics:
        # Deduplicate while preserving order
        unique_diags = list(dict.fromkeys(diagnostics))
        (build_dir / "diagnostics.md").write_text(diag_header + "\n\n".join(unique_diags) + "\n", encoding="utf-8")
    else:
        (build_dir / "diagnostics.md").write_text(diag_header + "_Zero diagnostics emitted in Stage 0._\n", encoding="utf-8")

    print(f"[Assay Stage 0 Preflight] {verdict} | HWM={hwm_level} | Required={required_runtime} | Active={active_runtime}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
