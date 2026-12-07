import re
import unittest
from decimal import Decimal
from pathlib import Path

from scripts.preflight import parse_frontmatter


ROOT = Path(__file__).resolve().parents[1]


class GrammarConformanceTests(unittest.TestCase):
    def test_published_frontmatter_uses_valid_string_versions(self):
        errors = []
        references = ROOT / "references"
        paths = [
            references / "language.spec.md",
            references / "orchestrator.md",
            *references.glob("*.tool.md"),
        ]
        for folder in ("profiles", "glossary", "policy", "examples"):
            paths.extend((ROOT / "assets" / folder).glob("*.md"))
        for path in sorted(paths):
            try:
                metadata, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                errors.append(f"{path.relative_to(ROOT)}: {exc}")
                continue
            if not isinstance(metadata.get("spec_version"), str):
                errors.append(f"{path.relative_to(ROOT)}: spec_version must be a YAML string")
            if "owner" in metadata and not isinstance(metadata["owner"], str):
                errors.append(f"{path.relative_to(ROOT)}: owner must be a YAML string")
        self.assertEqual(errors, [], "\n".join(errors))

    def test_published_normative_tables_are_contiguous_blocks(self):
        errors = []
        paths = [ROOT / "references" / "language.spec.md", *(ROOT / "assets" / "examples").glob("*.md")]
        table_header = re.compile(r"^\[[A-Z][A-Z0-9-]*\]\s+(?:\[[^\]]+\]\s+)*Table:")
        for path in paths:
            lines = path.read_text(encoding="utf-8").splitlines()
            for index, line in enumerate(lines):
                if not table_header.match(line):
                    continue
                body = []
                for continuation in lines[index + 1 :]:
                    if not continuation.strip() or not continuation.startswith("  "):
                        break
                    body.append(continuation)
                if not any(row.startswith("  |") for row in body):
                    errors.append(f"{path.relative_to(ROOT)}:{index + 1}: table body is outside its block")
        self.assertEqual(errors, [], "\n".join(errors))

    def test_telemetry_state_machine_has_no_reachable_dead_end(self):
        text = (ROOT / "assets" / "examples" / "telem-gw-01.norma.md").read_text(encoding="utf-8")
        match = re.search(r"(?m)^\[GW-STATE\] State:[^\n]*(?:\n  [^\n]*)*", text)
        self.assertIsNotNone(match)
        block = match.group(0)
        initial = re.search(r"(?m)^  Initial: (.+)$", block)
        self.assertIsNotNone(initial)
        terminal = re.search(r"(?m)^  Terminal: (.+)$", block)
        terminal_states = set(terminal.group(1).split(", ")) if terminal else set()
        transitions = re.findall(r"(?m)^    - ([^|]+?) -> ([^|]+?) \|", block)
        self.assertTrue(transitions)
        states = {state for transition in transitions for state in transition}
        reachable = {initial.group(1)}
        while True:
            expanded = reachable | {target for source, target in transitions if source in reachable}
            if expanded == reachable:
                break
            reachable = expanded
        self.assertEqual(states - reachable, set(), "The example has unreachable states")
        self.assertEqual(
            reachable - terminal_states - {source for source, _ in transitions},
            set(),
            "The example has non-terminal states with no outgoing transition",
        )

    def test_maintenance_check_uses_consistent_percentages(self):
        paths = [
            ROOT / "references" / "language.spec.md",
            ROOT / "assets" / "examples" / "cloud-sla-01.norma.md",
        ]
        for path in paths:
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                match = re.search(r"(?ms)^\[SLA-01-T1\] Check:.*?(?=\n\n|\Z)", text)
                self.assertIsNotNone(match)
                block = match.group(0)
                raw = re.search(r"Given raw [^\n]*? is ([0-9.]+)%", block)
                maintenance = re.search(r"And ([0-9.]+)% [^\n]*\[\[Scheduled Maintenance\]\]", block)
                effective = re.search(r"Then effective \[\[Monthly Uptime\]\] is ([0-9.]+)%", block)
                self.assertIsNotNone(raw)
                self.assertIsNotNone(maintenance)
                self.assertIsNotNone(effective)
                raw_uptime = Decimal(raw.group(1))
                scheduled_downtime = Decimal(maintenance.group(1))
                self.assertLessEqual(scheduled_downtime, Decimal(100) - raw_uptime)
                self.assertEqual(raw_uptime + scheduled_downtime, Decimal(effective.group(1)))


if __name__ == "__main__":
    unittest.main()
