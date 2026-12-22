# -*- coding: utf-8 -*-
"""
Testes unitários para o módulo de cache puro (`src.services.cache`) e
guardrails arquiteturais de desacoplamento entre `src/services/` e Streamlit.
"""
import ast
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.services.analytics import clear_bcb_cache, get_bcb_status
from src.services.cache import (
    clear_all_caches,
    clear_data_caches,
    clear_resource_caches,
    get_cache_stats,
    resource_cache,
    ttl_cache,
)
from src.services.data_loader import append_transactions_to_sheets

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestServiceCache(unittest.TestCase):
    def tearDown(self):
        clear_all_caches()

    def test_ttl_cache_hit_miss_and_expiration(self):
        calls = {"count": 0}

        @ttl_cache(ttl=0.05)
        def compute(x: int) -> int:
            calls["count"] += 1
            return x * 2

        self.assertEqual(compute(5), 10)
        self.assertEqual(compute(5), 10)
        self.assertEqual(calls["count"], 1)

        info = compute.cache_info()
        self.assertEqual(info["hits"], 1)
        self.assertEqual(info["misses"], 1)
        self.assertEqual(info["currsize"], 1)

        time.sleep(0.06)
        self.assertEqual(compute(5), 10)
        self.assertEqual(calls["count"], 2)

    def test_ttl_cache_dataframe_key_and_copy_isolation(self):
        calls = {"count": 0}

        @ttl_cache(ttl=60)
        def process_df(df: pd.DataFrame) -> pd.DataFrame:
            calls["count"] += 1
            out = df.copy()
            out["dobro"] = out["valor"] * 2
            return out

        df1 = pd.DataFrame([{"ticker": "PETR4", "valor": 10.0}])
        df1_same = pd.DataFrame([{"ticker": "PETR4", "valor": 10.0}])
        df2_diff = pd.DataFrame([{"ticker": "VALE3", "valor": 20.0}])

        res1 = process_df(df1)
        res1["dobro"] = -999.0  # Mutação no retorno não pode corromper o cache

        res2 = process_df(df1_same)
        self.assertEqual(calls["count"], 1)
        self.assertEqual(res2.iloc[0]["dobro"], 20.0)

        res3 = process_df(df2_diff)
        self.assertEqual(calls["count"], 2)
        self.assertEqual(res3.iloc[0]["dobro"], 40.0)

    def test_ttl_cache_lru_maxsize_eviction(self):
        calls = {"count": 0}

        @ttl_cache(ttl=60, maxsize=2)
        def identity(k: str) -> str:
            calls["count"] += 1
            return k

        identity("a")
        identity("b")
        identity("a")  # "a" vira mais recente; "b" será expulso
        identity("c")
        self.assertEqual(identity.cache_info()["currsize"], 2)
        self.assertEqual(calls["count"], 3)

        identity("a")
        self.assertEqual(calls["count"], 3)  # Hit em "a"

        identity("b")
        self.assertEqual(calls["count"], 4)  # Miss em "b" (evicted)

    def test_resource_cache_returns_same_object_instance_and_clears(self):
        created = []

        @resource_cache()
        def make_client(name: str) -> object:
            obj = {"client": name}
            created.append(obj)
            return obj

        c1 = make_client("sheets")
        c2 = make_client("sheets")
        self.assertIs(c1, c2)
        self.assertEqual(len(created), 1)

        clear_resource_caches()
        c3 = make_client("sheets")
        self.assertIsNot(c1, c3)
        self.assertEqual(len(created), 2)

    def test_clear_data_caches_and_stats(self):
        calls = {"count": 0}

        @ttl_cache(ttl=60)
        def cached_value(n: int) -> int:
            calls["count"] += 1
            return n + 1

        self.assertEqual(cached_value(1), 2)
        clear_data_caches()
        self.assertEqual(cached_value(1), 2)
        self.assertEqual(calls["count"], 2)

        stats = get_cache_stats()
        self.assertTrue(any(k.endswith("cached_value") for k in stats))

    def test_services_layer_has_zero_streamlit_imports(self):
        """Guardrail arquitetural: nenhum módulo em src/services/ deve importar streamlit."""
        services_dir = REPO_ROOT / "src" / "services"
        offenders = []
        for py_file in sorted(services_dir.rglob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "streamlit" or alias.name.startswith("streamlit."):
                            offenders.append(str(py_file.relative_to(REPO_ROOT)))
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod == "streamlit" or mod.startswith("streamlit."):
                        offenders.append(str(py_file.relative_to(REPO_ROOT)))
        self.assertEqual(
            offenders,
            [],
            f"Acoplamento com Streamlit encontrado em src/services/: {offenders}",
        )

    def test_bcb_status_and_clear_cache_without_streamlit(self):
        clear_bcb_cache()
        status = get_bcb_status()
        self.assertEqual(status, {"cdi": "OK", "ipca": "OK"})

    def test_append_transactions_records_sheets_error_without_streamlit(self):
        df = pd.DataFrame(
            [
                {
                    "Data": "2026-10-01",
                    "Descricao": "Teste Padaria",
                    "Valor": 25.0,
                    "Tipo": "Despesa",
                    "Categoria": "Alimentação",
                }
            ]
        )
        with patch("src.services.data_loader.get_gspread_client", side_effect=RuntimeError("offline")):
            with patch("src.services.data_loader.db_manager.save_dataframe_delta", return_value=1):
                res = append_transactions_to_sheets(df)

        self.assertIn("errors", res)
        self.assertTrue(any("offline" in err for err in res["errors"]))


if __name__ == "__main__":
    unittest.main()
