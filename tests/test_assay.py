import contextlib
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from scripts import assay


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "assay.py"


class OfflineAssayTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.workdir = Path(self.directory.name)

    def document(self, *, given="5", expected="satisfied", include_check=True, target=None, extra=""):
        if target is None:
            target = (
                "[OUT-01] Target: Local excerpt\n"
                "  Format: md\n"
                "  Output: dist/requirements.md\n"
                "  Include: rules\n"
            )
        scenario = (
            "[CHECK-01] Check: Load bound\n"
            "  Verifies: [#REQ-01]\n"
            f"  Given [[Load]] = {given}\n"
            f"  Then [#REQ-01] is {expected}\n\n"
        ) if include_check else ""
        path = self.workdir / "source.norma.md"
        path.write_text(
            "---\n"
            "spec_version: '1.0'\n"
            "doc_id: PIPELINE\n"
            "title: Pipeline example\n"
            "version: 1.0.0\n"
            "status: draft\n"
            "---\n\n"
            "# Example\n\n"
            "Actor: [@Gateway]\n  Kind: system\n\n"
            "Define: [[Load]]\n  Input load.\n  Unit: percent\n\n"
            "[REQ-01] Rule: [@Gateway] MUST [[Load]] <= 10\n\n"
            f"{scenario}{extra}{target}",
            encoding="utf-8",
        )
        return path

    def invariant_document(self, range_value="[0, 10]"):
        path = self.workdir / "invariant.norma.md"
        path.write_text(
            "---\nspec_version: '1.0'\ndoc_id: INVARIANT\ntitle: Invariant example\n"
            "version: 1.0.0\nstatus: draft\n---\n\n"
            "Define: [[Load]]\n  Input load.\n"
            f"  Range: {range_value}\n"
            "  Unit: percent\n\n"
            "[INV-01] Invariant: [[Load]] MUST <= 10\n\n"
            "[OUT-01] Target: Local excerpt\n  Format: md\n"
            "  Output: dist/invariant.md\n  Include: invariants\n",
            encoding="utf-8",
        )
        return path

    def invoke(self, source, output, *, through="emit", runtime="any"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(source), "--output-dir", str(output), "--through", through],
            cwd=self.workdir,
            env=dict(os.environ, NORMA_AI_RUNTIME=runtime, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_numeric_document_runs_through_all_bounded_stages(self):
        source = self.document()
        original = source.read_bytes()
        output = self.workdir / "run"
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("not cleared for distribution", result.stdout)
        build = output / "build"
        for name in (
            "preflight-manifest.md", "diagnostics.md", "parsed/PIPELINE.parsed.md",
            "symbol-table.md", "dep-graph.md", "linked-model.md", "lint-report.md",
            "verification-trace.md", "provenance.md", "sanitization-log.md",
        ):
            with self.subTest(artifact=name):
                self.assertTrue((build / name).is_file())
        manifest = (build / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(original).hexdigest(), manifest)
        self.assertIn("**AI Authorization:** **NOT GRANTED**", manifest)
        self.assertIn("Verifies", (build / "dep-graph.md").read_text(encoding="utf-8"))
        self.assertIn("Rule coverage: 1/1", (build / "lint-report.md").read_text(encoding="utf-8"))
        self.assertIn("[CHECK-01] PASS", (build / "verification-trace.md").read_text(encoding="utf-8"))
        target = output / "dist" / "requirements.md"
        self.assertEqual(
            target.read_text(encoding="utf-8"),
            "# Offline preview — not cleared for distribution\n\n"
            "## REQ-01\n\nGateway MUST Load <= 10\n",
        )
        provenance = (build / "provenance.md").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(original).hexdigest(), provenance)
        self.assertIn(hashlib.sha256(target.read_bytes()).hexdigest(), provenance)
        self.assertIn("no clearance or real-world proof", provenance)
        self.assertEqual(source.read_bytes(), original)
        if os.name != "nt":
            self.assertEqual(output.stat().st_mode & 0o077, 0)

    def test_independent_rules_produce_a_verified_preview_and_provenance(self):
        source = self.document(extra=(
            "Define: [[Latency]]\n  Response time.\n  Unit: ms\n\n"
            "[REQ-02] Rule: [@Gateway] MUST [[Latency]] <= 250\n\n"
            "[CHECK-02] Check: Latency boundary\n  Verifies: [#REQ-02]\n"
            "  Given [[Latency]] = 250\n  Then [#REQ-02] is satisfied\n\n"
            "[CHECK-03] Check: Above load bound\n  Verifies: [#REQ-01]\n"
            "  Given [[Load]] = 11\n  Then [#REQ-01] is violated\n\n"
        ))
        output = self.workdir / "multi"
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        build = output / "build"
        self.assertIn("Rule coverage: 2/2", (build / "lint-report.md").read_text(encoding="utf-8"))
        trace = (build / "verification-trace.md").read_text(encoding="utf-8")
        self.assertIn("[REQ-01] checks: [CHECK-01], [CHECK-03]", trace)
        self.assertIn("[REQ-02] checks: [CHECK-02]", trace)
        for anchor in ("CHECK-01", "CHECK-02", "CHECK-03"):
            self.assertIn(f"[{anchor}] PASS", trace)
        preview = (output / "dist" / "requirements.md").read_text(encoding="utf-8")
        self.assertLess(preview.index("## REQ-01"), preview.index("## REQ-02"))
        self.assertIn("Gateway MUST Load <= 10", preview)
        self.assertIn("Gateway MUST Latency <= 250", preview)
        provenance = (build / "provenance.md").read_text(encoding="utf-8")
        self.assertIn("[REQ-01]", provenance)
        self.assertIn("[REQ-02]", provenance)
        self.assertIn(hashlib.sha256(preview.encode("utf-8")).hexdigest(), provenance)

    def test_each_rule_requires_passing_supported_checks(self):
        second_rule = (
            "Define: [[Latency]]\n  Response time.\n  Unit: ms\n\n"
            "[REQ-02] Rule: [@Gateway] MUST [[Latency]] <= 250\n\n"
        )
        for name, check_text in (
            ("missing", ""),
            ("failure", "[CHECK-02] Check: Too slow\n  Verifies: [#REQ-02]\n"
             "  Given [[Latency]] = 251\n  Then [#REQ-02] is satisfied\n\n"),
            ("unknown", "[CHECK-02] Check: Unsupported\n  Verifies: [#REQ-02]\n"
             "  Given [[Latency]] = 250\n  When running\n  Then [#REQ-02] is satisfied\n\n"),
            ("wrong-reference", "[CHECK-02] Check: Wrong target\n  Verifies: [#REQ-02]\n"
             "  Given [[Latency]] = 250\n  Then [#REQ-01] is satisfied\n\n"),
        ):
            with self.subTest(case=name):
                source = self.document(extra=second_rule + check_text)
                output = self.workdir / name
                result = self.invoke(source, output)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse((output / "dist").exists())
                diagnostics = (output / "build" / "diagnostics.md").read_text(encoding="utf-8")
                self.assertIn("VER-ORACLE-ERR" if name == "failure" else "VER-UNKNOWN-ERR", diagnostics)

    def test_interacting_rules_and_duplicate_ids_stop_before_emission(self):
        for name, extra in (
            ("same-term", "[REQ-02] Rule: [@Gateway] MUST [[Load]] >= 0\n\n"),
            ("alias", "Define: [[Latency]]\n  Aliases: [[Delay]]\n\n"
             "[REQ-02] Rule: [@Gateway] MUST [[Latency]] <= 250\n\n"
             "[REQ-03] Rule: [@Gateway] MUST [[Delay]] >= 0\n\n"),
            ("invariant", "[INV-01] Invariant: [[Load]] MUST <= 10\n\n"),
            ("exception", "[EX-01] Exception:\n  Overrides: [#REQ-01]\n  When: maintenance\n\n"),
            ("duplicate", "[REQ-01] Rule: [@Gateway] MUST [[Load]] >= 0\n\n"),
        ):
            with self.subTest(case=name):
                source = self.document(extra=extra)
                output = self.workdir / name
                result = self.invoke(source, output)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertFalse((output / "dist").exists())
                diagnostics = (output / "build" / "diagnostics.md").read_text(encoding="utf-8")
                self.assertIn("LINK-CONFLICT-ERR" if name == "duplicate" else "ASSAY-UNSUPPORTED-ERR", diagnostics)

    def test_parsed_artifact_preserves_source_bytes(self):
        source = self.document()
        source.write_bytes(source.read_bytes().replace(b"\n", b"\r\n"))
        output = self.workdir / "parse"
        result = self.invoke(source, output, through="parse")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        text = (output / "build" / "parsed" / "PIPELINE.parsed.md").read_text(encoding="utf-8")
        sections = {
            match.group(1): yaml.safe_load(match.group(3))
            for match in re.finditer(r"(?ms)^## ([^\n]+)\n\n(`{3,})yaml\n(.*?)\2\n", text)
        }
        parts = [(1, sections["Envelope"]["raw"])]
        for name, records in sections.items():
            if name != "Envelope":
                parts.extend((record["line_start"], record["raw"]) for record in records)
        reconstructed = "".join(raw for _, raw in sorted(parts))
        self.assertEqual(reconstructed.encode("utf-8"), source.read_bytes())

    def test_stage_selection_stops_before_later_artifacts(self):
        source = self.document()
        expected = (
            ("preflight", "preflight-manifest.md", "parsed"),
            ("parse", "parsed/PIPELINE.parsed.md", "linked-model.md"),
            ("link", "linked-model.md", "lint-report.md"),
            ("lint", "lint-report.md", "verification-trace.md"),
            ("verify", "verification-trace.md", "provenance.md"),
        )
        for stage, produced, absent in expected:
            with self.subTest(stage=stage):
                output = self.workdir / stage
                result = self.invoke(source, output, through=stage)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue((output / "build" / produced).exists())
                self.assertFalse((output / "build" / absent).exists())
                self.assertFalse((output / "dist").exists())

    def test_imports_are_parsed_but_not_silently_linked(self):
        source = self.document()
        source.write_text(
            source.read_text(encoding="utf-8").replace("status: draft\n", "status: draft\nimports: [terms.md]\n"),
            encoding="utf-8",
        )
        (self.workdir / "terms.md").write_text(
            "---\nspec_version: '1.0'\ndoc_id: TERMS\ntitle: Terms\n"
            "version: 1.0.0\nstatus: draft\n---\n\nDefine: [[Other]]\n  Another term.\n",
            encoding="utf-8",
        )
        parsed = self.workdir / "import-parse"
        result = self.invoke(source, parsed, through="parse")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((parsed / "build" / "parsed" / "PIPELINE.parsed.md").exists())
        self.assertTrue((parsed / "build" / "parsed" / "TERMS.parsed.md").exists())
        linked = self.workdir / "import-link"
        result = self.invoke(source, linked, through="link")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ASSAY-UNSUPPORTED-ERR", (linked / "build" / "diagnostics.md").read_text(encoding="utf-8"))
        self.assertFalse((linked / "build" / "linked-model.md").exists())

    def test_graph_ignores_escaped_references_and_indexes_qualified_consumers(self):
        source = self.document()
        text = source.read_text(encoding="utf-8").replace(
            "Actor: [@Gateway]\n  Kind: system",
            "[ACTOR-01] Actor: [@Gateway]\n  Kind: system\n  Cites: \\[#IGNORED]",
        ).replace("[#REQ-01]", "[#PIPELINE:REQ-01]")
        source.write_text(text, encoding="utf-8")
        output = self.workdir / "graph"
        result = self.invoke(source, output, through="link")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        graph = (output / "build" / "dep-graph.md").read_text(encoding="utf-8")
        self.assertNotIn("IGNORED", graph)
        self.assertIn("PIPELINE:REQ-01", graph)
        symbols = (output / "build" / "symbol-table.md").read_text(encoding="utf-8")
        row = next(line for line in symbols.splitlines() if line.startswith("| ID | REQ-01 |"))
        line = next(i for i, value in enumerate(text.splitlines(), 1) if "Verifies:" in value)
        self.assertIn(f"source.norma.md:{line}", row)

    def test_missing_envelope_and_structural_errors_halt_parse(self):
        source = self.workdir / "draft.md"
        source.write_text("# Ordinary Markdown\n", encoding="utf-8")
        result = self.invoke(source, self.workdir / "missing", through="parse")
        self.assertEqual(result.returncode, 1)
        diagnostics = (self.workdir / "missing" / "build" / "diagnostics.md").read_text(encoding="utf-8")
        self.assertIn("Compilation requires frontmatter", diagnostics)
        self.assertFalse((self.workdir / "missing" / "build" / "parsed").exists())

        source = self.document()
        source.write_text(source.read_text(encoding="utf-8").replace("[@Gateway] MUST", "MUST"), encoding="utf-8")
        result = self.invoke(source, self.workdir / "invalid", through="parse")
        self.assertEqual(result.returncode, 1)
        diagnostics = (self.workdir / "invalid" / "build" / "diagnostics.md").read_text(encoding="utf-8")
        self.assertIn("PARSE-ACTOR-ERR", diagnostics)
        self.assertFalse((self.workdir / "invalid" / "build" / "parsed").exists())

    def test_unsupported_link_models_halt_without_later_artifacts(self):
        cases = (
            "[REQ-02] Rule: [@Gateway] MUST [[Load]] >= 0\n\n",
            "[INV-01] Invariant: [[Load]] MUST stay nonnegative.\n\n",
        )
        for index, extra in enumerate(cases):
            with self.subTest(extra=extra):
                source = self.document(extra=extra)
                output = self.workdir / f"unsupported-{index}"
                result = self.invoke(source, output)
                self.assertEqual(result.returncode, 1)
                diagnostics = (output / "build" / "diagnostics.md").read_text(encoding="utf-8")
                self.assertIn("ASSAY-UNSUPPORTED-ERR", diagnostics)
                self.assertFalse((output / "build" / "linked-model.md").exists())
                self.assertFalse((output / "dist").exists())

    def test_untested_rule_cannot_pass_verification(self):
        source = self.document(include_check=False)
        lint = self.workdir / "lint-only"
        result = self.invoke(source, lint, through="lint")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("LINT-UNTESTED-WARN", (lint / "build" / "diagnostics.md").read_text(encoding="utf-8"))

        output = self.workdir / "verify"
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 1)
        self.assertIn("VER-UNKNOWN-ERR", (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
        self.assertIn("UNKNOWN", (output / "build" / "verification-trace.md").read_text(encoding="utf-8"))
        self.assertFalse((output / "dist").exists())

    def test_failed_or_unknown_scenarios_never_emit(self):
        for index, (given, code, status) in enumerate((
            ("11", "VER-ORACLE-ERR", "FAIL"),
            ("an unsupported value", "VER-UNKNOWN-ERR", "UNKNOWN"),
        )):
            with self.subTest(status=status):
                source = self.document(given=given)
                output = self.workdir / f"verify-{index}"
                result = self.invoke(source, output)
                self.assertEqual(result.returncode, 1)
                self.assertIn(code, (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
                self.assertIn(status, (output / "build" / "verification-trace.md").read_text(encoding="utf-8"))
                self.assertFalse((output / "dist").exists())

    def test_proved_invariant_can_emit_only_a_bounded_preview(self):
        source = self.invariant_document()
        output = self.workdir / "proved"
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        trace = (output / "build" / "verification-trace.md").read_text(encoding="utf-8")
        self.assertIn("[INV-01] PROVED", trace)
        self.assertIn("model", trace.lower())
        preview = (output / "dist" / "invariant.md").read_text(encoding="utf-8")
        self.assertIn("Load MUST <= 10", preview)
        self.assertIn("Closed decimal model Load in [0, 10]", preview)
        self.assertIn("Not a real-world proof.", preview)

    def test_violated_invariant_stops_before_emission(self):
        source = self.invariant_document(range_value="[0, 11]")
        output = self.workdir / "violated"
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 1)
        self.assertIn("VER-INV-ERR", (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
        self.assertIn("counterexample 11", (output / "build" / "verification-trace.md").read_text(encoding="utf-8"))
        self.assertFalse((output / "dist").exists())

    def test_unsafe_targets_are_rejected_before_output(self):
        targets = (
            "  Format: md\n  Output: dist/../escape.md\n  Include: rules\n",
            "  Format: md\n  Output: /tmp/escape.md\n  Include: rules\n",
            "  Format: pdf\n  Output: dist/requirements.md\n  Include: rules\n",
            "  Format: md\n  Output: dist/requirements.md\n  Include: rules\n  Sanitization: redact\n",
            "  Format: md\n  Output: dist/requirements.md\n  Include: rules, definitions\n",
            "  Format: md\n  Output: dist/requirements.md\n  Include: rules\n  Audience: public\n",
        )
        for index, fields in enumerate(targets):
            with self.subTest(target=fields):
                source = self.document(target=f"[OUT-01] Target: Output\n{fields}")
                output = self.workdir / f"target-{index}"
                result = self.invoke(source, output)
                self.assertEqual(result.returncode, 1)
                self.assertIn("ASSAY-UNSUPPORTED-ERR", (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
                self.assertFalse((output / "dist").exists())
        self.assertFalse((self.workdir / "escape.md").exists())

    def test_classification_is_not_treated_as_cleared_by_preflight(self):
        source = ROOT / "assets" / "examples" / "telem-gw-01.norma.md"
        output = self.workdir / "classified"
        result = self.invoke(source, output, runtime="air-gapped-only")
        self.assertEqual(result.returncode, 1)
        manifest = (output / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("**Gate Verdict:** **PASS**", manifest)
        self.assertIn("**AI Authorization:** **NOT GRANTED**", manifest)
        self.assertIn("Classification schemes are not supported", (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
        self.assertFalse((output / "build" / "parsed").exists())
        self.assertFalse((output / "dist").exists())

    def test_preflight_failure_stops_all_later_stages(self):
        source = self.document()
        output = self.workdir / "no-runtime"
        result = self.invoke(source, output, runtime="none")
        self.assertEqual(result.returncode, 1)
        self.assertIn("PRE-RUNTIME-ERR", (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
        self.assertFalse((output / "build" / "parsed").exists())
        self.assertFalse((output / "dist").exists())

    def test_pipeline_uses_the_preflight_snapshot_if_source_changes(self):
        source = self.document()
        original = source.read_bytes()
        output = self.workdir / "snapshot"
        parse_sources = assay.check.parse_sources

        def mutate_after_assessment(sources, diagnostics):
            source.write_text("Changed after assessment.\n", encoding="utf-8")
            return parse_sources(sources, diagnostics)

        with patch.object(assay.check, "parse_sources", side_effect=mutate_after_assessment):
            with contextlib.redirect_stdout(io.StringIO()):
                code = assay.run(source, output, "emit", "any")
        self.assertEqual(code, 0)
        self.assertNotEqual(source.read_bytes(), original)
        self.assertIn(hashlib.sha256(original).hexdigest(), (output / "build" / "preflight-manifest.md").read_text(encoding="utf-8"))
        self.assertIn("Gateway MUST Load <= 10", (output / "dist" / "requirements.md").read_text(encoding="utf-8"))

    def test_existing_output_directory_is_never_overwritten(self):
        source = self.document()
        output = self.workdir / "existing"
        output.mkdir()
        sentinel = output / "keep.txt"
        sentinel.write_text("Preserve me.", encoding="utf-8")
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "Preserve me.")
        self.assertFalse((output / "build").exists())

    @unittest.skipUnless(os.name == "posix", "POSIX directory permissions are required")
    def test_output_parent_writable_by_other_users_is_rejected(self):
        source = self.document()
        shared = self.workdir / "shared"
        shared.mkdir()
        shared.chmod(0o777)
        self.addCleanup(shared.chmod, 0o700)
        output = shared / "run"
        result = self.invoke(source, output)
        self.assertEqual(result.returncode, 1)
        self.assertIn("writable by other users", result.stderr)
        self.assertFalse(output.exists())

    def test_publish_failure_does_not_delete_an_existing_temporary_file(self):
        target = self.workdir / "result.md"
        temporary = self.workdir / ".result.md.tmp"
        temporary.write_text("Existing file.", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            assay.publish_new(target, "new output")
        self.assertEqual(temporary.read_text(encoding="utf-8"), "Existing file.")
        self.assertFalse(target.exists())

    def test_publish_failure_leaves_no_output_or_temporary_file(self):
        target = self.workdir / "result.md"
        with patch.object(assay.os, "link", side_effect=OSError("link failed")):
            with self.assertRaises(OSError):
                assay.publish_new(target, "new output")
        self.assertFalse(target.exists())
        self.assertFalse((self.workdir / ".result.md.tmp").exists())

    def test_interrupted_publish_removes_its_temporary_file(self):
        target = self.workdir / "result.md"
        with patch.object(assay.os, "link", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                assay.publish_new(target, "new output")
        self.assertFalse(target.exists())
        self.assertFalse((self.workdir / ".result.md.tmp").exists())

    def test_pipeline_write_failure_leaves_no_provenance_claim_or_output(self):
        source = self.document()
        output = self.workdir / "write-failure"
        with patch.object(assay.os, "link", side_effect=OSError("link failed")):
            with contextlib.redirect_stderr(io.StringIO()):
                code = assay.run(source, output, "emit", "any")
        self.assertEqual(code, 1)
        self.assertIn("EMIT-PROV-ERR", (output / "build" / "diagnostics.md").read_text(encoding="utf-8"))
        self.assertFalse((output / "build" / "provenance.md").exists())
        self.assertFalse((output / "build" / "sanitization-log.md").exists())
        self.assertEqual(list((output / "dist").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
