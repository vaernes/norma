import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.check import REFERENCE, check_file, field_values, token_list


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

    def table_document(
        self, *, given="99.9%", expected="0%", match="first-match", rows=None,
        input_unit="percent", output_unit="percent", extra_table="", extra_check="",
    ):
        if rows is None:
            rows = [
                (">= 99.9%", "0%"),
                (">= 99.0% and < 99.9%", "10%"),
                ("< 99.0%", "25%"),
            ]
        match_line = f"  Match: {match}\n" if match is not None else ""
        input_field = f"  Unit: {input_unit}\n" if input_unit else ""
        output_field = f"  Unit: {output_unit}\n" if output_unit else ""
        body = (
            "Define: [[Uptime]]\n  Assumed observed uptime.\n"
            f"{input_field}\n"
            "Define: [[Credit]]\n  Service credit.\n"
            f"{output_field}\n"
            "[TABLE-01] Table: Credit tiers\n"
            f"{match_line}"
            "  Inputs: [[Uptime]]\n"
            "  Outputs: [[Credit]]\n"
            f"{extra_table}"
            "  | [[Uptime]] | [[Credit]] |\n"
            "  | :--- | :--- |\n"
            + "".join(f"  | {condition} | {output} |\n" for condition, output in rows)
            + "\n"
            "[CHECK-01] Check: Table mapping\n"
            "  Verifies: [#TABLE-01]\n"
            f"  Given [[Uptime]] = {given}\n"
            f"  Then [[Credit]] = {expected}\n"
            f"{extra_check}"
        )
        return self.document("table.norma.md", "TABLE-TEST", body)

    def invariant_document(self, *, range_value="[0, 100]", operator="<=", bound="100", extra="", qualifier=""):
        return self.document(
            "invariant.norma.md", "INVARIANT-TEST",
            "Define: [[Load]]\n  Input load.\n"
            f"  Range: {range_value}\n"
            "  Unit: percent\n\n"
            f"[INV-01] Invariant: [[Load]] MUST {operator} {bound}\n"
            f"{qualifier}\n{extra}",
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

    def test_open_blocks_follow_document_status(self):
        for status, severity, code in (
            ("active", "ERROR", "LINT-OPEN-ERR"),
            ("draft", "WARN", "LINT-OPEN-WARN"),
            ("review", "WARN", "LINT-OPEN-WARN"),
        ):
            with self.subTest(status=status):
                path = self.document("open.md", "OPEN", "[OPEN-01] Open: Confirm threshold.\n", status=status)
                report = check_file(path)
                diagnostic = next(item for item in report.workspace.diagnostics if item.code == code)
                self.assertEqual(diagnostic.severity, severity)
                self.assertEqual(report.failed, severity == "ERROR")

    def test_invalid_open_document_status_is_reported_without_crashing(self):
        path = self.document("open.md", "OPEN", "[OPEN-01] Open: Confirm threshold.\n")
        path.write_text(
            path.read_text(encoding="utf-8").replace("status: draft", "status: [draft]"),
            encoding="utf-8",
        )
        report = check_file(path)
        self.assertTrue(any(item.code == "PARSE-SYNTAX-ERR" for item in report.workspace.diagnostics))
        self.assertTrue(report.failed)

    def test_lowercase_modality_is_warned_only_in_normative_text(self):
        path = self.document(
            "modals.md", "MODALS",
            "Ordinary prose must remain non-binding.\n\n"
            "Note: This should not be linted.\n\n"
            "Actor: [@Gateway]\n\n"
            "[REQ-01] Rule: [@Gateway] MUST record evidence and shall notify operators.\n"
            "  The literal `will` is an example.\n",
        )
        report = check_file(path)
        warnings = [item for item in report.workspace.diagnostics if item.code == "LINT-MODAL-WARN"]
        self.assertEqual([item.span for item in warnings], ["shall"])
        self.assertEqual(warnings[0].anchor, "REQ-01")
        self.assertIn("review", warnings[0].fix.lower())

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

    def test_numeric_invariant_is_proved_or_violated_within_its_closed_range(self):
        cases = (
            ("[0, 100]", "<=", "100", "PROVED", None),
            ("[0, 100]", ">=", "0", "PROVED", None),
            ("[0, 100]", "<", "100", "VIOLATED", "100"),
            ("[0, 100]", ">", "0", "VIOLATED", "0"),
            ("[0, 100]", "!=", "50", "VIOLATED", "50"),
            ("[5, 5]", "==", "5", "PROVED", None),
            ("[0, 100]", "!=", "101", "PROVED", None),
        )
        for range_value, operator, bound, status, counterexample in cases:
            with self.subTest(range_value=range_value, operator=operator, bound=bound):
                report = check_file(self.invariant_document(range_value=range_value, operator=operator, bound=bound))
                self.assertEqual([result.status for result in report.verification], [status])
                self.assertEqual(report.failed, status != "PROVED")
                if counterexample is not None:
                    self.assertIn(f"counterexample {counterexample}", report.verification[0].detail)
                self.assertIn("model", report.verification[0].detail.lower())

    def test_unsupported_invariant_models_remain_unknown(self):
        cases = (
            {"range_value": "[100, 0]"},
            {"range_value": "0 to 100"},
            {"qualifier": "  Scope: Production\n"},
            {"extra": "Actor: [@Gateway]\n\n[REQ-01] Rule: [@Gateway] MUST [[Load]] <= 100\n"},
            {"extra": "[INV-02] Invariant: [[Load]] MUST >= 0\n"},
        )
        for options in cases:
            with self.subTest(options=options):
                report = check_file(self.invariant_document(**options))
                self.assertTrue(all(result.status == "UNKNOWN" for result in report.verification))
                self.assertTrue(report.failed)

    def test_invariant_uses_imported_range_and_checks_all_imported_blocks(self):
        terms = self.document(
            "terms.md", "TERMS", "Define: [[Load]]\n  Range: [0, 100]\n  Unit: percent\n",
        )
        entry = self.document(
            "entry.md", "ENTRY", "[INV-01] Invariant: [[Load]] MUST <= 100\n",
            fields="imports: [terms.md]\n",
        )
        report = check_file(entry)
        self.assertEqual([result.status for result in report.verification], ["PROVED"])

        terms.write_text(terms.read_text(encoding="utf-8").replace("[0, 100]", "[0, 101]"), encoding="utf-8")
        report = check_file(entry)
        self.assertEqual([result.status for result in report.verification], ["VIOLATED"])
        self.assertIn("counterexample 101", report.verification[0].detail)

        terms.write_text(terms.read_text(encoding="utf-8") + "\n[INV-02] Invariant: [[Load]] MUST >= 0\n", encoding="utf-8")
        report = check_file(entry)
        self.assertTrue(all(result.status == "UNKNOWN" for result in report.verification))

    def test_independent_invariants_are_proved_or_refuted_separately(self):
        body = (
            "Define: [[Load]]\n  Range: [0, 100]\n  Unit: percent\n\n"
            "Define: [[Latency]]\n  Range: [0, 250]\n  Unit: ms\n\n"
            "[INV-01] Invariant: [[Load]] MUST <= 100\n\n"
            "[INV-02] Invariant: [[Latency]] MUST <= 250\n"
        )
        path = self.document("invariants.md", "INVARIANTS", body)
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["PROVED", "PROVED"])

        path.write_text(path.read_text(encoding="utf-8").replace("[0, 250]", "[0, 251]"), encoding="utf-8")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["PROVED", "VIOLATED"])
        self.assertIn("counterexample 251", report.verification[1].detail)

    def test_interacting_or_unsupported_invariants_remain_unknown(self):
        for extra in (
            "[INV-02] Invariant: [[Load]] MUST >= 0\n",
            "Define: [[Latency]]\n  Range: [0, 250]\n\n"
            "[INV-02] Invariant: [[Latency]] MUST <= 250\n  Scope: Production\n",
        ):
            with self.subTest(extra=extra):
                path = self.invariant_document(extra=extra)
                report = check_file(path)
                self.assertTrue(all(result.status == "UNKNOWN" for result in report.verification))
                self.assertTrue(report.failed)

    def test_independent_rule_and_invariant_are_evaluated_separately(self):
        path = self.numeric_document()
        text = path.read_text(encoding="utf-8")
        text += (
            "\nDefine: [[Latency]]\n  Range: [0, 250]\n  Unit: ms\n\n"
            "[INV-01] Invariant: [[Latency]] MUST <= 250\n"
        )
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["PASS", "PROVED"])

        for altered in (
            text.replace("[[Latency]] MUST <= 250", "[[Load]] MUST <= 250"),
            text.replace("MUST [[Load]] <= 10\n", "MUST [[Load]] <= 10\n  Scope: Production\n"),
            text.replace("MUST [[Load]] <= 10\n", "MUST [[Load]] <= 10\n  When: [[Load]] is Active\n"),
            text.replace("  Range: [0, 250]", "  Range: [0, 250]\n  Formula: 5"),
        ):
            with self.subTest(altered=altered):
                path.write_text(altered, encoding="utf-8")
                report = check_file(path)
                self.assertTrue(all(result.status == "UNKNOWN" for result in report.verification))
                self.assertTrue(report.failed)

    def test_scoped_rule_can_coexist_with_an_independent_invariant(self):
        source = self.numeric_document(given="10")
        text = source.read_text(encoding="utf-8").replace(
            "[REQ-01] Rule:", "Define: [[Mode]]\n  Operating mode.\n\n[REQ-01] Rule:",
        ).replace(
            "MUST [[Load]] <= 10\n", "MUST [[Load]] <= 10\n  When: [[Mode]] is Active\n",
        ).replace(
            "  Given [[Load]] = 10\n", "  Given [[Mode]] is Active\n  And [[Load]] = 10\n",
        ) + (
            "\nDefine: [[Latency]]\n  Range: [0, 250]\n  Unit: ms\n\n"
            "[INV-01] Invariant: [[Latency]] MUST <= 250\n"
        )
        source.write_text(text, encoding="utf-8")
        report = check_file(source)
        self.assertEqual([item.status for item in report.verification], ["PASS", "PROVED"])

        source.write_text(
            text.replace("[[Mode]] is Active", "[[Latency]] is Active"), encoding="utf-8",
        )
        report = check_file(source)
        self.assertTrue(all(item.status == "UNKNOWN" for item in report.verification))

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

    def test_numeric_scenarios_validate_explicit_units_without_conversion(self):
        for unit, given, status in (
            ("ms", "10 ms", "PASS"),
            ("ms", "10 s", "UNKNOWN"),
            ("percent", "10%", "PASS"),
            ("percent", "10 %", "PASS"),
            ("percent", "10 percent", "PASS"),
            ("ms", "10%", "UNKNOWN"),
        ):
            with self.subTest(unit=unit, given=given):
                path = self.numeric_document(given=given)
                path.write_text(
                    path.read_text(encoding="utf-8").replace("Unit: percent", f"Unit: {unit}"),
                    encoding="utf-8",
                )
                report = check_file(path)
                self.assertEqual([item.status for item in report.verification], [status])
                self.assertEqual(report.failed, status != "PASS")

        path = self.numeric_document(given="10 ms")
        path.write_text(
            path.read_text(encoding="utf-8").replace("  Unit: percent\n", ""),
            encoding="utf-8",
        )
        self.assertEqual([item.status for item in check_file(path).verification], ["UNKNOWN"])

    def test_numeric_bounds_accept_only_matching_explicit_units(self):
        for unit, bound, expected in (
            ("ms", "10 ms", "PASS"),
            ("ms", "10 s", "UNKNOWN"),
            ("percent", "10%", "PASS"),
            ("ms", "10%", "UNKNOWN"),
        ):
            with self.subTest(unit=unit, bound=bound):
                path = self.numeric_document(limit=bound)
                path.write_text(
                    path.read_text(encoding="utf-8").replace("Unit: percent", f"Unit: {unit}"),
                    encoding="utf-8",
                )
                self.assertEqual([item.status for item in check_file(path).verification], [expected])
        for bound, expected in (("100%", "PROVED"), ("100 ms", "UNKNOWN")):
            with self.subTest(invariant=bound):
                report = check_file(self.invariant_document(bound=bound))
                self.assertEqual([item.status for item in report.verification], [expected])

    def test_independent_numeric_rules_can_be_checked_in_one_document(self):
        path = self.numeric_document()
        text = path.read_text(encoding="utf-8")
        text += (
            "\nDefine: [[Latency]]\n  Response time.\n  Unit: ms\n\n"
            "[REQ-02] Rule: [@Gateway] MUST [[Latency]] <= 250\n\n"
            "[CHECK-02] Check: Boundary\n  Verifies: [#REQ-02]\n"
            "  Given [[Latency]] = 250\n  Then [#REQ-02] is satisfied\n"
        )
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["PASS", "PASS"])
        self.assertFalse(report.failed)

    def test_numeric_rule_is_checked_only_under_matching_mode_assumption(self):
        path = self.numeric_document(given="10")
        text = path.read_text(encoding="utf-8").replace(
            "[REQ-01] Rule:", "Define: [[Operating Mode]]\n  Current gateway mode.\n\n[REQ-01] Rule:",
        ).replace(
            "MUST [[Load]] <= 10\n", "MUST [[Load]] <= 10\n  When: [[Operating Mode]] is Active\n",
        ).replace(
            "  Given [[Load]] = 10\n",
            "  Given [[Operating Mode]] is Active\n  And [[Load]] = 10\n",
        )
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["PASS"])
        self.assertIn("Operating Mode", report.verification[0].detail)
        self.assertIn("Active", report.verification[0].detail)

        for altered in (
            text.replace("Given [[Operating Mode]] is Active", "Given [[Operating Mode]] is Maintenance"),
            text.replace("  Given [[Operating Mode]] is Active\n  And ", "  Given "),
            text.replace("When: [[Operating Mode]] is Active", "When: [[Operating Mode]] is Active or Maintenance"),
            text.replace("  Current gateway mode.", "  Current gateway mode.\n  Value: Maintenance"),
        ):
            with self.subTest(altered=altered):
                path.write_text(altered, encoding="utf-8")
                report = check_file(path)
                self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
                self.assertTrue(report.failed)

    def test_shared_term_alias_and_unsupported_second_rule_are_unknown(self):
        for extra in (
            "[REQ-02] Rule: [@Gateway] MUST [[Other]] >= 0\n",
            "[REQ-02] Rule: [@Gateway] MUST [[Other]] stay low\n",
        ):
            with self.subTest(extra=extra):
                path = self.numeric_document()
                text = path.read_text(encoding="utf-8").replace(
                    "  Unit: percent", "  Unit: percent\n  Aliases: [[Other]]"
                )
                path.write_text(text + "\n" + extra, encoding="utf-8")
                report = check_file(path)
                self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
                self.assertTrue(report.failed)

    def test_independent_rules_reject_unsupported_attributes(self):
        path = self.numeric_document()
        text = path.read_text(encoding="utf-8")
        second = (
            "\nDefine: [[Latency]]\n  Response time.\n  Range: [0, 250]\n\n"
            "[REQ-02] Rule: [@Gateway] MUST [[Latency]] <= 250\n"
        )
        path.write_text(text + second, encoding="utf-8")
        self.assertEqual([result.status for result in check_file(path).verification], ["UNKNOWN"])

    def test_sla_example_verifies_only_the_three_table_boundaries(self):
        report = check_file(ROOT / "assets" / "examples" / "cloud-sla-01.norma.md")
        self.assertEqual([item for item in report.workspace.diagnostics if item.severity == "ERROR"], [])
        results = {result.block.anchor: result for result in report.verification}
        self.assertEqual(
            {anchor: results[anchor].status for anchor in ("SLA-TBL-T1", "SLA-TBL-T2", "SLA-TBL-T3")},
            {"SLA-TBL-T1": "PASS", "SLA-TBL-T2": "PASS", "SLA-TBL-T3": "PASS"},
        )
        for anchor, observed in (
            ("SLA-TBL-T1", "99.9% matched row 1 and produced 0%"),
            ("SLA-TBL-T2", "99.0% matched row 2 and produced 10%"),
            ("SLA-TBL-T3", "98.9% matched row 3 and produced 25%"),
        ):
            self.assertIn(observed, results[anchor].detail)
        self.assertEqual(results["SLA-01-T1"].status, "UNKNOWN")
        self.assertEqual(results["SLA-01-T2"].status, "UNKNOWN")
        self.assertEqual(results["SLA-02"].status, "UNKNOWN")
        self.assertTrue(report.failed)

    def test_first_match_uses_the_first_matching_row(self):
        rows = [(">= 0%", "10%"), (">= 50%", "20%")]
        for expected, status in (("10%", "PASS"), ("20%", "FAIL")):
            with self.subTest(expected=expected):
                report = check_file(self.table_document(given="75%", expected=expected, rows=rows))
                self.assertEqual([result.status for result in report.verification], [status])
                self.assertEqual(report.failed, status != "PASS")

    def test_unique_match_checks_overlaps_and_inclusive_boundaries(self):
        rows = [("<= 0%", "10%"), ("> 0%", "20%")]
        for given, expected in (("0%", "10%"), ("0.00000000000000000000000000001%", "20%")):
            with self.subTest(given=given):
                report = check_file(self.table_document(given=given, expected=expected, match=None, rows=rows))
                self.assertEqual([result.status for result in report.verification], ["PASS"])

        rows = [("< 0%", "10%"), ("> 10%", "20%"), (">= 5%", "30%")]
        report = check_file(self.table_document(given="-1%", expected="10%", match="unique", rows=rows))
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
        self.assertIn("overlap", report.verification[0].detail.lower())
        self.assertTrue(report.failed)

        rows = [("<= 0%", "10%"), (">= 0%", "20%")]
        report = check_file(self.table_document(given="0%", expected="10%", match="unique", rows=rows))
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
        self.assertIn("overlap", report.verification[0].detail.lower())

    def test_unmatched_and_unsupported_table_cases_are_unknown(self):
        cases = (
            {"given": "0%", "rows": [("> 0%", "10%")]},
            {"match": "collect-all"},
            {"rows": [(">= 0% or < -1%", "10%")]},
            {"given": "99.9"},
            {"input_unit": "seconds"},
            {"expected": "0"},
            {"extra_table": "  Scope: Production\n"},
            {"extra_check": "  And another assertion holds\n"},
            {"rows": [(">= 0%", "0%"), ("other cases", "10%")]},
            {"rows": [(">= 10% and < 10%", "0%")]},
        )
        for options in cases:
            with self.subTest(options=options):
                report = check_file(self.table_document(**options))
                self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
                self.assertTrue(report.failed)

    def test_table_output_formula_is_not_treated_as_an_independent_mapping(self):
        path = self.table_document()
        text = path.read_text(encoding="utf-8").replace(
            "  Service credit.\n", "  Service credit.\n  Formula: 7\n"
        )
        path.write_text(text, encoding="utf-8")
        report = check_file(path)
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])

    def test_table_check_does_not_ignore_amendments_in_entry_scope(self):
        imported = self.table_document()
        entry = self.document(
            "entry.md", "ENTRY",
            "[AMD-01] Amend: [#TABLE-TEST:TABLE-01]\n"
            "  Operation: replace\n"
            "  Content: New table contents.\n",
            fields=f"imports: [{imported.name}]\n",
        )
        report = check_file(entry)
        self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
        self.assertTrue(report.failed)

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

    def test_numeric_rule_rejects_duplicate_or_empty_units(self):
        for replacement in ("  Unit: percent\n  Unit: ms", "  Unit: "):
            with self.subTest(replacement=replacement):
                path = self.numeric_document()
                path.write_text(
                    path.read_text(encoding="utf-8").replace("  Unit: percent", replacement),
                    encoding="utf-8",
                )
                report = check_file(path)
                self.assertEqual([result.status for result in report.verification], ["UNKNOWN"])
                self.assertTrue(report.failed)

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

    def test_sss_and_ssdd_examples_do_not_claim_system_verification(self):
        examples = ROOT / "assets" / "examples"
        system_checks = {"CHK-01", "CHK-02", "CHK-03", "CHK-04", "CHK-05"}
        validator_checks = {"VCHK-01", "VCHK-02", "VCHK-03"}
        cases = (
            ("gateway-sss.norma.md", system_checks),
            ("gateway-ssdd.norma.md", system_checks | validator_checks),
            ("gateway-validator-sss.norma.md", system_checks | validator_checks),
            ("gateway-validator-ssdd.norma.md", system_checks | validator_checks),
        )
        for name, checks in cases:
            entry = examples / name
            with self.subTest(entry=entry.name):
                report = check_file(entry)
                self.assertEqual([item for item in report.workspace.diagnostics if item.severity == "ERROR"], [])
                self.assertEqual(
                    {result.block.anchor: result.status for result in report.verification},
                    {anchor: "UNKNOWN" for anchor in checks},
                )
                self.assertTrue(report.failed)

    def test_opt_in_traceability_inventory_resolves_cross_document_relations(self):
        source = ROOT / "assets" / "examples" / "gateway-ssdd.norma.md"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", "--traceability", str(source)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        relations = payload["relations"]
        self.assertTrue(all(relation["status"] == "resolved" for relation in relations))
        self.assertTrue(any(
            relation["source"]["doc_id"] == "EX-GW-SSDD"
            and relation["source"]["anchor"] == "DES-VALIDATOR"
            and relation["relation"] == "Satisfies"
            and relation["target"]["doc_id"] == "EX-GW-SSS"
            and relation["target"]["anchor"] == "REQ-01"
            for relation in relations
        ))
        self.assertTrue(any(
            relation["source"]["doc_id"] == "EX-VAL-SSS"
            and relation["relation"] == "Refines"
            and relation["target"]["anchor"] == "REQ-02"
            for relation in relations
        ))
        self.assertTrue(all(item["status"] == "UNKNOWN" for item in payload["verification"]))

    def test_traceability_inventory_reports_invalid_and_unresolved_relations(self):
        path = self.document(
            "entry.md", "ENTRY",
            "[SRC-01] Entity: Source\n"
            "  Cites: [#MISSING]\n"
            "  Refines: [#SRC-01], invalid\n",
        )
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", "--traceability", str(path)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual({relation["status"] for relation in payload["relations"]}, {"unresolved", "invalid"})
        self.assertTrue(any(diagnostic["code"] == "LINK-RELATION-ERR" for diagnostic in payload["diagnostics"]))
        self.assertTrue(all(relation["target"] is None for relation in payload["relations"]))

    def test_traceability_text_and_input_error_json(self):
        source = self.document(
            "entry.md", "ENTRY",
            "[SRC-01] Entity: Source\n\n"
            "[DES-01] Entity: Design\n  Satisfies: [#SRC-01]\n",
        )
        text = subprocess.run(
            [sys.executable, str(SCRIPT), "--traceability", str(source)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn("[ENTRY:DES-01] Satisfies [ENTRY:SRC-01] (resolved;", text.stdout)
        self.assertIn("not verification or a completeness assessment", text.stdout)

        missing = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", "--traceability", str(self.workdir / "missing.md")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(missing.returncode, 1)
        payload = json.loads(missing.stdout)
        self.assertTrue(payload["failed"])
        self.assertEqual(payload["relations"], [])

    def test_traceability_errors_prevent_a_numeric_pass(self):
        source = self.numeric_document()
        source.write_text(
            source.read_text(encoding="utf-8")
            + "\n[DES-01] Entity: Design\n  Satisfies: invalid\n",
            encoding="utf-8",
        )
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", "--traceability", str(source)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual([item["status"] for item in payload["verification"]], ["UNKNOWN"])
        self.assertTrue(any(item["code"] == "LINK-RELATION-ERR" for item in payload["diagnostics"]))

    def test_sss_and_ssdd_example_traceability_is_bidirectional_and_matches_tables(self):
        examples = ROOT / "assets" / "examples"
        system = (examples / "gateway-sss.norma.md").resolve()
        validator = (examples / "gateway-validator-sss.norma.md").resolve()
        cases = (
            (system, (examples / "gateway-ssdd.norma.md").resolve(),
             {"REQ-01", "REQ-02", "REQ-03"}, "Cites", system, "Entity"),
            (validator, (examples / "gateway-validator-ssdd.norma.md").resolve(),
             {"VREQ-01", "VREQ-02"}, "Refines", system, "Rule"),
        )

        def resolve_field(workspace, block, name):
            values = field_values(block, name)
            self.assertEqual(len(values), 1, f"{block.anchor} needs one {name} field")
            references = token_list(values[0], REFERENCE)
            self.assertTrue(references, f"{block.anchor} has an invalid {name} field")
            targets = set()
            for reference in references:
                matches = workspace.resolve(block.path, "id", reference)
                self.assertEqual(len(matches), 1, reference)
                targets.add(matches[0])
            return targets

        def resolve_cell(workspace, path, cell):
            references = REFERENCE.findall(cell)
            self.assertTrue(references, cell)
            targets = set()
            for reference in references:
                matches = workspace.resolve(path, "id", reference)
                self.assertEqual(len(matches), 1, reference)
                targets.add(matches[0])
            return targets

        validator_allocation = set()
        for source, design, expected, source_field, upstream, upstream_kind in cases:
            with self.subTest(design=design.name):
                report = check_file(design)
                workspace = report.workspace
                requirements = [
                    block for block in workspace.documents[source].blocks if block.kind == "Rule"
                ]
                self.assertEqual({block.anchor for block in requirements}, expected)
                allocations = {block: set() for block in requirements}
                origins = {}
                for requirement in requirements:
                    targets = resolve_field(workspace, requirement, source_field)
                    self.assertTrue(all(target.path == upstream and target.kind == upstream_kind for target in targets))
                    self.assertTrue(report.coverage[requirement], requirement.anchor)
                    origins[requirement.anchor] = {target.anchor for target in targets}

                components = [block for block in workspace.documents[design].blocks if block.kind == "Entity"]
                self.assertTrue(components)
                for component in components:
                    for target in resolve_field(workspace, component, "Satisfies"):
                        self.assertIn(target, allocations)
                        allocations[target].add(component)
                for requirement, assigned in allocations.items():
                    self.assertTrue(assigned, requirement.anchor)

                rows = [
                    line for line in workspace.documents[design].source.data.decode("utf-8").splitlines()
                    if line.startswith("| [#")
                ]
                self.assertEqual(len(rows), len(requirements))
                seen = set()
                for row in rows:
                    self.assertTrue(row.endswith("|"))
                    cells = [cell.strip() for cell in row[1:-1].split("|")]
                    self.assertEqual(len(cells), 4, row)
                    targets = resolve_cell(workspace, design, cells[0])
                    self.assertEqual(len(targets), 1)
                    requirement = next(iter(targets))
                    self.assertIn(requirement, allocations)
                    self.assertNotIn(requirement, seen)
                    self.assertEqual(resolve_cell(workspace, design, cells[1]), allocations[requirement])
                    self.assertEqual(resolve_cell(workspace, design, cells[2]), set(report.coverage[requirement]))
                    self.assertEqual(cells[3], "Not run")
                    seen.add(requirement)
                self.assertEqual(seen, set(requirements))

                qualification_rows = [
                    line for line in workspace.documents[source].source.data.decode("utf-8").splitlines()
                    if line.startswith("| [#")
                ]
                self.assertEqual(len(qualification_rows), len(requirements))
                qualified = set()
                for row in qualification_rows:
                    self.assertTrue(row.endswith("|"))
                    cells = [cell.strip() for cell in row[1:-1].split("|")]
                    self.assertEqual(len(cells), 4, row)
                    targets = resolve_cell(workspace, source, cells[0])
                    self.assertEqual(len(targets), 1)
                    requirement = next(iter(targets))
                    self.assertIn(requirement, allocations)
                    self.assertNotIn(requirement, qualified)
                    self.assertTrue(cells[1], requirement.anchor)
                    self.assertEqual(resolve_cell(workspace, source, cells[2]), set(report.coverage[requirement]))
                    self.assertEqual(cells[3], "Not run")
                    qualified.add(requirement)
                self.assertEqual(qualified, set(requirements))

                if source == system:
                    validator_component = next(block for block in components if block.anchor == "DES-VALIDATOR")
                    validator_allocation = {
                        requirement.anchor for requirement, assigned in allocations.items()
                        if validator_component in assigned
                    }
                else:
                    self.assertEqual(origins, {"VREQ-01": {"REQ-02"}, "VREQ-02": {"REQ-01"}})
                    self.assertEqual(set.union(*origins.values()), validator_allocation)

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

    def test_json_output_contains_structured_diagnostics_coverage_and_results(self):
        path = self.numeric_document(given="11")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", str(path)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(set(payload), {"schema_version", "entry", "failed", "diagnostics", "coverage", "verification"})
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(payload["entry"], path.name)
        self.assertTrue(payload["failed"])
        self.assertEqual(payload["diagnostics"], [])
        self.assertEqual(payload["coverage"][0]["anchor"], "REQ-01")
        self.assertEqual(payload["coverage"][0]["checks"][0]["anchor"], "CHECK-01")
        self.assertEqual(payload["verification"][0]["status"], "FAIL")
        self.assertEqual(payload["verification"][0]["file"], path.name)
        self.assertIsInstance(payload["verification"][0]["line"], int)
        self.assertEqual(
            set(payload["verification"][0]),
            {"file", "line", "doc_id", "anchor", "kind", "status", "detail"},
        )
        self.assertEqual(result.stderr, "")

    def test_json_diagnostics_include_exact_source_location(self):
        path = self.numeric_document()
        text = path.read_text(encoding="utf-8").replace(
            "[REQ-01] Rule: [@Gateway] MUST [[Load]] <= 10",
            '[REQ-01] Rule: "Missing actor and modality"',
        )
        path.write_text(text, encoding="utf-8")
        line = next(i for i, value in enumerate(text.splitlines(), 1) if value.startswith("[REQ-01]"))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", str(path)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        diagnostic = next(item for item in payload["diagnostics"] if item["code"] == "PARSE-ACTOR-ERR")
        self.assertEqual(
            set(diagnostic), {"severity", "code", "file", "line", "anchor", "span", "message", "fix"}
        )
        self.assertEqual(diagnostic["file"], path.name)
        self.assertEqual(diagnostic["line"], line)
        self.assertEqual(diagnostic["anchor"], "REQ-01")
        self.assertEqual(diagnostic["span"], '[REQ-01] Rule: "Missing actor and modality"')
        self.assertEqual(payload["verification"][0]["status"], "UNKNOWN")

    def test_json_output_covers_success_unknown_and_input_errors(self):
        for options, status, exit_code in (
            ({}, "PASS", 0),
            ({"extra_rule": "  Scope: Production\n"}, "UNKNOWN", 1),
        ):
            with self.subTest(status=status):
                path = self.numeric_document(**options)
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "--format", "json", str(path)],
                    cwd=self.workdir,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
                payload = json.loads(result.stdout)
                self.assertEqual(payload["failed"], exit_code != 0)
                self.assertEqual(payload["verification"][0]["status"], status)
        missing = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", str(self.workdir / "missing.md")],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(missing.returncode, 1)
        payload = json.loads(missing.stdout)
        self.assertTrue(payload["failed"])
        self.assertEqual(payload["diagnostics"][0]["code"], "PARSE-SYNTAX-ERR")
        self.assertIsNone(payload["diagnostics"][0]["line"])
        self.assertEqual(payload["coverage"], [])
        self.assertEqual(payload["verification"], [])
        self.assertEqual(missing.stderr, "")

    def test_json_reports_a_scoped_invariant_proof(self):
        path = self.invariant_document()
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--format", "json", str(path)],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["failed"])
        self.assertEqual(payload["verification"][0]["kind"], "Invariant")
        self.assertEqual(payload["verification"][0]["status"], "PROVED")
        self.assertIn("model", payload["verification"][0]["detail"].lower())


if __name__ == "__main__":
    unittest.main()
