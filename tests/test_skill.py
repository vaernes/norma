import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.preflight import parse_frontmatter


ROOT = Path(__file__).resolve().parents[1]


class SkillInstallationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.skill = root / "installed skills" / "norma"
        self.skill.mkdir(parents=True)
        for name in ("SKILL.md", "requirements.txt"):
            shutil.copy2(ROOT / name, self.skill / name)
        for name in ("scripts", "references", "assets"):
            shutil.copytree(
                ROOT / name,
                self.skill / name,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
        self.workspace = root / "workspace"
        self.workspace.mkdir()

    def test_installed_instructions_resolve_their_resources(self):
        metadata, body = parse_frontmatter((self.skill / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(metadata.get("name"), self.skill.name)
        self.assertTrue(metadata.get("description"))

        links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", body)
        self.assertTrue(links)
        for link in links:
            with self.subTest(link=link):
                target = (self.skill / link.split("#", 1)[0]).resolve()
                self.assertTrue(target.is_relative_to(self.skill.resolve()))
                self.assertTrue(target.exists(), link)

    def test_installed_tool_runs_from_another_workspace(self):
        script = self.skill / "scripts" / "preflight.py"
        example = self.skill / "assets" / "examples" / "multi-jurisdiction.norma.md"
        for runtime, code, verdict in (("any", 1, "FAIL"), ("air-gapped-only", 0, "PASS")):
            with self.subTest(runtime=runtime):
                result = subprocess.run(
                    [sys.executable, str(script), str(example)],
                    cwd=self.workspace,
                    env=dict(os.environ, NORMA_AI_RUNTIME=runtime, PYTHONDONTWRITEBYTECODE="1"),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                manifest = (self.workspace / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
                self.assertIn(f"**Gate Verdict:** **{verdict}**", manifest)
                self.assertIn("**Runtime Identity Verified:** **NO**", manifest)
                self.assertIn("**AI Authorization:** **NOT GRANTED**", manifest)

        closure = manifest.split("## Resolved File Closure", 1)[1]
        paths = re.findall(r"^\| `([^`]+)` \| `[0-9a-f]{64}` \|$", closure, re.MULTILINE)
        self.assertTrue(paths)
        resolved = {(self.workspace / path).resolve() for path in paths}
        self.assertIn((self.skill / "assets" / "profiles" / "classification.md").resolve(), resolved)
        for path in resolved:
            self.assertTrue(path.is_relative_to(self.skill.resolve()), str(path))

    def test_missing_argument_usage_points_to_installed_tool(self):
        script = self.skill / "scripts" / "preflight.py"
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=self.workspace,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn(f'"{script}"', result.stdout)

    def test_installed_tool_accepts_a_workspace_document(self):
        documents = self.workspace / "docs"
        documents.mkdir()
        document = documents / "requirements.norma.md"
        scheme = os.path.relpath(
            self.skill / "assets" / "profiles" / "classification.md",
            documents,
        ).replace(os.sep, "/").replace("'", "''")
        document.write_text(
            "---\n"
            f"classification_scheme: '{scheme}#NATION-B'\n"
            "classification: RESTRICTED\n"
            "default_portion: UNCLASSIFIED\n"
            "---\n\n# Requirements\n",
            encoding="utf-8",
        )
        result = subprocess.run(
            [sys.executable, str(self.skill / "scripts" / "preflight.py"), str(document)],
            cwd=self.workspace,
            env=dict(os.environ, NORMA_AI_RUNTIME="air-gapped-only", PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        manifest = (self.workspace / "build" / "preflight-manifest.md").read_text(encoding="utf-8")
        self.assertIn(str(Path("docs") / "requirements.norma.md"), manifest)
        self.assertIn(str(Path("assets") / "profiles" / "classification.md"), manifest)

    def test_installed_offline_checker_runs_from_another_workspace(self):
        script = self.skill / "scripts" / "check.py"
        example = self.skill / "assets" / "examples" / "telem-gw-01.norma.md"
        result = subprocess.run(
            [sys.executable, str(script), str(example)],
            cwd=self.workspace,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("[TELEM-GW-01:GW-01] -> [TELEM-GW-01:GW-01-T1]", result.stdout)
        self.assertIn("UNKNOWN", result.stdout)
        self.assertNotIn("[ERROR]", result.stdout)
        self.assertFalse((self.workspace / "build").exists())


if __name__ == "__main__":
    unittest.main()
