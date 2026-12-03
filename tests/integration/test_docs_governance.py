# -*- coding: utf-8 -*-
"""
Barreira automática de governança de documentação ("Docs as Code").

Garante que documentação, código-fonte, scripts, suíte de testes e `.env.example`
permaneçam permanentemente sincronizados a cada alteração no repositório.
"""
import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DOCS_DIR = REPO_ROOT / "Docs"
README_PATH = REPO_ROOT / "README.md"
AGENTS_PATH = REPO_ROOT / "AGENTS.md"
DOCS_README_PATH = DOCS_DIR / "README.md"
TEST_DOC_PATH = DOCS_DIR / "testes" / "suite_de_testes_automatizados.md"
ENV_EXAMPLE_PATH = REPO_ROOT / ".env.example"

# Pastas de runtime / gitignored que podem ser referenciadas em exemplos sem existir em CI limpo
RUNTIME_IGNORED_PREFIXES = ("data/", "logs/", ".env")

# Variáveis de ambiente padrão de sistema operacional/runtime (não são configuração do app)
SYSTEM_ENV_ALLOWLIST = {
    "PATH",
    "HOME",
    "USER",
    "SHELL",
    "PWD",
    "LANG",
    "LC_ALL",
    "PYTHONPATH",
    "PYTEST_CURRENT_TEST",
    "CI",
    "TERM",
}


