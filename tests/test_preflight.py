import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "preflight.py"
SCHEME = ROOT / "assets" / "policy" / "classification.md"


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.workdir = Path(self.directory.name)

    def document(self, fields="", body="Ordinary prose.\n", name="document.norma.md"):
        path = self.workdir / name
        path.write_text(
            "---\n"
            "spec_version: '1.0'\n"
            "doc_id: TEST-DOC\n"
            "title: Test document\n"
            "version: 1.0.0\n"
            "status: draft\n"
            f"{fields}"
            "---\n"
            f"{body}",
            encoding="utf-8",
        )
        return path

    def run_preflight(self, path, runtime="any"):
        env = dict(os.environ, NORMA_AI_RUNTIME=runtime, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(path)],
            cwd=self.workdir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def national_fields(self, classification="UNCLASSIFIED"):
        return (
            f"classification_scheme: '{SCHEME}#NAT-SEC'\n"
            f"classification: {classification}\n"
            "default_portion: UNCLASSIFIED\n"
        )

    def multi_scheme_fields(self):
        profile_a = self.workdir / "classification-a.md"
        profile_a.write_text(
            "[NATION-A] ClassificationScheme: First jurisdiction\n"
            "  Levels:\n"
            "    0: ÅPEN | Mark: (A0) | AI-Runtime: any\n"
            "    1: CONFIDENTIAL | Mark: (A1) | AI-Runtime: private-tenant\n"
            "    2: STRENGT HEMMELIG | Mark: (A2) | AI-Runtime: air-gapped-only\n"
            "  Caveats: [A-ONLY]\n",
            encoding="utf-8",
        )
        profile_b = self.workdir / "classification-b.md"
        profile_b.write_text(
            "[NATION-B] ClassificationScheme: Second jurisdiction\n"
            "  Levels:\n"
            "    0: OFFEN | Mark: (B0) | AI-Runtime: any\n"
            "    1: CONFIDENTIAL | Mark: (B1) | AI-Runtime: air-gapped-only\n"
            "  Caveats: [B-ONLY]\n",
            encoding="utf-8",
        )
        return (
            "classification_schemes:\n"
            f"  NATION-A: '{profile_a}#NATION-A'\n"
            f"  NATION-B: '{profile_b}#NATION-B'\n"
            "classification:\n"
            "  NATION-A: ÅPEN\n"
            "  NATION-B: OFFEN\n"
        )

    def assert_rejected(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        diagnostics = self.workdir / "build" / "diagnostics.md"
        self.assertTrue(diagnostics.exists(), result.stderr)
        self.assertIn("[ERROR]", diagnostics.read_text(encoding="utf-8"))

    def test_existing_restricted_example_requires_air_gap(self):
        example = ROOT / "assets" / "examples" / "telem-gw-01.norma.md"
        allowed = self.run_preflight(example, "air-gapped-only")
        blocked = self.run_preflight(example, "any")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assert_rejected(blocked)

    def test_existing_corporate_example_requires_air_gap(self):
        example = ROOT / "assets" / "examples" / "cloud-sla-01.norma.md"
        self.assert_rejected(self.run_preflight(example, "any"))
        allowed = self.run_preflight(example, "air-gapped-only")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("| `CORP-SEC` | `CONFIDENTIAL` |", manifest)

    def test_plain_markdown_remains_usable(self):
        path = self.workdir / "draft.md"
        path.write_text("# A draft\n\nOrdinary prose.\n", encoding="utf-8")
        result = self.run_preflight(path)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_yaml_inline_comment_does_not_hide_restricted_classification(self):
        path = self.document(self.national_fields("RESTRICTED # classified"))
        self.assert_rejected(self.run_preflight(path))

    def test_unknown_classification_fails_closed(self):
        path = self.document(self.national_fields("RESTRCTED"))
        self.assert_rejected(self.run_preflight(path))

    def test_unknown_default_portion_fails_closed(self):
        fields = (
            f"classification_scheme: '{SCHEME}#NAT-SEC'\n"
            "classification: UNCLASSIFIED\n"
            "default_portion: RESTRCTED\n"
        )
        self.assert_rejected(self.run_preflight(self.document(fields)))

    def test_unknown_caveat_fails_closed(self):
        fields = self.national_fields() + "caveats: [UNRECOGNIZED]\n"
        self.assert_rejected(self.run_preflight(self.document(fields)))

    def test_scheme_without_levels_fails_closed(self):
        scheme = self.workdir / "empty-scheme.md"
        scheme.write_text("[EMPTY] ClassificationScheme: Empty\n", encoding="utf-8")
        fields = f"classification_scheme: '{scheme}#EMPTY'\nclassification: SECRET\n"
        self.assert_rejected(self.run_preflight(self.document(fields)))

    def test_classification_without_a_scheme_fails_closed(self):
        self.assert_rejected(self.run_preflight(self.document("classification: RESTRICTED\n")))

    def test_duplicate_yaml_keys_fail_closed(self):
        fields = self.national_fields("RESTRICTED") + "classification: UNCLASSIFIED\n"
        self.assert_rejected(self.run_preflight(self.document(fields)))

    def test_malformed_yaml_fails_closed(self):
        fields = f"classification_scheme: '{SCHEME}#NAT-SEC'\nclassification: [UNCLASSIFIED\n"
        self.assert_rejected(self.run_preflight(self.document(fields)))

    def test_bom_cannot_hide_frontmatter(self):
        path = self.document(self.national_fields("RESTRICTED"))
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
        self.assert_rejected(self.run_preflight(path))

    def test_delayed_frontmatter_cannot_hide_classification(self):
        path = self.document(self.national_fields("RESTRICTED"))
        path.write_bytes(b"\n" + path.read_bytes())
        self.assert_rejected(self.run_preflight(path))

    def test_malformed_scheme_level_row_fails_closed(self):
        scheme = self.workdir / "malformed-scheme.md"
        scheme.write_text(
            "[CUSTOM] ClassificationScheme: Example\n"
            "  Levels:\n"
            "    0: OPEN | Mark: (O) | AI-Runtime: any\n"
            "   1: SECRET | Mark: (S) | AI-Runtime: human-only\n",
            encoding="utf-8",
        )
        path = self.document(f"classification_scheme: '{scheme}#CUSTOM'\nclassification: OPEN\n")
        self.assert_rejected(self.run_preflight(path))

    def test_scheme_level_cannot_collide_with_reference_syntax(self):
        scheme = self.workdir / "ambiguous-scheme.md"
        scheme.write_text(
            "[CUSTOM] ClassificationScheme: Example\n"
            "  Levels:\n"
            "    0: OPEN | Mark: (O) | AI-Runtime: any\n"
            "    1: #SECRET | Mark: (S) | AI-Runtime: human-only\n",
            encoding="utf-8",
        )
        path = self.document(f"classification_scheme: '{scheme}#CUSTOM'\nclassification: OPEN\n")
        self.assert_rejected(self.run_preflight(path))

    def test_unknown_inline_classification_fails_closed(self):
        path = self.document(self.national_fields(), "{RESTRCTED: sensitive content}\n")
        self.assert_rejected(self.run_preflight(path))

    def test_unknown_anchored_portion_fails_closed(self):
        path = self.document(
            self.national_fields(),
            "[RULE-01] [RESTRCTED] Rule: [@Owner] MUST protect the content.\n",
        )
        self.assert_rejected(self.run_preflight(path))

    def test_unknown_heading_portion_fails_closed(self):
        path = self.document(self.national_fields(), "# [RESTRCTED] Sensitive section\n")
        self.assert_rejected(self.run_preflight(path))

    def test_unclosed_portion_mark_fails_closed(self):
        path = self.document(
            self.national_fields(),
            "[RULE-01] [RESTRICTED // REL-NATO Rule: sensitive content\n",
        )
        self.assert_rejected(self.run_preflight(path))

    def test_unclosed_portion_after_even_backslashes_fails_closed(self):
        path = self.document(
            self.national_fields(),
            r"[RULE-01] \\[RESTRICTED: sensitive content" + "\n",
        )
        self.assert_rejected(self.run_preflight(path))

    def test_escaped_literal_portion_is_not_a_mark(self):
        path = self.document(self.national_fields(), r"Literal \[RESTRICTED] notation." + "\n")
        result = self.run_preflight(path)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_even_backslashes_do_not_escape_a_portion(self):
        path = self.document(self.national_fields(), r"\\[RESTRICTED] Sensitive." + "\n")
        self.assert_rejected(self.run_preflight(path))

    def test_classified_heading_can_disambiguate_its_anchor(self):
        path = self.document(
            self.national_fields(),
            "# [SEC-01] [NAT-SEC:UNCLASSIFIED] Public section\n",
        )
        result = self.run_preflight(path)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_multiple_national_schemes_are_checked_independently(self):
        path = self.document(
            self.multi_scheme_fields(),
            "[RULE-01] [NATION-A:CONFIDENTIAL] [NATION-B:CONFIDENTIAL] "
            "Rule: [@Owner] MUST protect the content.\n",
        )
        blocked = self.run_preflight(path, "private-tenant")
        self.assert_rejected(blocked)
        allowed = self.run_preflight(path, "air-gapped-only")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("| `NATION-A` | `CONFIDENTIAL` |", manifest)
        self.assertIn("| `NATION-B` | `CONFIDENTIAL` |", manifest)

    def test_profile_level_names_can_contain_unicode_and_spaces(self):
        fields = self.multi_scheme_fields().replace("NATION-A: ÅPEN", "NATION-A: STRENGT HEMMELIG")
        path = self.document(fields)
        self.assert_rejected(self.run_preflight(path, "any"))
        allowed = self.run_preflight(path, "air-gapped-only")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_ambiguous_unqualified_portion_fails_closed(self):
        path = self.document(
            self.multi_scheme_fields(),
            "[RULE-01] [CONFIDENTIAL] Rule: [@Owner] MUST protect the content.\n",
        )
        result = self.run_preflight(path, "air-gapped-only")
        self.assert_rejected(result)
        self.assertIn("ambiguous", result.stderr.lower())

    def test_import_uses_its_own_classification_scheme(self):
        self.document(
            f"classification_scheme: '{SCHEME}#CORP-SEC'\n"
            "classification: STRICTLY-CONFIDENTIAL\n",
            name="corporate.norma.md",
        )
        fields = self.national_fields() + "imports: [corporate.norma.md]\n"
        path = self.document(fields)
        self.assert_rejected(self.run_preflight(path, "any"))
        allowed = self.run_preflight(path, "air-gapped-only")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_namespace_collision_between_imported_schemes_fails_closed(self):
        self.multi_scheme_fields()
        for name, profile, scheme, level in (
            ("first.norma.md", "classification-a.md", "NATION-A", "ÅPEN"),
            ("second.norma.md", "classification-b.md", "NATION-B", "OFFEN"),
        ):
            fields = (
                "classification_schemes:\n"
                f"  SHARED: '{self.workdir / profile}#{scheme}'\n"
                "classification:\n"
                f"  SHARED: {level}\n"
            )
            self.document(fields, name=name)
        path = self.document("imports: [first.norma.md, second.norma.md]\n")
        self.assert_rejected(self.run_preflight(path, "air-gapped-only"))

    def test_strongest_runtime_wins_even_below_the_highest_scheme_rank(self):
        scheme = self.workdir / "nonmonotonic-scheme.md"
        scheme.write_text(
            "[CUSTOM] ClassificationScheme: Example\n"
            "  Levels:\n"
            "    0: OPEN | Mark: (O) | AI-Runtime: any\n"
            "    1: MANUAL | Mark: (M) | AI-Runtime: human-only\n"
            "    2: HIGH | Mark: (H) | AI-Runtime: any\n",
            encoding="utf-8",
        )
        path = self.document(
            f"classification_scheme: '{scheme}#CUSTOM'\nclassification: HIGH\n",
            "[RULE-01] [MANUAL] Rule: [@Owner] MUST review the content.\n",
        )
        self.assert_rejected(self.run_preflight(path, "air-gapped-only"))
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("**Required AI-Runtime:** `human-only`", manifest)

    def test_remote_import_fails_closed(self):
        path = self.document("imports: ['https://example.invalid/restricted.md']\n")
        self.assert_rejected(self.run_preflight(path))

    def test_classification_profile_is_in_the_scanned_manifest(self):
        path = self.document(self.national_fields())
        result = self.run_preflight(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn(os.path.relpath(SCHEME, self.workdir), manifest)

    def test_profile_default_import_is_in_the_closure(self):
        self.document(self.national_fields("RESTRICTED"), name="restricted.norma.md")
        (self.workdir / "profile.md").write_text(
            "[PROFILE] Profile: Example\n"
            "  Default-Imports: [restricted.norma.md]\n",
            encoding="utf-8",
        )
        path = self.document("profile: profile.md\n")
        self.assert_rejected(self.run_preflight(path))

    def test_transitive_unconfigured_import_is_scanned_with_known_schemes(self):
        (self.workdir / "child.md").write_text(
            "# [SECRET] Sensitive section\n\nSensitive content.\n",
            encoding="utf-8",
        )
        self.document(
            self.national_fields() + "imports: [child.md]\n",
            name="parent.norma.md",
        )
        path = self.document("imports: [parent.norma.md]\n")
        self.assert_rejected(self.run_preflight(path, "air-gapped-only"))

    def test_qualified_inline_span_uses_the_named_scheme(self):
        path = self.document(
            self.multi_scheme_fields(),
            "Value: {NATION-B:CONFIDENTIAL // B-ONLY: protected content}\n",
        )
        self.assert_rejected(self.run_preflight(path, "private-tenant"))
        allowed = self.run_preflight(path, "air-gapped-only")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_unclosed_inline_span_fails_closed(self):
        path = self.document(self.national_fields(), "{RESTRICTED: sensitive content\n")
        self.assert_rejected(self.run_preflight(path, "air-gapped-only"))

    def test_nested_classified_spans_must_be_balanced(self):
        fields = self.multi_scheme_fields()
        incomplete = self.document(fields, "{NATION-A:CONFIDENTIAL: {NATION-B:CONFIDENTIAL: data}\n")
        self.assert_rejected(self.run_preflight(incomplete, "air-gapped-only"))
        complete = self.document(fields, "{NATION-A:CONFIDENTIAL: {NATION-B:CONFIDENTIAL: data}}\n")
        result = self.run_preflight(complete, "air-gapped-only")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_multiword_inline_level_fails_closed(self):
        path = self.document(self.multi_scheme_fields(), "{STRENGT HEMMELI: sensitive content}\n")
        self.assert_rejected(self.run_preflight(path, "air-gapped-only"))

    def test_unknown_lowercase_inline_level_fails_closed(self):
        path = self.document(self.national_fields(), "{restrcted: sensitive content}\n")
        self.assert_rejected(self.run_preflight(path))

    def test_escaped_literal_brace_is_not_a_classification_span(self):
        path = self.document(self.national_fields(), r"Use \{key: value} as literal notation." + "\n")
        result = self.run_preflight(path)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_even_backslashes_do_not_escape_a_classification_span(self):
        path = self.document(self.national_fields(), r"\\{RESTRCTED: sensitive content}" + "\n")
        self.assert_rejected(self.run_preflight(path))

    def test_manifest_contains_full_source_hash(self):
        path = self.document(self.national_fields())
        result = self.run_preflight(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(path.read_bytes()).hexdigest(), manifest)

    def test_manifest_does_not_authorize_an_unverified_runtime(self):
        path = self.document(self.national_fields("RESTRICTED"))
        result = self.run_preflight(path, "air-gapped-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("**Runtime Identity Verified:** **NO**", manifest)
        self.assertIn("**AI Authorization:** **NOT GRANTED**", manifest)

    def test_human_only_is_not_an_ai_runtime(self):
        path = self.document(self.national_fields("RESTRICTED"))
        self.assert_rejected(self.run_preflight(path, "human-only"))

    def test_no_runtime_cannot_pass_even_for_a_plain_draft(self):
        path = self.workdir / "draft.md"
        path.write_text("# A draft\n\nOrdinary prose.\n", encoding="utf-8")
        self.assert_rejected(self.run_preflight(path, "none"))

    def test_assessment_retains_the_exact_scanned_bytes(self):
        from scripts import preflight

        path = self.document(self.national_fields())
        original = path.read_bytes()
        original_scan = preflight.scan_marks

        def mutate_after_scan(document, schemes):
            findings = original_scan(document, schemes)
            if document.path == path:
                path.write_bytes(b"Changed after the security scan.")
            return findings

        with patch.object(preflight, "scan_marks", side_effect=mutate_after_scan):
            assessment = preflight.assess_sources(path, "any", self.workdir)
        self.assertEqual(assessment.documents[path].data, original)
        self.assertNotEqual(path.read_bytes(), original)
        with self.assertRaises(TypeError):
            assessment.documents[path] = assessment.documents[path]

    def test_manifest_hashes_the_scanned_snapshot_after_source_changes(self):
        from scripts import preflight

        path = self.document(self.national_fields())
        original = path.read_bytes()
        original_scan = preflight.scan_marks

        def mutate_after_scan(document, schemes):
            findings = original_scan(document, schemes)
            if document.path == path:
                path.write_bytes(b"Changed after the security scan.")
            return findings

        build_dir = self.workdir / "build"
        build_dir.mkdir()
        with patch.object(preflight, "scan_marks", side_effect=mutate_after_scan):
            result = preflight.run_preflight(path, "any", self.workdir, build_dir)
        self.assertEqual(result, 0)
        manifest = (build_dir / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(original).hexdigest(), manifest)
        self.assertNotIn(hashlib.sha256(path.read_bytes()).hexdigest(), manifest)

    def test_failure_overwrites_a_previous_pass_manifest(self):
        path = self.document(self.national_fields())
        self.assertEqual(self.run_preflight(path).returncode, 0)
        path.write_text("---\nclassification: [broken\n---\n", encoding="utf-8")
        self.assert_rejected(self.run_preflight(path))
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("**FAIL**", manifest)
        self.assertNotIn("**PASS**", manifest)

    def test_bundled_multi_jurisdiction_example(self):
        path = ROOT / "assets" / "examples" / "multi-jurisdiction.norma.md"
        self.assertTrue(path.is_file(), "The multi-jurisdiction example is missing")
        self.assert_rejected(self.run_preflight(path, "any"))
        allowed = self.run_preflight(path, "air-gapped-only")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        manifest = (self.workdir / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn("| `NATION-A` | `CONTROLLED` |", manifest)
        self.assertIn("| `NATION-B` | `RESTRICTED` |", manifest)


if __name__ == "__main__":
    unittest.main()
