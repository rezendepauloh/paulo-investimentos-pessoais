import re
import subprocess
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


class TestVersioning(unittest.TestCase):
    def test_version_file_exists_and_is_semver(self):
        version_file = ROOT_DIR / "VERSION"
        self.assertTrue(version_file.is_file(), "Arquivo VERSION não encontrado na raiz.")
        version = version_file.read_text(encoding="utf-8").strip()
        self.assertRegex(
            version,
            SEMVER_RE,
            f"VERSION ('{version}') deve seguir o formato SemVer X.Y.Z.",
        )

    def test_pyproject_synced_with_version_if_present(self):
        pyproject = ROOT_DIR / "pyproject.toml"
        if not pyproject.exists():
            return
        version = (ROOT_DIR / "VERSION").read_text(encoding="utf-8").strip()
        content = pyproject.read_text(encoding="utf-8")
        match = re.search(r'^version\s*=\s*"([^"]+)"', content, re.MULTILINE)
        self.assertIsNotNone(match, "Campo 'version' não encontrado em pyproject.toml.")
        self.assertEqual(
            match.group(1),
            version,
            f"pyproject.toml ({match.group(1)}) está dessincronizado com VERSION ({version}).",
        )

    def test_functional_changes_require_version_bump(self):
        try:
            res = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=ROOT_DIR,
                capture_output=True,
                text=True,
                check=True,
            )
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("Git não disponível para verificar alterações no working tree.")

        changed_files = [
            line[3:].strip().split(" -> ")[-1]
            for line in res.stdout.splitlines()
            if line.strip()
        ]
        functional_changes = [
            f
            for f in changed_files
            if f.startswith("src/") or f == "dashboard.py"
        ]
        if functional_changes and "VERSION" not in changed_files:
            self.fail(
                "Alterações funcionais detectadas sem atualização em VERSION: "
                + ", ".join(functional_changes)
            )


if __name__ == "__main__":
    unittest.main()
