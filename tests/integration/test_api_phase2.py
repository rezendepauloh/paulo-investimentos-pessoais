# -*- coding: utf-8 -*-
"""
Testes de integração da Fase 2 (Visão Geral, Mural Financeiro, Cartão & Parcelas e Extratos).
"""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.auth import reset_auth_service
from src.api.dependencies import set_use_mock
from src.api.main import create_app
from src.services.cache import clear_all_caches
from src.utils.security import hash_password_pbkdf2


class TestApiPhase2(unittest.TestCase):
    def setUp(self):
        reset_auth_service()
        clear_all_caches()
        set_use_mock(True)
        self.test_password = "SenhaSuperForte@2026!"
        self.test_hash = hash_password_pbkdf2(self.test_password, iterations=120_000)
        self.test_secret = "segredo_sessao_hmac_teste_fase2_32chars"
        self.base_env = {
            "APP_ENV": "dev",
            "REQUIRE_AUTH": "true",
            "DASHBOARD_AUTH_PASSWORD_HASH": self.test_hash,
            "DASHBOARD_SESSION_SECRET": self.test_secret,
            "ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
        }

    def _authenticated_client(self) -> TestClient:
        app = create_app(init_database=False)
        client = TestClient(app, base_url="http://localhost")
        resp = client.post("/api/auth/login", json={"password": self.test_password})
        self.assertEqual(resp.status_code, 200)
        return client

    def test_phase2_routes_require_auth(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            app = create_app(init_database=False)
            client = TestClient(app, base_url="http://localhost")
            for url in (
                "/api/visao-geral/summary",
                "/api/mural/monthly",
                "/api/mural/annual-dossier",
                "/api/cartao/overview",
                "/api/extratos/data",
            ):
                self.assertEqual(client.get(url).status_code, 401, f"Rota {url} deveria exigir 401.")

    @patch("src.services.analytics.get_usd_brl_rate", return_value=5.20)
    @patch("src.services.analytics.get_current_prices", return_value={})
    def test_visao_geral_summary_endpoint(self, _mock_prices, _mock_usd):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._authenticated_client()
            resp = client.get("/api/visao-geral/summary?use_mock=true")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["effective_use_mock"])
            self.assertIn("kpis", body)
            self.assertGreater(body["kpis"]["patrimonio_atual"], 0)
            self.assertIn("allocation", body)
            self.assertIn("cashflow", body)
            self.assertIsInstance(body["allocation"]["holdings"], list)
            self.assertIsInstance(body["cashflow"]["monthly_evolution"], list)

    def test_mural_monthly_and_annual_dossier_endpoints(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._authenticated_client()
            resp = client.get("/api/mural/monthly?use_mock=true")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertFalse(body["empty"])
            self.assertTrue(len(body["available_months"]) > 0)
            self.assertIn("summary", body)
            self.assertIsInstance(body["rows"], list)

            dossier_resp = client.get("/api/mural/annual-dossier?use_mock=true")
            self.assertEqual(dossier_resp.status_code, 200)
            dossier = dossier_resp.json()
            self.assertIn("months", dossier)
            self.assertIn("summary", dossier)

    def test_cartao_overview_endpoint(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._authenticated_client()
            resp = client.get("/api/cartao/overview?use_mock=true")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertIn("kpis", body)
            self.assertIn("projecao_mensal", body)
            self.assertIn("compras_ativas", body)
            self.assertIn("detalhes_futuros", body)

    def test_extratos_all_four_subtabs(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._authenticated_client()
            for sub in ("receitas", "despesas", "dividendos", "ordens"):
                resp = client.get(f"/api/extratos/data?subtab={sub}&use_mock=true")
                self.assertEqual(resp.status_code, 200, f"Subtab {sub} falhou.")
                body = resp.json()
                self.assertEqual(body["subtab"], sub)
                self.assertIsInstance(body["rows"], list)
                self.assertIn("total_value", body)
                self.assertIn("total_count", body)

    def test_phase2_js_views_served_offline(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            app = create_app(init_database=False)
            client = TestClient(app, base_url="http://localhost")
            for asset in (
                "/js/views/visao_geral.js",
                "/js/views/mural_financeiro.js",
                "/js/views/cartao_credito.js",
                "/js/views/extratos.js",
            ):
                resp = client.get(asset)
                self.assertEqual(resp.status_code, 200, f"Asset {asset} não servido.")


if __name__ == "__main__":
    unittest.main()
