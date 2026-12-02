import os
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd

from src.services.ai_allocator import generate_allocation_tips, initialize_gemini


class TestAIAllocator(unittest.TestCase):
    def test_initialize_gemini_without_key_returns_false(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(initialize_gemini())

    def test_generate_allocation_tips_without_key_returns_warning(self):
        with patch.dict(os.environ, {}, clear=True):
            result = generate_allocation_tips(
                pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
            )
        self.assertIn("GEMINI_API_KEY", result)

    @patch("src.services.ai_allocator.genai.GenerativeModel")
    @patch("src.services.ai_allocator.genai.configure")
    def test_generate_allocation_tips_with_mocked_gemini(self, mock_configure, mock_model_cls):
        mock_response = MagicMock()
        mock_response.text = "Recomendação simulada: manter 60% em renda variável."
        mock_model = MagicMock()
        mock_model.generate_content.return_value = mock_response
        mock_model_cls.return_value = mock_model

        df_holdings = pd.DataFrame(
            [
                {
                    "ticker": "ITUB4",
                    "tipo": "Ações BR",
                    "quantidade": 100,
                    "preco_medio": 30.0,
                    "preco_atual": 35.0,
                    "valor_atual": 3500.0,
                    "total_investido": 3000.0,
                    "retorno_percentual": 16.67,
                }
            ]
        )
        df_receitas = pd.DataFrame([{"Valor": 10000.0}])
        df_despesas = pd.DataFrame([{"Valor": 6000.0}])
        df_dividendos = pd.DataFrame([{"Ativo": "ITUB4", "Valor": 150.0}])

        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake_test_key"}):
            result = generate_allocation_tips(
                df_holdings, df_receitas, df_despesas, df_dividendos
            )

        mock_configure.assert_called_once_with(api_key="fake_test_key")
        mock_model.generate_content.assert_called_once()
        self.assertIn("Recomendação simulada", result)


if __name__ == "__main__":
    unittest.main()
