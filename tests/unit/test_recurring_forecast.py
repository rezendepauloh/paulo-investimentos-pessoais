# -*- coding: utf-8 -*-
"""
Testes unitários do motor de previsões mensais (`src/services/recurring_forecast.py`):
- Contas fixas mensais da casa
- Substituição automática quando o lançamento real já foi importado
- Reajuste progressivo estilo INCC do boleto Bueno Parque dos Poderes
- Projeção de parcelas futuras do cartão de crédito sem duplicidade
"""
import unittest
import pandas as pd
import tests.test_helpers  # noqa: F401

from src.services.recurring_forecast import (
    HOUSEHOLD_FIXED_BILLS,
    build_forecast_expenses_for_month,
    estimate_incc_adjusted_value,
    get_forecast_months,
)
from src.services.monthly_ledger import build_monthly_ledger


class TestRecurringForecast(unittest.TestCase):
    def test_generates_all_fixed_bills_for_empty_future_month(self):
        df_prev = build_forecast_expenses_for_month(
            df_despesas=pd.DataFrame(),
            mes_ano="12/2026",
            incluir_fixas=True,
            incluir_parcelados=False,
        )
        self.assertEqual(len(df_prev), len(HOUSEHOLD_FIXED_BILLS))
        nomes = df_prev["Nome"].tolist()
        self.assertIn("Condomínio Parque das Figueiras I", nomes)
        self.assertIn("Boleto Apartamento Bueno Parque dos Poderes", nomes)
        self.assertIn("CLARO FLEX", nomes)

    def test_suppresses_fixed_bills_already_imported_in_month(self):
        df_real = pd.DataFrame(
            [
                {"Nome": "Condomínio Parque das (PJBANK PAGAMENTOS)", "Valor": 122.50, "Categoria": "Moradia", "Gasto em": "2026-12-10"},
                {"Nome": "Boleto ASSOCIACAO RESERVA SANTA INES 1", "Valor": 405.00, "Categoria": "Moradia", "Gasto em": "2026-12-10"},
                {"Nome": "Boleto BUENO PARQUE DOS PODERES SPE LTDA", "Valor": 2120.00, "Categoria": "Moradia", "Gasto em": "2026-12-15"},
                {"Nome": "Luz (ENERGISA MATO GROSSO)", "Valor": 140.00, "Categoria": "Luz", "Gasto em": "2026-12-12"},
                {"Nome": "AGUASGUARIRO*MX5 (Compra: 06/12)", "Valor": 135.00, "Categoria": "Água", "Gasto em": "2026-12-12"},
                {"Nome": "CLARO FLEX (Compra: 12/12)", "Valor": 29.99, "Categoria": "Telefonia", "Gasto em": "2026-12-12"},
                {"Nome": "Boleto ODONTO SMART LTDA", "Valor": 250.00, "Categoria": "Médicos e terapeutas", "Gasto em": "2026-12-15"},
                {"Nome": "Seguro Kwid (ARP PROTECT -)", "Valor": 235.05, "Categoria": "Transporte", "Gasto em": "2026-12-15"},
            ]
        )
        df_prev = build_forecast_expenses_for_month(
            df_despesas=df_real,
            mes_ano="12/2026",
            incluir_fixas=True,
            incluir_parcelados=False,
        )
        self.assertTrue(df_prev.empty)

    def test_incc_adjustment_grows_over_future_months(self):
        v_nov = estimate_incc_adjusted_value(None, ["bueno parque dos poderes"], 2103.83, "11/2026", "11/2026")
        v_dez = estimate_incc_adjusted_value(None, ["bueno parque dos poderes"], 2103.83, "11/2026", "12/2026")
        v_jan = estimate_incc_adjusted_value(None, ["bueno parque dos poderes"], 2103.83, "11/2026", "01/2027")
        self.assertAlmostEqual(v_nov, 2103.83)
        self.assertGreater(v_dez, v_nov)
        self.assertGreater(v_jan, v_dez)

    def test_incc_adjustment_learns_from_historical_payments(self):
        df_hist = pd.DataFrame(
            [
                {"Nome": "Boleto BUENO PARQUE DOS PODERES SPE LTDA", "Valor": 2000.00, "Gasto em": "2026-09-15"},
                {"Nome": "Boleto BUENO PARQUE DOS PODERES SPE LTDA", "Valor": 2020.00, "Gasto em": "2026-10-15"},
            ]
        )
        # Taxa observada = 1% a.m. -> em 11/2026 deve projetar ~2040.20
        v_nov = estimate_incc_adjusted_value(df_hist, ["bueno parque dos poderes"], 2103.83, "11/2026", "11/2026")
        self.assertAlmostEqual(v_nov, 2040.20, places=2)

    def test_credit_card_installments_projected_and_deduplicated(self):
        df_desp = pd.DataFrame(
            [
                {
                    "Nome": "CAPPTA *ZEP CELULARES 2/8 (Compra: 05/09)",
                    "Valor": 105.32,
                    "Categoria": "Compras",
                    "Conta debitada": "Cartão de crédito",
                    "Gasto em": pd.Timestamp("2026-11-10"),
                }
            ]
        )
        # Em 12/2026, a parcela 3/8 ainda não foi importada -> deve aparecer na previsão
        df_prev_dez = build_forecast_expenses_for_month(
            df_despesas=df_desp,
            mes_ano="12/2026",
            incluir_fixas=False,
            incluir_parcelados=True,
            reference_date=pd.Timestamp("2026-11-29"),
        )
        self.assertEqual(len(df_prev_dez), 1)
        self.assertIn("CAPPTA *ZEP CELULARES", df_prev_dez.iloc[0]["Nome"])
        self.assertIn("3/8", df_prev_dez.iloc[0]["Nome"])
        self.assertAlmostEqual(df_prev_dez.iloc[0]["Valor"], 105.32)

        # Se a parcela 3/8 já estiver importada em 12/2026, não deve duplicar
        df_desp_com_dez = pd.concat(
            [
                df_desp,
                pd.DataFrame(
                    [
                        {
                            "Nome": "CAPPTA *ZEP CELULARES 3/8 (Compra: 05/09)",
                            "Valor": 105.32,
                            "Categoria": "Compras",
                            "Conta debitada": "Cartão de crédito",
                            "Gasto em": pd.Timestamp("2026-12-10"),
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )
        df_prev_dez_after = build_forecast_expenses_for_month(
            df_despesas=df_desp_com_dez,
            mes_ano="12/2026",
            incluir_fixas=False,
            incluir_parcelados=True,
            reference_date=pd.Timestamp("2026-11-29"),
        )
        self.assertTrue(df_prev_dez_after.empty)

    def test_monthly_ledger_integration_with_forecast(self):
        df_rec = pd.DataFrame(
            [{"Nome": "Salário", "Valor": 10000.0, "Categoria": "Salário", "Recebido em": "2026-12-05", "Dias até": "Já creditado"}]
        )
        df_ledger, summary = build_monthly_ledger(
            df_rec,
            pd.DataFrame(),
            mes_ano="12/2026",
            incluir_previsoes=True,
            somente_realizados=False,
            reference_date=pd.Timestamp("2026-11-29"),
        )
        # 1 receita + 8 contas fixas previstas
        self.assertEqual(len(df_ledger), 1 + len(HOUSEHOLD_FIXED_BILLS))
        self.assertEqual(summary["qtd_despesas"], len(HOUSEHOLD_FIXED_BILLS))
        # Todas as previstas têm realizado=False
        self.assertTrue((df_ledger[df_ledger["tipo"] == "Despesa"]["realizado"] == False).all())

        meses_fut = get_forecast_months(pd.DataFrame(), horizon_months=2, reference_date=pd.Timestamp("2026-11-29"))
        self.assertIn("12/2026", meses_fut)
        self.assertIn("01/2027", meses_fut)

    def test_apartamento_installment_suppressed_when_bueno_boleto_exists(self):
        df_desp = pd.DataFrame(
            [
                {
                    "Nome": "Apartamento 4/32",
                    "Valor": 2034.97,
                    "Categoria": "Financiamento",
                    "Conta debitada": "Cartão de crédito",
                    "Gasto em": pd.Timestamp("2026-10-10"),
                },
                {
                    "Nome": "Boleto BUENO PARQUE DOS PODERES SPE LTDA",
                    "Valor": 2103.83,
                    "Categoria": "Outros",
                    "Conta debitada": "Conta corrente",
                    "Gasto em": pd.Timestamp("2026-11-09"),
                },
            ]
        )
        df_prev_nov = build_forecast_expenses_for_month(
            df_despesas=df_desp,
            mes_ano="11/2026",
            incluir_fixas=True,
            incluir_parcelados=True,
            reference_date=pd.Timestamp("2026-11-29"),
        )
        nomes_nov = " ".join(df_prev_nov["Nome"].tolist()).lower()
        self.assertNotIn("apartamento", nomes_nov)
        self.assertNotIn("bueno", nomes_nov)


if __name__ == "__main__":
    unittest.main()