class TestDocsGovernance(unittest.TestCase):
    """Valida integridade estrutural, links, indexação e variáveis de ambiente (Docs as Code)."""

    def test_no_orphan_docs_in_docs_and_root_readme(self):
        docs_readme = DOCS_README_PATH.read_text(encoding="utf-8")
        root_readme = README_PATH.read_text(encoding="utf-8")

        missing_in_docs_readme = []
        missing_in_root_readme = []

        for md_file in sorted(DOCS_DIR.rglob("*.md")):
            if md_file == DOCS_README_PATH:
                continue
            rel_from_docs = md_file.relative_to(DOCS_DIR).as_posix()
            rel_from_root = md_file.relative_to(REPO_ROOT).as_posix()

            if rel_from_docs not in docs_readme:
                missing_in_docs_readme.append(rel_from_docs)
            if rel_from_root not in root_readme:
                missing_in_root_readme.append(rel_from_root)

        self.assertEqual(
            missing_in_docs_readme,
            [],
            f"Arquivos em Docs/ órfãos (não indexados em Docs/README.md): {missing_in_docs_readme}",
        )
        self.assertEqual(
            missing_in_root_readme,
            [],
            f"Arquivos em Docs/ órfãos (não indexados em README.md): {missing_in_root_readme}",
        )

    def test_all_modules_scripts_and_tests_documented(self):
        agents_text = AGENTS_PATH.read_text(encoding="utf-8")
        readme_text = README_PATH.read_text(encoding="utf-8")
        test_doc_text = TEST_DOC_PATH.read_text(encoding="utf-8")
        main_docs = agents_text + "\n" + readme_text

        undocumented_src = []
        for py_file in sorted((REPO_ROOT / "src").rglob("*.py")):
            if py_file.name == "__init__.py":
                continue
            if py_file.name not in main_docs:
                undocumented_src.append(py_file.relative_to(REPO_ROOT).as_posix())

        undocumented_scripts = []
        for script_file in sorted((REPO_ROOT / "scripts").glob("*.py")):
            if script_file.name == "__init__.py":
                continue
            if script_file.name not in main_docs:
                undocumented_scripts.append(script_file.relative_to(REPO_ROOT).as_posix())

        undocumented_tests = []
        for test_file in sorted((REPO_ROOT / "tests").rglob("*.py")):
            if test_file.name == "__init__.py":
                continue
            if test_file.name not in test_doc_text:
                undocumented_tests.append(test_file.relative_to(REPO_ROOT).as_posix())

        self.assertEqual(
            undocumented_src,
            [],
            f"Módulos em src/ ausentes em AGENTS.md/README.md: {undocumented_src}",
        )
        self.assertEqual(
            undocumented_scripts,
            [],
            f"Scripts em scripts/ ausentes em AGENTS.md/README.md: {undocumented_scripts}",
        )
        self.assertEqual(
            undocumented_tests,
            [],
            f"Arquivos de teste ausentes em Docs/testes/suite_de_testes_automatizados.md: {undocumented_tests}",
        )

    def test_no_broken_relative_markdown_links(self):
        md_files = [README_PATH, AGENTS_PATH] + sorted(DOCS_DIR.rglob("*.md"))
        link_re = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
        fenced_code_re = re.compile(r"```.*?```", re.DOTALL)
        inline_code_re = re.compile(r"`[^`]+`")

        broken_links = []
        for md_file in md_files:
            raw = md_file.read_text(encoding="utf-8")
            cleaned = fenced_code_re.sub("", raw)
            cleaned = inline_code_re.sub("", cleaned)

            for match in link_re.finditer(cleaned):
                target = match.group(1).strip().strip("<>")
                if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = target.split("#", 1)[0].strip()
                if not target_path:
                    continue
                normalized = target_path.lstrip("./")
                if normalized.startswith(RUNTIME_IGNORED_PREFIXES):
                    continue

                resolved = (md_file.parent / target_path).resolve()
                if not resolved.exists():
                    rel_md = md_file.relative_to(REPO_ROOT).as_posix()
                    broken_links.append(f"{rel_md} -> {target}")

        self.assertEqual(
            broken_links,
            [],
            f"Links Markdown relativos quebrados detectados: {broken_links}",
        )

    def test_all_docs_have_valid_h1_title(self):
        missing_h1 = []
        for md_file in sorted(DOCS_DIR.rglob("*.md")):
            lines = md_file.read_text(encoding="utf-8").splitlines()
            has_h1 = any(re.match(r"^#\s+\S+", line) for line in lines)
            if not has_h1:
                missing_h1.append(md_file.relative_to(REPO_ROOT).as_posix())

        self.assertEqual(
            missing_h1,
            [],
            f"Arquivos em Docs/ sem título '# H1' válido: {missing_h1}",
        )

    def test_all_env_vars_in_code_documented_in_env_example(self):
        self.assertTrue(ENV_EXAMPLE_PATH.exists(), ".env.example não encontrado na raiz do projeto.")
        env_example_text = ENV_EXAMPLE_PATH.read_text(encoding="utf-8")
        documented_vars = set(re.findall(r"^\s*#?\s*([A-Z][A-Z0-9_]+)=", env_example_text, re.MULTILINE))

        env_read_re = re.compile(
            r"""os\.(?:getenv|environ\.get)\(\s*['"]([A-Z][A-Z0-9_]+)['"]"""
            r"""|os\.environ\[\s*['"]([A-Z][A-Z0-9_]+)['"]\s*\]"""
        )

        scan_files = [REPO_ROOT / "dashboard.py"]
        scan_files.extend(sorted((REPO_ROOT / "src").rglob("*.py")))
        scan_files.extend(sorted((REPO_ROOT / "scripts").glob("*.py")))

        undocumented_envs = {}
        for py_file in scan_files:
            content = py_file.read_text(encoding="utf-8", errors="ignore")
            for match in env_read_re.finditer(content):
                var_name = match.group(1) or match.group(2)
                if var_name in SYSTEM_ENV_ALLOWLIST:
                    continue
                if var_name not in documented_vars:
                    undocumented_envs.setdefault(var_name, []).append(
                        py_file.relative_to(REPO_ROOT).as_posix()
                    )

        self.assertEqual(
            undocumented_envs,
            {},
            f"Variáveis de ambiente lidas no código mas ausentes em .env.example: {undocumented_envs}",
        )


if __name__ == "__main__":
    unittest.main()
