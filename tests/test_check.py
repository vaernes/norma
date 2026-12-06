import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.check import check_file


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check.py"


class OfflineCheckerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.workdir = Path(self.directory.name)

    def document(self, name, doc_id, body, fields="", status="draft"):
        path = self.workdir / name
        path.write_text(
            "---\n"
            "spec_version: '1.0'\n"
            f"doc_id: {doc_id}\n"
            f"title: {doc_id}\n"
            "version: 1.0.0\n"
            f"status: {status}\n"
            f"{fields}"
            "---\n\n"
            f"{body}",
            encoding="utf-8",
        )
        return path

    def numeric_document(self, *, given="5", limit="10", operator="<=", expected="satisfied", extra_rule=""):
        return self.document(
            "numeric.norma.md",
            "NUMERIC",
            "Actor: [@Gateway]\n  Kind: system\n\n"
            "Define: [[Load]]\n  Input load.\n  Unit: percent\n\n"
            f"[REQ-01] Rule: [@Gateway] MUST [[Load]] {operator} {limit}\n"
            f"{extra_rule}\n"
            "[CHECK-01] Check: Load bound\n"
            "  Verifies: [#REQ-01]\n"
            f"  Given [[Load]] = {given}\n"
            f"  Then [#REQ-01] is {expected}\n",
        )

    def test_lossless_markdown_and_ignored_code_do_not_create_references(self):
        path = self.numeric_document()
        text = path.read_text(encoding="utf-8")
        text += (
            "\nA literal `[[Missing]]` and escaped \\[[Missing]].\n\n"
            "```markdown\n[FAKE-01] Rule: no actor or modality\n[[Missing]]\n```\n\n"
            "<!--\n[HIDDEN-01] Rule: no actor or modality\n[@Missing]\n-->\n"
        )
        path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        report = check_file(path)
        parsed = report.workspace.documents[path]
        self.assertEqual("".join(block.raw for block in parsed.blocks).encode("utf-8"), path.read_bytes())
        self.assertEqual([item for item in report.workspace.diagnostics if item.severity == "ERROR"], [])
        self.assertEqual([result.status for result in report.verification], ["PASS"])
        self.assertFalse(any(block.anchor in {"FAKE-01", "HIDDEN-01"} for block in parsed.blocks))

    def test_missing_actor_modality_and_anchor_report_the_rule_location(self):
        path = self.document(
            "invalid.md", "INVALID",
            "Actor: [@Gateway]\n\n"
            "[REQ-01] Rule: Logs must be retained.\n\n"
            "[REQ-02] Rule: [@Gateway] should keep logs.\n\n"
            "Rule: [@Gateway] MUST keep logs.\n",
        )
        report = check_file(path)
        lines = path.read_text(encoding="utf-8").splitlines()
        first_rule_line = next(i for i, line in enumerate(lines, 1) if line.startswith("[REQ-01]"))
        found = {(item.code, item.line) for item in report.workspace.diagnostics}
        self.assertIn(("PARSE-ACTOR-ERR", first_rule_line), found)
        self.assertIn(("PARSE-MODAL-ERR", first_rule_line), found)
        self.assertIn(("PARSE-MODAL-ERR", first_rule_line + 2), found)
        self.assertIn(("PARSE-SYNTAX-ERR", first_rule_line + 4), found)
        self.assertTrue(report.failed)

    def test_modality_in_reference_names_is_not_a_modality_keyword(self):
        path = self.document(
            "modality.md", "MODALITY",
            "Actor: [@MUST]\n\n"
            "Define: [[MUST]]\n  A defined term.\n\n"
            "[REQ-01] Rule: [@MUST] refers to [[MUST]].\n\n"
            "[INV-01] Invariant: [[MUST]] applies.\n",
        )
        report = check_file(path)
        errors = [item for item in report.workspace.diagnostics if item.code == "PARSE-MODAL-ERR"]
        self.assertEqual({item.anchor for item in errors}, {"REQ-01", "INV-01"})

    def test_required_table_fields_accept_crlf_without_changing_the_source(self):
        path = self.document(
            "table.md", "TABLE",
            "[TABLE-01] Table: Mapping\n"
            "  Inputs: Input\n  Outputs: Output\n"
            "  | Input | Output |\n  | :--- | :--- |\n  | 0 | 1 |\n",
        )
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        report = check_file(path)
        self.assertFalse(any(item.code == "PARSE-SYNTAX-ERR" for item in report.workspace.diagnostics))
        self.assertEqual(
            "".join(block.raw for block in report.workspace.documents[path].blocks).encode("utf-8"),
            path.read_bytes(),
        )

    def test_classified_heading_id_requires_an_explicit_portion_mark(self):
        scheme = ROOT / "assets" / "profiles" / "classification.md"
        path = self.document(
            "heading.md", "HEADING",
            "## [SEC-01] Heading\n",
            fields=f"classification_scheme: '{scheme}#NAT-SEC'\n",
        )
        report = check_file(path)
        self.assertTrue(any("heading mark is ambiguous" in item.message for item in report.workspace.diagnostics))
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "## [SEC-01] Heading", "## [SEC-01] [NAT-SEC:UNCLASSIFIED] Heading"
            ),
            encoding="utf-8",
        )
        report = check_file(path)
        self.assertFalse(any("heading mark is ambiguous" in item.message for item in report.workspace.diagnostics))

    def test_references_aliases_and_coverage_across_transitive_imports(self):
        self.document(
            "terms.md", "TERMS",
            "Actor: [@Gateway]\n\n"
            "Define: [[Latency]]\n  Response latency.\n  Aliases: [[Delay]]\n",
        )
        imported = self.document(
            "rules.md", "RULES",
            "[REQ-01] Rule: [@Gateway] MUST [[Delay]] <= 10\n",
            fields="imports: [terms.md]\n",
        )
        entry = self.document(
            "entry.md", "ENTRY",
            "[CHECK-01] Check: Imported requirement\n"
            "  Verifies: [#RULES:REQ-01]\n"
            "  Given [[Delay]] = 10\n"
            "  Then [#RULES:REQ-01] is satisfied\n",
            fields="imports: [rules.md]\n",
        )
        report = check_file(entry)
        self.assertEqual([item for item in report.workspace.diagnostics if item.severity == "ERROR"], [])
        self.assertEqual([result.status for result in report.verification], ["PASS"])
        rule = next(block for block in report.coverage if block.path == imported)
        self.assertEqual([check.anchor for check in report.coverage[rule]], ["CHECK-01"])

    def test_profile_default_imports_are_in_scope(self):
        self.document("terms.md", "TERMS", "Define: [[Delay]]\n  A delay.\n")
        self.document("profile.md", "PROFILE", "[PROF-01] Profile: Example\n  Default-Imports: [terms.md]\n")
        entry = self.document(
            "entry.md", "ENTRY",
            "Actor: [@Gateway]\n\n[REQ-01] Rule: [@Gateway] MUST limit [[Delay]].\n",
            fields="profile: profile.md\n",
        )
        report = check_file(entry)
        self.assertFalse(any(item.code == "LINK-UNDEF-ERR" for item in report.workspace.diagnostics))
        self.assertTrue(any(item.code == "LINT-UNTESTED-WARN" for item in report.workspace.diagnostics))

    def test_unresolved_ambiguous_and_duplicate_references_fail(self):
        self.document("one.md", "ONE", "Define: [[Shared]]\n  One definition.\n")
        self.document("two.md", "TWO", "Define: [[Shared]]\n  Another definition.\n")
        entry = self.document(
            "entry.md", "ENTRY",
            "Actor: [@Gateway]\n\n"
            "[REQ-01] Rule: [@Gateway] MUST use [[Shared]] and [[Missing]].\n\n"
            "[REQ-01] Rule: [@Gateway] MUST use [#ABSENT].\n",
            fields="imports: [one.md, two.md]\n",
        )
        report = check_file(entry)
        errors = [item for item in report.workspace.diagnostics if item.severity == "ERROR"]
        self.assertTrue(any(item.code == "LINK-CONFLICT-ERR" and "Duplicate ID" in item.message for item in errors))
        self.assertTrue(any(item.span == "[[Shared]]" and "ambiguous" in item.message for item in errors))
        self.assertTrue(any(item.span == "[[Missing]]" and "undefined" in item.message for item in errors))
        self.assertTrue(any(item.span == "[#ABSENT]" and "undefined" in item.message for item in errors))
        self.assertTrue(report.failed)

    def test_local_definition_cannot_shadow_imported_alias(self):
        self.document("terms.md", "TERMS", "Define: [[Latency]]\n  Delay.\n  Aliases: [[Wait]]\n")
        entry = self.document(
            "entry.md", "ENTRY", "Define: [[Wait]]\n  Another definition.\n",
            fields="imports: [terms.md]\n",
        )
        report = check_file(entry)
        self.assertTrue(any(item.code == "LINK-SHADOW-ERR" for item in report.workspace.diagnostics))

    def test_active_document_cannot_import_a_draft(self):
        self.document("draft.md", "DRAFT", "Define: [[Delay]]\n  A delay.\n")
        entry = self.document(
            "entry.md", "ENTRY", "An active baseline.\n",
            fields="imports: [draft.md]\n", status="active",
        )
        report = check_file(entry)
        self.assertTrue(any(item.code == "LINK-CONFLICT-ERR" and "draft" in item.message for item in report.workspace.diagnostics))
        self.assertTrue(report.failed)

    def test_unqualified_id_does_not_resolve_to_an_import(self):
        self.document("rules.md", "RULES", "[REQ-01] Invariant: The limit MUST hold.\n")
        entry = self.document(
            "entry.md", "ENTRY",
            "[CHECK-01] Check: Imported rule\n"
            "  Verifies: [#REQ-01]\n"
            "  Given a condition\n"
            "  Then the condition holds\n",
            fields="imports: [rules.md]\n",
        )
        report = check_file(entry)
        self.assertTrue(any(item.code == "LINK-UNDEF-ERR" and item.span == "[#REQ-01]" for item in report.workspace.diagnostics))

    def test_exception_cannot_override_an_invariant(self):
        path = self.document(
            "invariant.md", "INVARIANT",
            "[INV-01] Invariant: The limit MUST hold.\n\n"
            "[EX-01] Exception:\n  Overrides: [#INV-01]\n  When: maintenance\n",
        )
        report = check_file(path)
        self.assertTrue(any(item.code == "LINK-INV-OVERRIDE-ERR" for item in report.workspace.diagnostics))
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])

    def test_numeric_verification_uses_exact_decimal_comparisons(self):
        for given, operator, limit, expected, status in (
            ("0.3", "==", "0.30", "satisfied", "PASS"),
            ("10", "<=", "10", "satisfied", "PASS"),
            ("10.1", "<=", "10", "satisfied", "FAIL"),
            ("10.1", "<=", "10", "violated", "PASS"),
            ("-2", ">", "-1", "violated", "PASS"),
        ):
            with self.subTest(given=given, operator=operator, limit=limit, expected=expected):
                report = check_file(self.numeric_document(given=given, operator=operator, limit=limit, expected=expected))
                self.assertEqual([result.status for result in report.verification], [status])
                self.assertEqual(report.failed, status != "PASS")

    def test_unsupported_qualifiers_and_scenarios_are_unknown(self):
        path = self.numeric_document(extra_rule="  Scope: Production\n")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
        self.assertTrue(report.failed)

        path = self.numeric_document()
        text = path.read_text(encoding="utf-8").replace(
            "  Then [#REQ-01] is satisfied",
            "  When the system runs\n  Then [#REQ-01] is satisfied",
        )
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])

    def test_invalid_source_and_fixed_term_are_not_reported_as_pass(self):
        path = self.numeric_document()
        text = path.read_text(encoding="utf-8").replace("  Input load.", "  Input load.\n  Value: 8")
        path.write_text(text, encoding="utf-8")
        self.assertEqual([result.status for result in check_file(path).verification], ["UNKNOWN"])

        path = self.numeric_document()
        text = path.read_text(encoding="utf-8").replace(
            "Actor: [@Gateway]", "Actor: [@Gateway]\n\n[REQ-01] Decision: Duplicate ID"
        )
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertTrue(any(item.code == "LINK-CONFLICT-ERR" for item in report.workspace.diagnostics))
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])

        path = self.numeric_document()
        text = path.read_text(encoding="utf-8").replace("Check: Load bound", "Check:")
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertTrue(any("scenario title" in item.message for item in report.workspace.diagnostics))
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])

    def test_exception_or_additional_rule_makes_numeric_model_unknown(self):
        for extra in (
            "[EX-01] Exception:\n  Overrides: [#REQ-01]\n  When: maintenance\n\n",
            "[REQ-02] Rule: [@Gateway] MUST [[Load]] >= 0\n\n",
        ):
            with self.subTest(extra=extra):
                path = self.numeric_document()
                text = path.read_text(encoding="utf-8").replace("[CHECK-01]", extra + "[CHECK-01]", 1)
                path.write_text(text, encoding="utf-8")
                report = check_file(path)
                self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
                self.assertTrue(report.failed)

    def test_imported_check_accounts_for_entry_document_exceptions(self):
        self.document("terms.md", "TERMS", "Actor: [@Gateway]\n\nDefine: [[Load]]\n  Input load.\n")
        imported = self.document(
            "rules.md", "RULES",
            "[REQ-01] Rule: [@Gateway] MUST [[Load]] <= 10\n\n"
            "[CHECK-01] Check: Load bound\n"
            "  Verifies: [#REQ-01]\n"
            "  Given [[Load]] = 5\n"
            "  Then [#REQ-01] is satisfied\n",
            fields="imports: [terms.md]\n",
        )
        self.assertEqual([result.status for result in check_file(imported).verification], ["PASS"])
        entry = self.document(
            "entry.md", "ENTRY",
            "[EX-01] Exception:\n  Overrides: [#RULES:REQ-01]\n  When: maintenance\n",
            fields="imports: [rules.md]\n",
        )
        report = check_file(entry)
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
        self.assertTrue(report.failed)

    def test_telemetry_example_is_linked_but_not_falsely_verified(self):
        report = check_file(ROOT / "assets" / "examples" / "telem-gw-01.norma.md")
        self.assertEqual([item for item in report.workspace.diagnostics if item.severity == "ERROR"], [])
        self.assertEqual({block.anchor for block in report.coverage}, {"SEC-01", "GW-01"})
        self.assertTrue(all(result.status == "UNKNOWN" for result in report.verification))
        self.assertTrue(report.failed)

    def test_cli_runs_from_another_workspace_without_writing_files(self):
        path = self.numeric_document()
        before = set(self.workdir.iterdir())
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(path)],
            cwd=self.workdir,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("[NUMERIC:REQ-01] -> [NUMERIC:CHECK-01]", result.stdout)
        self.assertIn("[NUMERIC:CHECK-01] PASS", result.stdout)
        self.assertEqual(before, set(self.workdir.iterdir()))

    def test_cli_reports_missing_inputs_and_unknown_as_failure(self):
        missing = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.workdir / "missing.md")],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(missing.returncode, 1)
        self.assertIn("PARSE-SYNTAX-ERR", missing.stderr)
        path = self.numeric_document(extra_rule="  Scope: Production\n")
        unknown = subprocess.run(
            [sys.executable, str(SCRIPT), str(path)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(unknown.returncode, 1)
        self.assertIn("UNKNOWN", unknown.stdout)
        path = self.numeric_document(given="11")
        failed = subprocess.run(
            [sys.executable, str(SCRIPT), str(path)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(failed.returncode, 1)
        self.assertIn("[NUMERIC:CHECK-01] FAIL", failed.stdout)


if __name__ == "__main__":
    unittest.main()
