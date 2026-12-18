# -*- coding: utf-8 -*-
"""
Barreira automática de governança de documentação ("Docs as Code").

Garante que documentação, código-fonte, scripts, suíte de testes e `.env.example`
permaneçam permanentemente sincronizados a cada alteração no repositório.
"""
import ast
import re
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DOCS_DIR = REPO_ROOT / "Docs"
README_PATH = REPO_ROOT / "README.md"
README_PT_PATH = REPO_ROOT / "README.pt-BR.md"
AGENTS_PATH = REPO_ROOT / "AGENTS.md"
DOCS_README_PATH = DOCS_DIR / "README.md"
DOCS_README_PT_PATH = DOCS_DIR / "README.pt-BR.md"
TEST_DOC_PATH = DOCS_DIR / "testes" / "suite_de_testes_automatizados.md"
ENV_EXAMPLE_PATH = REPO_ROOT / ".env.example"
LAUNCHER_PATH = REPO_ROOT / "00-iniciar.sh"
I18N_SCRIPT_PATH = REPO_ROOT / "scripts" / "check-docs-i18n.sh"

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

    def test_bilingual_docs_parity_script(self):
        self.assertTrue(I18N_SCRIPT_PATH.exists(), "Script scripts/check-docs-i18n.sh não encontrado.")
        result = subprocess.run(
            ["bash", str(I18N_SCRIPT_PATH)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"Falha na validação bilíngue (check-docs-i18n.sh):\nSTDOUT: {result.stdout}\nSTDERR: {result.stderr}",
        )

    def test_no_orphan_docs_in_docs_and_root_readme(self):
        docs_readme = DOCS_README_PATH.read_text(encoding="utf-8")
        docs_readme_pt = DOCS_README_PT_PATH.read_text(encoding="utf-8")
        root_readme = README_PATH.read_text(encoding="utf-8")
        root_readme_pt = README_PT_PATH.read_text(encoding="utf-8")

        missing_in_docs_readme = []
        missing_in_root_readme = []
        missing_in_docs_readme_pt = []
        missing_in_root_readme_pt = []

        for md_file in sorted(DOCS_DIR.rglob("*.md")):
            if md_file in (DOCS_README_PATH, DOCS_README_PT_PATH):
                continue
            rel_from_docs = md_file.relative_to(DOCS_DIR).as_posix()
            rel_from_root = md_file.relative_to(REPO_ROOT).as_posix()

            if md_file.name.endswith(".pt-BR.md"):
                if rel_from_docs not in docs_readme_pt:
                    missing_in_docs_readme_pt.append(rel_from_docs)
                if rel_from_root not in root_readme_pt:
                    missing_in_root_readme_pt.append(rel_from_root)
            else:
                if rel_from_docs not in docs_readme:
                    missing_in_docs_readme.append(rel_from_docs)
                if rel_from_root not in root_readme:
                    missing_in_root_readme.append(rel_from_root)

        self.assertEqual(
            missing_in_docs_readme,
            [],
            f"Arquivos EN em Docs/ órfãos (não indexados em Docs/README.md): {missing_in_docs_readme}",
        )
        self.assertEqual(
            missing_in_root_readme,
            [],
            f"Arquivos EN em Docs/ órfãos (não indexados em README.md): {missing_in_root_readme}",
        )
        self.assertEqual(
            missing_in_docs_readme_pt,
            [],
            f"Arquivos PT-BR em Docs/ órfãos (não indexados em Docs/README.pt-BR.md): {missing_in_docs_readme_pt}",
        )
        self.assertEqual(
            missing_in_root_readme_pt,
            [],
            f"Arquivos PT-BR em Docs/ órfãos (não indexados em README.pt-BR.md): {missing_in_root_readme_pt}",
        )

    def test_all_modules_scripts_and_tests_documented(self):
        agents_text = AGENTS_PATH.read_text(encoding="utf-8")
        readme_text = README_PATH.read_text(encoding="utf-8")
        readme_pt_text = README_PT_PATH.read_text(encoding="utf-8")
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
        md_files = [README_PATH, README_PT_PATH, AGENTS_PATH] + sorted(DOCS_DIR.rglob("*.md"))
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

    @staticmethod
    def _symbol_exists_in_python(file_path: Path, symbol: str) -> bool:
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
        parts = symbol.split(".")
        nodes = tree.body
        for idx, part in enumerate(parts):
            matched = None
            for node in nodes:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == part:
                    matched = node
                    break
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id == part:
                            matched = node
                            break
                if matched is not None:
                    break
            if matched is None:
                return False
            if idx < len(parts) - 1:
                if isinstance(matched, ast.ClassDef):
                    nodes = matched.body
                else:
                    return False
        return True

    @staticmethod
    def _symbol_exists_via_regex(file_path: Path, symbol: str) -> bool:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        escaped = re.escape(symbol)
        patterns = [
            rf"^\s*(?:function\s+)?{escaped}\s*\(\s*\)",
            rf"^\s*(?:pub\s+)?(?:async\s+)?(?:fn|struct|enum|trait|type|const)\s+{escaped}\b",
            rf"^\s*(?:export\s+)?(?:async\s+)?(?:function|class|const|let|var)\s+{escaped}\b",
        ]
        return any(re.search(p, text, re.MULTILINE) for p in patterns)

    def test_doc_ref_markers_resolve_to_existing_files_and_symbols(self):
        md_files = [README_PATH, README_PT_PATH, AGENTS_PATH] + sorted(DOCS_DIR.rglob("*.md"))
        fenced_code_re = re.compile(r"```.*?```", re.DOTALL)
        inline_code_re = re.compile(r"`[^`]+`")
        doc_ref_re = re.compile(r"<!--\s*doc-ref:\s*([^\s>]+)\s*-->")

        total_refs = 0
        broken_refs = []

        for md_file in md_files:
            raw = md_file.read_text(encoding="utf-8")
            cleaned = inline_code_re.sub("", fenced_code_re.sub("", raw))
            rel_md = md_file.relative_to(REPO_ROOT).as_posix()

            for match in doc_ref_re.finditer(cleaned):
                total_refs += 1
                ref_value = match.group(1).strip()
                if "::" in ref_value:
                    rel_target, symbol = ref_value.split("::", 1)
                else:
                    rel_target, symbol = ref_value, None

                target_path = (REPO_ROOT / rel_target).resolve()
                if not target_path.exists():
                    broken_refs.append(f"{rel_md} -> {ref_value} (arquivo inexistente)")
                    continue

                if symbol:
                    if target_path.suffix == ".py":
                        exists = self._symbol_exists_in_python(target_path, symbol)
                    else:
                        exists = self._symbol_exists_via_regex(target_path, symbol)
                    if not exists:
                        broken_refs.append(f"{rel_md} -> {ref_value} (símbolo '{symbol}' não encontrado)")

        self.assertGreater(
            total_refs,
            0,
            "Nenhuma referência '<!-- doc-ref: caminho::simbolo -->' encontrada na documentação.",
        )
        self.assertEqual(
            broken_refs,
            [],
            f"Referências doc-ref quebradas detectadas: {broken_refs}",
        )

    def test_cli_flags_in_launcher_documented_in_readme(self):
        self.assertTrue(LAUNCHER_PATH.exists(), "Orquestrador 00-iniciar.sh não encontrado.")
        launcher_text = LAUNCHER_PATH.read_text(encoding="utf-8")
        readme_text = README_PATH.read_text(encoding="utf-8")
        readme_pt_text = README_PT_PATH.read_text(encoding="utf-8")

        case_match = re.search(r'case\s+"\$1"\s+in(.*?)esac', launcher_text, re.DOTALL)
        self.assertIsNotNone(case_match, "Bloco 'case \"$1\" in' não encontrado em 00-iniciar.sh.")

        case_body = case_match.group(1)
        cli_flags = set()
        for line in case_body.splitlines():
            stripped = line.strip()
            if stripped.endswith(")") and "--" in stripped and not stripped.startswith("#"):
                for token in stripped[:-1].split("|"):
                    token = token.strip()
                    if token.startswith("--"):
                        cli_flags.add(token)

        self.assertTrue(cli_flags, "Nenhuma flag CLI '--*' encontrada no bloco case de 00-iniciar.sh.")
        missing_flags = sorted(flag for flag in cli_flags if flag not in readme_text)
        missing_flags_pt = sorted(flag for flag in cli_flags if flag not in readme_pt_text)
        self.assertEqual(
            missing_flags,
            [],
            f"Flags CLI de 00-iniciar.sh ausentes no README.md: {missing_flags}",
        )
        self.assertEqual(
            missing_flags_pt,
            [],
            f"Flags CLI de 00-iniciar.sh ausentes no README.pt-BR.md: {missing_flags_pt}",
        )


if __name__ == "__main__":
    unittest.main()
