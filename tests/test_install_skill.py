import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install_skill.py"


class SkillInstallerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()

    def run_installer(self, answers, cwd=None):
        environment = dict(os.environ, HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(
            [sys.executable, str(INSTALLER)],
            input=answers,
            cwd=cwd or self.workspace,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_installs_product_skill_to_workspace(self):
        result = self.run_installer("2\n1\n")

        destination = self.workspace / ".github" / "skills" / "norma"
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((destination / "SKILL.md").is_file())
        self.assertTrue((destination / "scripts" / "preflight.py").is_file())
        self.assertFalse((destination / ".git").exists())
        self.assertFalse((destination / "tests").exists())
        self.assertFalse((destination / "pyproject.toml").exists())
        self.assertIn(str(destination), result.stdout)

    def test_installs_product_skill_user_wide_independent_of_cwd(self):
        result = self.run_installer("1\n4\n")

        destination = self.home / ".claude" / "skills" / "norma"
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((destination / "SKILL.md").is_file())
        self.assertIn("Claude Code", result.stdout)

    def test_existing_installation_is_not_overwritten(self):
        destination = self.workspace / ".github" / "skills" / "norma"
        destination.mkdir(parents=True)
        marker = destination / "keep.txt"
        marker.write_text("existing", encoding="utf-8")

        result = self.run_installer("2\n1\n")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(marker.read_text(encoding="utf-8"), "existing")
        self.assertIn("refusing to overwrite", result.stderr)


if __name__ == "__main__":
    unittest.main()
