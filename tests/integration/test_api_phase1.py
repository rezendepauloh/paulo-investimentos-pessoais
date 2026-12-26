# -*- coding: utf-8 -*-
"""
Testes de integração da Fase 1 (FastAPI + Auth Fail-Closed + CSRF + SSE + Configurações + PWA Shell).
"""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.auth import reset_auth_service
from src.api.dependencies import set_use_mock
from src.api.main import create_app
from src.utils.security import hash_password_pbkdf2


class TestApiPhase1(unittest.TestCase):
    def setUp(self):
        reset_auth_service()
        set_use_mock(False)
        self.test_password = "SenhaSuperForte@2026!"
        self.test_hash = hash_password_pbkdf2(self.test_password, iterations=120_000)
        self.test_secret = "segredo_sessao_hmac_teste_fase1_32chars"
        self.base_env = {
            "APP_ENV": "dev",
            "REQUIRE_AUTH": "true",
            "DASHBOARD_AUTH_PASSWORD_HASH": self.test_hash,
            "DASHBOARD_SESSION_SECRET": self.test_secret,
            "ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
        }

    def _make_client(self) -> TestClient:
        app = create_app(init_database=False)
        return TestClient(app, base_url="http://testserver")

    def test_health_and_security_headers(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._make_client()
            resp = client.get("/api/health")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["status"], "ok")
            self.assertEqual(body["engine"], "fastapi")
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
            csp = resp.headers.get("Content-Security-Policy", "")
            self.assertIn("default-src 'self'", csp)
            self.assertNotIn("https://", csp)

    def test_host_header_rejection_403(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._make_client()
            resp = client.get("/api/health", headers={"Host": "evil.attacker.com"})
            self.assertEqual(resp.status_code, 403)

    def test_fail_closed_503_when_auth_misconfigured(self):
        bad_env = {
            "APP_ENV": "prod",
            "REQUIRE_AUTH": "true",
            "DASHBOARD_AUTH_PASSWORD_HASH": "",
            "DASHBOARD_ACCESS_PASSWORD": "",
            "DASHBOARD_SESSION_SECRET": "",
            "ALLOWED_HOSTS": "testserver",
        }
        with patch.dict(os.environ, bad_env, clear=False):
            client = self._make_client()
            status_resp = client.get("/api/auth/status")
            self.assertEqual(status_resp.status_code, 200)
            self.assertFalse(status_resp.json()["config_ok"])

            protected_resp = client.get("/api/config/status")
            self.assertEqual(protected_resp.status_code, 503)

            login_resp = client.post("/api/auth/login", json={"password": "qualquer"})
            self.assertEqual(login_resp.status_code, 503)

    def test_login_csrf_protection_config_and_logout_flow(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._make_client()

            # 1. Sem login -> 401
            self.assertEqual(client.get("/api/config/status").status_code, 401)
            self.assertEqual(client.get("/api/tasks/status").status_code, 401)

            # 2. Senha incorreta -> 401
            bad_login = client.post("/api/auth/login", json={"password": "errada"})
            self.assertEqual(bad_login.status_code, 401)

            # 3. Senha correta -> 200 + cookies HttpOnly + CSRF
            ok_login = client.post("/api/auth/login", json={"password": self.test_password})
            self.assertEqual(ok_login.status_code, 200)
            csrf_token = ok_login.json()["csrf_token"]
            self.assertTrue(len(csrf_token) >= 32)
            self.assertIn("paulo_inv_session", ok_login.cookies)
            self.assertIn("paulo_inv_csrf", ok_login.cookies)

            # 4. GET protegido funciona
            cfg_resp = client.get("/api/config/status")
            self.assertEqual(cfg_resp.status_code, 200)
            cfg = cfg_resp.json()
            self.assertFalse(cfg["use_mock"])
            self.assertIsInstance(cfg["diagnostics"], list)

            tasks_resp = client.get("/api/tasks/status")
            self.assertEqual(tasks_resp.status_code, 200)
            self.assertIn("tasks", tasks_resp.json())

            # 5. POST sem CSRF header -> 403
            no_csrf = client.post("/api/config/mode", json={"use_mock": True})
            self.assertEqual(no_csrf.status_code, 403)

            # 6. POST com CSRF válido -> 200
            with_csrf = client.post(
                "/api/config/mode",
                json={"use_mock": True},
                headers={"X-CSRF-Token": csrf_token},
            )
            self.assertEqual(with_csrf.status_code, 200)
            self.assertTrue(with_csrf.json()["use_mock"])

            # 7. Clear cache com CSRF -> 200
            clear_resp = client.post(
                "/api/config/clear-cache",
                headers={"X-CSRF-Token": csrf_token},
            )
            self.assertEqual(clear_resp.status_code, 200)
            self.assertTrue(clear_resp.json()["ok"])

            # 8. Logout -> volta a exigir 401
            logout_resp = client.post("/api/auth/logout")
            self.assertEqual(logout_resp.status_code, 200)
            self.assertEqual(client.get("/api/config/status").status_code, 401)

    def test_pwa_shell_and_zero_cdn_in_html(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._make_client()

            index_resp = client.get("/")
            self.assertEqual(index_resp.status_code, 200)
            html = index_resp.text
            self.assertIn("/vendor/plotly/plotly.min.js", html)
            self.assertIn("/vendor/tabulator/tabulator.min.js", html)
            self.assertIn("/vendor/fonts/fonts.css", html)
            self.assertNotIn("https://", html)

            manifest_resp = client.get("/manifest.webmanifest")
            self.assertEqual(manifest_resp.status_code, 200)
            self.assertEqual(manifest_resp.json()["display"], "standalone")

            sw_resp = client.get("/sw.js")
            self.assertEqual(sw_resp.status_code, 200)
            self.assertIn("no-cache", sw_resp.headers.get("Cache-Control", ""))

            icon_resp = client.get("/icon.svg")
            self.assertEqual(icon_resp.status_code, 200)
            self.assertIn("<svg", icon_resp.text)

    def test_gzip_compression_preserves_security_headers(self):
        with patch.dict(os.environ, self.base_env, clear=False):
            client = self._make_client()

            resp = client.get("/css/app.css", headers={"Accept-Encoding": "gzip"})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.headers.get("content-encoding"), "gzip")
            self.assertIn("Accept-Encoding", resp.headers.get("vary", ""))
            self.assertEqual(resp.headers.get("x-content-type-options"), "nosniff")
            self.assertIn("default-src 'self'", resp.headers.get("content-security-policy", ""))

            # Verifica resposta HTML da SPA também comprimida
            index_resp = client.get("/", headers={"Accept-Encoding": "gzip"})
            self.assertEqual(index_resp.status_code, 200)
            self.assertEqual(index_resp.headers.get("content-encoding"), "gzip")

            # Host inválido continua bloqueado em 403 pelo middleware de segurança mais externo
            bad_host = client.get(
                "/api/health",
                headers={"Host": "evil.attacker.com", "Accept-Encoding": "gzip"},
            )
            self.assertEqual(bad_host.status_code, 403)


if __name__ == "__main__":
    unittest.main()
