import unittest
from unittest.mock import MagicMock, patch

from src.services.pluggy_service import PluggyService


class TestPluggyService(unittest.TestCase):
    def test_get_auth_token_fail_closed_without_credentials(self):
        svc = PluggyService(client_id="", client_secret="")
        with self.assertRaises(ValueError):
            svc.get_auth_token()

    @patch("src.services.pluggy_service.requests.post")
    def test_get_auth_token_caches_jwt(self, mock_post):
        resp = MagicMock()
        resp.content = b'{"apiKey": "jwt_token_123"}'
        resp.json.return_value = {"apiKey": "jwt_token_123"}
        resp.raise_for_status.return_value = None
        mock_post.return_value = resp

        svc = PluggyService(client_id="cid", client_secret="csec")
        token1 = svc.get_auth_token()
        token2 = svc.get_auth_token()

        self.assertEqual(token1, "jwt_token_123")
        self.assertEqual(token2, "jwt_token_123")
        mock_post.assert_called_once()

    @patch("src.services.pluggy_service.requests.get")
    def test_fetch_transactions_normalizes_dataframe(self, mock_get):
        svc = PluggyService(client_id="cid", client_secret="csec")
        svc.api_key = "jwt_cached"

        resp = MagicMock()
        resp.status_code = 200
        resp.content = b"{}"
        resp.json.return_value = {
            "results": [
                {
                    "amount": -125.50,
                    "date": "2026-05-10T12:00:00Z",
                    "description": "Supermercado Teste",
                    "category": "Supermercado",
                    "paymentData": {"paymentMethod": "PIX"},
                },
                {
                    "amount": 5000.00,
                    "date": "2026-05-05T09:00:00Z",
                    "description": "Salario Mensal",
                    "category": "Salario",
                },
            ]
        }
        mock_get.return_value = resp

        df = svc.fetch_transactions(from_date="2026-05-01", account_id="acc_1")
        self.assertEqual(len(df), 2)
        for col in ["Data", "Descricao", "Valor", "Categoria", "Tipo", "Forma_Pagamento", "Hash"]:
            self.assertIn(col, df.columns)
        self.assertEqual(df.loc[0, "Tipo"], "Despesa")
        self.assertAlmostEqual(df.loc[0, "Valor"], 125.50)
        self.assertEqual(df.loc[1, "Tipo"], "Receita")
        self.assertAlmostEqual(df.loc[1, "Valor"], 5000.00)


if __name__ == "__main__":
    unittest.main()
