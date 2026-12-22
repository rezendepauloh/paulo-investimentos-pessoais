# -*- coding: utf-8 -*-
"""
Testes de integração da Fase 4 (Importação de Gastos com Upload/Deduplicação e Editor Bidirecional).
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


class TestApiPhase4(unittest.TestCase):
    def setUp(self):
        reset_auth_service()
        clear_all_caches()
        set_use_mock(True)
        self.test_password = "SenhaSuperForte@2026!"
        self.test_hash = hash_password_pbkdf2(self.test_password, iterations=120_000)
        self.test_secret = "segredo_sessao_hmac_teste_fase4_32chars"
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

    def test_phase4_routes_require_auth(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            app = create_app(init_database=False)
            client = TestClient(app, base_url="http://localhost")
            self.assertEqual(client.get("/api/importar/options").status_code, 401)
            self.assertEqual(client.get("/api/editor/spreadsheets").status_code, 401)
            self.assertEqual(client.post("/api/importar/commit", json={"rows": []}).status_code, 401)
            self.assertEqual(
                client.put(
                    "/api/editor/sheet",
                    json={"spreadsheet_id": "abc1234567890", "worksheet_name": "Despesas", "columns": [], "rows": []},
                ).status_code,
                401,
            )

    def test_importar_options_parse_csv_and_commit(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client, csrf = self._authenticated_client()

            opt_resp = client.get("/api/importar/options")
            self.assertEqual(opt_resp.status_code, 200)
            self.assertTrue(len(opt_resp.json()["institutions"]) > 0)

            csv_bytes = (
                b"Data,Descricao,Valor\n"
                b"10/11/2026,Supermercado Teste,-320.50\n"
                b"11/11/2026,Salario Teste,5000.00\n"
            )
            parse_resp = client.post(
                "/api/importar/parse-bank-files",
                data={"institution_key": "generic"},
                files=[("files", ("extrato.csv", csv_bytes, "text/csv"))],
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(parse_resp.status_code, 200)
            parsed = parse_resp.json()
            self.assertEqual(parsed["count"], 2)
            self.assertTrue(all("Hash" in r for r in parsed["rows"]))

            with patch(
                "src.api.routers.importar_gastos.append_transactions_to_sheets",
                return_value={"despesas": 1, "receitas": 1, "errors": []},
            ) as mock_append:
                commit_resp = client.post(
                    "/api/importar/commit",
                    json={"rows": parsed["rows"]},
                    headers={"X-CSRF-Token": csrf},
                )
                self.assertEqual(commit_resp.status_code, 200)
                body = commit_resp.json()
                self.assertTrue(body["ok"])
                self.assertEqual(body["despesas"], 1)
                self.assertEqual(body["receitas"], 1)
                mock_append.assert_called_once()

    def test_editor_whitelist_read_and_save_with_csrf(self):
        fake_sheet_id = "1AbCdEfGhIjKlMnOpQrStUvWxYz"
        fake_sheets = [
            {
                "id": "budget_2026",
                "title": "Planilha de Orçamento 2026",
                "type": "budget",
                "year": "2026",
                "spreadsheet_id": fake_sheet_id,
                "tabs": ["Despesas", "Receitas"],
                "url": f"https://docs.google.com/spreadsheets/d/{fake_sheet_id}/edit",
            }
        ]
        fake_df = pd.DataFrame(
            [
                {
                    "Nome": "Aluguel",
                    "Valor": "R$ 1.800,00",
                    "Categoria": "Condomínio",
                    "Conta debitada": "Inter",
                    "Fixo vs. Variável": "Fixo",
                    "Essencial vs. Não Essencial": "Essencial",
                    "Gasto em": "05/11/2026",
                    "Dias até": "Já debitado",
                    "Tipo de Cobrança": "À Vista",
                }
            ]
        )

        with patch.dict(os.environ, self.base_env, clear=False):
            with patch("src.api.routers.editor_planilhas.get_all_editable_spreadsheets", return_value=fake_sheets):
                with patch("src.api.routers.editor_planilhas.load_sheet_data", return_value=fake_df):
                    client, csrf = self._authenticated_client()

                    # Planilha fora da whitelist -> 403
                    forbidden = client.get("/api/editor/sheet?spreadsheet_id=OutroIdNaoConfigurado123&worksheet_name=Despesas")
                    self.assertEqual(forbidden.status_code, 403)

                    # Leitura válida -> 200
                    ok_get = client.get(f"/api/editor/sheet?spreadsheet_id={fake_sheet_id}&worksheet_name=Despesas")
                    self.assertEqual(ok_get.status_code, 200)
                    payload = ok_get.json()
                    self.assertEqual(payload["summary"]["total_rows"], 1)
                    self.assertAlmostEqual(payload["summary"]["total_value"], 1800.0, places=2)

                    # PUT sem CSRF -> 403
                    no_csrf = client.put(
                        "/api/editor/sheet",
                        json={
                            "spreadsheet_id": fake_sheet_id,
                            "worksheet_name": "Despesas",
                            "columns": payload["columns"],
                            "rows": payload["rows"],
                        },
                    )
                    self.assertEqual(no_csrf.status_code, 403)

                    # PUT com CSRF -> 200
                    with patch("src.api.routers.editor_planilhas.update_worksheet_from_dataframe", return_value=True) as mock_upd:
                        with patch("src.api.routers.editor_planilhas.sync_google_sheets_to_sqlite", return_value=None) as mock_sync:
                            ok_put = client.put(
                                "/api/editor/sheet",
                                json={
                                    "spreadsheet_id": fake_sheet_id,
                                    "worksheet_name": "Despesas",
                                    "columns": payload["columns"],
                                    "rows": payload["rows"],
                                },
                                headers={"X-CSRF-Token": csrf},
                            )
                            self.assertEqual(ok_put.status_code, 200)
                            self.assertTrue(ok_put.json()["ok"])
                            mock_upd.assert_called_once()
                            mock_sync.assert_called_once()

    def test_phase4_js_views_served_offline(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            app = create_app(init_database=False)
            client = TestClient(app, base_url="http://localhost")
            for asset in (
                "/js/views/importar_gastos.js",
                "/js/views/editor_planilhas.js",
            ):
                resp = client.get(asset)
                self.assertEqual(resp.status_code, 200, f"Asset {asset} não servido.")


if __name__ == "__main__":
    unittest.main()
