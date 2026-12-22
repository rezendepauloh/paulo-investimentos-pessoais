# -*- coding: utf-8 -*-
"""
Testes de integração da Fase 3 (Desempenho TWR, Análise Fundamentalista e Consultoria IA).
"""
import os
import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from src.api.auth import reset_auth_service
from src.api.dependencies import set_use_mock
from src.api.main import create_app
from src.services.cache import clear_all_caches
from src.utils.security import hash_password_pbkdf2


class TestApiPhase3(unittest.TestCase):
    def setUp(self):
        reset_auth_service()
        clear_all_caches()
        set_use_mock(True)
        self.test_password = "SenhaSuperForte@2026!"
        self.test_hash = hash_password_pbkdf2(self.test_password, iterations=120_000)
        self.test_secret = "segredo_sessao_hmac_teste_fase3_32chars"
        self.base_env = {
            "APP_ENV": "dev",
            "REQUIRE_AUTH": "true",
            "DASHBOARD_AUTH_PASSWORD_HASH": self.test_hash,
            "DASHBOARD_SESSION_SECRET": self.test_secret,
            "ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
        }

    def _authenticated_client(self):
        app = create_app(init_database=False)
        client = TestClient(app, base_url="http://localhost")
        resp = client.post("/api/auth/login", json={"password": self.test_password})
        self.assertEqual(resp.status_code, 200)
        return client, resp.json()["csrf_token"]

    def test_phase3_routes_require_auth(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            app = create_app(init_database=False)
            client = TestClient(app, base_url="http://localhost")
            for url in (
                "/api/desempenho/series",
                "/api/fundamentalista/tickers",
                "/api/fundamentalista/asset/PETR4",
                "/api/consultoria-ia/status",
            ):
                self.assertEqual(client.get(url).status_code, 401, f"Rota {url} deveria exigir 401.")
            self.assertEqual(client.post("/api/consultoria-ia/analyze").status_code, 401)

    def test_desempenho_series_rebasing_and_fisher_real_return(self):
        dates = pd.date_range("2026-01-01", periods=5, freq="D")
        df_mock_perf = pd.DataFrame(
            {
                "Retorno Carteira Acumulado (%)": [10.0, 12.0, 15.0, 18.0, 21.0],
                "CDI Acumulado (%)": [5.0, 5.5, 6.0, 6.5, 7.0],
                "IPCA Acumulado (%)": [2.0, 2.2, 2.4, 2.6, 2.8],
                "Ibovespa Acumulado (%)": [0.0, 1.0, 2.0, 3.0, 4.0],
            },
            index=dates,
        )
        with patch.dict(os.environ, self.base_env, clear=False):
            with patch("src.api.routers.desempenho.get_historical_performance", return_value=df_mock_perf):
                client, _ = self._authenticated_client()
                resp = client.get("/api/desempenho/series?periodo=all&use_mock=true")
                self.assertEqual(resp.status_code, 200)
                body = resp.json()
                self.assertFalse(body["empty"])
                self.assertEqual(len(body["dates"]), 5)
                cart = next(s for s in body["series"] if s["key"] == "carteira")
                self.assertAlmostEqual(cart["values"][0], 0.0, places=3)
                self.assertAlmostEqual(cart["values"][-1], 10.0, places=2)  # (1.21 / 1.10 - 1) * 100
                self.assertIn("ganho_real", body["real_return"])
                self.assertIn("pct_cdi", body["real_return"])

    @patch("src.services.analytics.get_usd_brl_rate", return_value=5.20)
    @patch("src.services.analytics.get_current_prices", return_value={})
    def test_fundamentalista_tickers_asset_and_invalid_ticker_400(self, _mock_p, _mock_u):
        with patch.dict(os.environ, self.base_env, clear=False):
            client, _ = self._authenticated_client()
            resp_t = client.get("/api/fundamentalista/tickers?use_mock=true")
            self.assertEqual(resp_t.status_code, 200)
            tickers = resp_t.json()["tickers"]
            self.assertIsInstance(tickers, list)
            self.assertTrue(len(tickers) > 0)

            first_ticker = tickers[0]["ticker"]
            resp_a = client.get(f"/api/fundamentalista/asset/{first_ticker}?periodo=anual&use_mock=true")
            self.assertEqual(resp_a.status_code, 200)
            self.assertEqual(resp_a.json()["ticker"], first_ticker)

            bad = client.get("/api/fundamentalista/asset/BAD$TICKER!DROP")
            self.assertEqual(bad.status_code, 400)

    @patch("src.services.analytics.get_usd_brl_rate", return_value=5.20)
    @patch("src.services.analytics.get_current_prices", return_value={})
    @patch("src.api.routers.consultoria_ia.generate_allocation_tips", return_value="## Parecer Simulado\n- Manter diversificação.")
    def test_consultoria_ia_status_and_analyze_with_csrf(self, _mock_ai, _mock_p, _mock_u):
        with patch.dict(os.environ, self.base_env, clear=False):
            client, csrf = self._authenticated_client()
            st_resp = client.get("/api/consultoria-ia/status?use_mock=true")
            self.assertEqual(st_resp.status_code, 200)
            self.assertIn("gemini_configured", st_resp.json())

            # Sem CSRF -> 403
            self.assertEqual(client.post("/api/consultoria-ia/analyze?use_mock=true").status_code, 403)

            # Com CSRF -> 200
            ok_resp = client.post(
                "/api/consultoria-ia/analyze?use_mock=true",
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(ok_resp.status_code, 200)
            self.assertTrue(ok_resp.json()["ok"])
            self.assertIn("Parecer Simulado", ok_resp.json()["markdown"])

    def test_phase3_js_views_served_offline(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            app = create_app(init_database=False)
            client = TestClient(app, base_url="http://localhost")
            for asset in (
                "/js/views/desempenho.js",
                "/js/views/fundamentalista.js",
                "/js/views/consultoria_ia.js",
            ):
                resp = client.get(asset)
                self.assertEqual(resp.status_code, 200, f"Asset {asset} não servido.")


if __name__ == "__main__":
    unittest.main()
