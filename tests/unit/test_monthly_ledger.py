# -*- coding: utf-8 -*-
"""
Testes unitários do Mural Financeiro da Casa:
- Serviço de consolidação mensal (`src/services/monthly_ledger.py`)
- Renderização segura e formatação da tabela HTML (`src/tabs/mural_financeiro.py`)
"""
import unittest
import pandas as pd
import tests.test_helpers  # noqa: F401

from src.services.monthly_ledger import (
    build_monthly_ledger,
    compute_previous_month_comparison,
    format_month_label,
    get_available_months,
    get_month_filter_options,
    get_previous_month,
)
from src.tabs.mural_financeiro import build_mural_table_html


class TestMonthlyLedger(unittest.TestCase):
    def setUp(self):
        self.df_receitas = pd.DataFrame(
            [
                {
                    "Nome": "Salário Paulo",
                    "Valor": 6000.0,
                    "Categoria": "Salário",
                    "Conta creditada": "Inter",
                    "Recebido em": pd.Timestamp("2026-05-05"),
                },
                {
                    "Nome": "Dividendo PETR4",
                    "Valor": 300.0,
                    "Categoria": "Dividendo BR",
                    "Conta creditada": "BTG",
                    "Recebido em": pd.Timestamp("2026-05-10"),
                },
                {
                    "Nome": "Salário Kamila",
                    "Valor": 4000.0,
                    "Categoria": "Salário",
                    "Conta creditada": "Nubank",
                    "Recebido em": pd.Timestamp("2026-05-05"),
                },
                {
                    "Nome": "Salário Abril",
                    "Valor": 5500.0,
                    "Categoria": "Salário",
                    "Conta creditada": "Inter",
                    "Recebido em": pd.Timestamp("2026-04-05"),
                },
            ]
        )
        self.df_despesas = pd.DataFrame(
            [
                {
                    "Nome": "Aluguel",
                    "Valor": 2500.0,
                    "Categoria": "Moradia",
                    "Conta debitada": "Inter",
                    "Gasto em": pd.Timestamp("2026-05-05"),
                },
                {
                    "Nome": "Supermercado",
                    "Valor": 1200.0,
                    "Categoria": "Alimentação",
                    "Conta debitada": "Nubank",
                    "Gasto em": pd.Timestamp("2026-05-12"),
                },
                {
                    "Nome": "Energia",
                    "Valor": 300.0,
                    "Categoria": "Moradia",
                    "Conta debitada": "Inter",
                    "Gasto em": pd.Timestamp("2026-04-10"),
                },
            ]
        )

    def test_format_month_label(self):
        self.assertEqual(format_month_label("05/2026"), "Maio / 2026")
        self.assertEqual(format_month_label("12/2025"), "Dezembro / 2025")
        self.assertEqual(format_month_label("invalido"), "invalido")

    def test_get_available_months_ordered_desc(self):
        meses = get_available_months(self.df_receitas, self.df_despesas, incluir_proventos=False)
        self.assertEqual(meses, ["05/2026", "04/2026"])

    def test_get_available_months_excludes_proventos_only_month(self):
        df_rec_prov = pd.DataFrame(
            [
                {
                    "Nome": "Rendimento HGLG11",
                    "Valor": 120.0,
                    "Categoria": "Rendimento FII",
                    "Recebido em": pd.Timestamp("2026-06-15"),
                }
            ]
        )
        meses_sem = get_available_months(df_rec_prov, pd.DataFrame(), incluir_proventos=False)
        meses_com = get_available_months(df_rec_prov, pd.DataFrame(), incluir_proventos=True)
        self.assertEqual(meses_sem, [])
        self.assertEqual(meses_com, ["06/2026"])

    def test_build_monthly_ledger_running_balance_and_ordering(self):
        df_ledger, summary = build_monthly_ledger(
            self.df_receitas,
            self.df_despesas,
            mes_ano="05/2026",
            incluir_proventos=False,
        )

        # Em 05/2026 sem proventos: 2 receitas (05/05) + 2 despesas (05/05 e 12/05)
        self.assertEqual(len(df_ledger), 4)
        self.assertEqual(
            df_ledger["descricao"].tolist(),
            ["Salário Paulo", "Salário Kamila", "Aluguel", "Supermercado"],
        )
        self.assertEqual(df_ledger["valor_assinado"].tolist(), [6000.0, 4000.0, -2500.0, -1200.0])
        self.assertEqual(df_ledger["saldo"].tolist(), [6000.0, 10000.0, 7500.0, 6300.0])

        self.assertAlmostEqual(summary["total_receitas"], 10000.0)
        self.assertAlmostEqual(summary["total_despesas"], 3700.0)
        self.assertAlmostEqual(summary["saldo_final"], 6300.0)
        self.assertAlmostEqual(summary["percentual_gasto"], 37.0)
        self.assertAlmostEqual(summary["taxa_poupanca"], 63.0)
        self.assertEqual(summary["status_label"], "Saudável")
        self.assertEqual(summary["status_tone"], "positive")

    def test_build_monthly_ledger_with_proventos(self):
        df_ledger, summary = build_monthly_ledger(
            self.df_receitas,
            self.df_despesas,
            mes_ano="05/2026",
            incluir_proventos=True,
        )
        self.assertEqual(len(df_ledger), 5)
        self.assertAlmostEqual(summary["total_receitas"], 10300.0)
        self.assertAlmostEqual(summary["saldo_final"], 6600.0)

    def test_build_monthly_ledger_status_warning_and_negative(self):
        df_rec = pd.DataFrame(
            [{"Nome": "Salário", "Valor": 1000.0, "Categoria": "Trabalho", "Recebido em": "05/05/2026"}]
        )
        df_desp_warn = pd.DataFrame(
            [{"Nome": "Aluguel", "Valor": 850.0, "Categoria": "Moradia", "Gasto em": "10/05/2026"}]
        )
        _, sum_warn = build_monthly_ledger(df_rec, df_desp_warn, mes_ano="05/2026")
        self.assertEqual(sum_warn["status_label"], "Atenção")
        self.assertEqual(sum_warn["status_tone"], "warning")

        df_desp_neg = pd.DataFrame(
            [{"Nome": "Emergência", "Valor": 1250.0, "Categoria": "Saúde", "Gasto em": "10/05/2026"}]
        )
        df_neg, sum_neg = build_monthly_ledger(df_rec, df_desp_neg, mes_ano="05/2026")
        self.assertEqual(sum_neg["status_label"], "No Vermelho")
        self.assertEqual(sum_neg["status_tone"], "negative")
        self.assertAlmostEqual(sum_neg["saldo_final"], -250.0)
        self.assertAlmostEqual(df_neg["saldo"].iloc[-1], -250.0)

    def test_build_monthly_ledger_empty_inputs(self):
        df_empty, summary = build_monthly_ledger(pd.DataFrame(), pd.DataFrame(), mes_ano="05/2026")
        self.assertTrue(df_empty.empty)
        self.assertEqual(summary["qtd_total"], 0)
        self.assertEqual(summary["status_label"], "Sem lançamentos")

    def test_build_mural_table_html_formatting_privacy_and_xss(self):
        df_rec = pd.DataFrame(
            [
                {
                    "Nome": "Salário <script>alert(1)</script>",
                    "Valor": 5000.0,
                    "Categoria": "Trabalho",
                    "Recebido em": pd.Timestamp("2026-05-05"),
                }
            ]
        )
        df_desp = pd.DataFrame(
            [
                {
                    "Nome": "Mercado",
                    "Valor": 1250.5,
                    "Categoria": "Alimentação",
                    "Gasto em": pd.Timestamp("2026-05-06"),
                }
            ]
        )
        df_ledger, summary = build_monthly_ledger(df_rec, df_desp, mes_ano="05/2026")

        html_out = build_mural_table_html(df_ledger, summary, mes_label="Maio / 2026", mask_privacy=False)
        self.assertIn("+ R$ 5.000,00", html_out)
        self.assertIn("- R$ 1.250,50", html_out)
        self.assertIn("R$ 3.749,50", html_out)
        self.assertIn("val-pos", html_out)
        self.assertIn("val-neg", html_out)
        self.assertNotIn("<script>alert(1)</script>", html_out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)

        html_priv = build_mural_table_html(df_ledger, summary, mes_label="Maio / 2026", mask_privacy=True)
        self.assertIn("+ R$ ••••••", html_priv)
        self.assertIn("- R$ ••••••", html_priv)
        self.assertNotIn("5.000,00", html_priv)

    def test_previous_month_and_comparison(self):
        self.assertEqual(get_previous_month("05/2026"), "04/2026")
        self.assertEqual(get_previous_month("01/2026"), "12/2025")

        _, curr_summary = build_monthly_ledger(self.df_receitas, self.df_despesas, mes_ano="05/2026")
        comp = compute_previous_month_comparison(
            self.df_receitas, self.df_despesas, mes_ano="05/2026", current_summary=curr_summary
        )
        self.assertTrue(comp["has_prev_data"])
        self.assertEqual(comp["mes_anterior"], "04/2026")
        self.assertEqual(comp["mes_anterior_label"], "Abril / 2026")
        self.assertAlmostEqual(comp["prev_receitas"], 5500.0)
        self.assertAlmostEqual(comp["prev_despesas"], 300.0)
        self.assertAlmostEqual(comp["prev_saldo_mes"], 5200.0)

    def test_saldo_inicial_and_opening_row_in_html(self):
        df_ledger, summary = build_monthly_ledger(
            self.df_receitas, self.df_despesas, mes_ano="05/2026", saldo_inicial=1500.0
        )
        self.assertAlmostEqual(df_ledger["saldo"].iloc[0], 7500.0)
        self.assertAlmostEqual(summary["saldo_inicial"], 1500.0)
        self.assertAlmostEqual(summary["saldo_mes"], 6300.0)
        self.assertAlmostEqual(summary["saldo_final"], 7800.0)

        html_out = build_mural_table_html(df_ledger, summary, mes_label="Maio / 2026")
        self.assertIn("Saldo Inicial / Caixa Anterior", html_out)
        self.assertIn("R$ 1.500,00", html_out)

    def test_realizado_vs_previsto_and_badge(self):
        df_desp = pd.DataFrame(
            [
                {"Nome": "Aluguel", "Valor": 2000.0, "Categoria": "Moradia", "Gasto em": "05/05/2026", "Dias até": "Já debitado"},
                {"Nome": "Fatura Futura", "Valor": 800.0, "Categoria": "Cartão", "Gasto em": "25/05/2026", "Dias até": "Faltam 10 dias"},
            ]
        )
        df_all, _ = build_monthly_ledger(pd.DataFrame(), df_desp, mes_ano="05/2026", somente_realizados=False)
        self.assertEqual(len(df_all), 2)
        self.assertEqual(df_all["realizado"].tolist(), [True, False])

        html_all = build_mural_table_html(df_all, {"saldo_final": -2800.0, "qtd_total": 2, "qtd_receitas": 0, "qtd_despesas": 2}, "Maio / 2026")
        self.assertIn("Previsto", html_all)

        df_real, _ = build_monthly_ledger(pd.DataFrame(), df_desp, mes_ano="05/2026", somente_realizados=True)
        self.assertEqual(len(df_real), 1)
        self.assertEqual(df_real["descricao"].iloc[0], "Aluguel")

    def test_advanced_filters_tipo_categoria_conta_essencial_fixo_busca(self):
        df_desp_rich = pd.DataFrame(
            [
                {
                    "Nome": "Aluguel",
                    "Valor": 2500.0,
                    "Categoria": "Moradia",
                    "Conta debitada": "Inter",
                    "Fixo vs. Variável": "Fixo",
                    "Essencial vs. Não Essencial": "Essencial",
                    "Gasto em": pd.Timestamp("2026-05-05"),
                },
                {
                    "Nome": "Jantar Fora",
                    "Valor": 300.0,
                    "Categoria": "Lazer",
                    "Conta debitada": "Nubank",
                    "Fixo vs. Variável": "Variável",
                    "Essencial vs. Não Essencial": "Não essencial",
                    "Gasto em": pd.Timestamp("2026-05-10"),
                },
            ]
        )
        opts = get_month_filter_options(self.df_receitas, df_desp_rich, mes_ano="05/2026")
        self.assertIn("Moradia", opts["categorias"])
        self.assertIn("Nubank", opts["contas"])

        df_only_desp, _ = build_monthly_ledger(
            self.df_receitas, df_desp_rich, mes_ano="05/2026", tipo_filtro="Somente Despesas"
        )
        self.assertEqual(len(df_only_desp), 2)

        df_ess_fixo, _ = build_monthly_ledger(
            self.df_receitas,
            df_desp_rich,
            mes_ano="05/2026",
            essencial_filtro="Apenas Essenciais",
            fixo_filtro="Apenas Fixos",
            contas_filtro=["Inter"],
        )
        self.assertEqual(df_ess_fixo["descricao"].tolist(), ["Salário Paulo", "Aluguel"])

        df_busca, _ = build_monthly_ledger(
            self.df_receitas, df_desp_rich, mes_ano="05/2026", busca_texto="jantar"
        )
        self.assertEqual(df_busca["descricao"].tolist(), ["Jantar Fora"])

    def test_find_native_table_last_row_ignores_stray_text_below_gap(self):
        from src.services.data_loader import find_native_table_last_row

        rows = [
            ["Nome", "Valor", "Categoria"],          # linha 1 (cabeçalho)
            ["Aluguel", "2500", "Moradia"],          # linha 2
            ["Mercado", "800", "Alimentação"],       # linha 3 (fim real da tabela)
            ["", "", ""],                            # linha 4
            ["", "", ""],                            # linha 5
            ["", "", ""],                            # linha 6
            ["", "", ""],                            # linha 7 (gap > 3)
            ["", "", "", "TEXTO SOLTO NA PLANILHA"], # linha 8 (deve ser ignorado)
        ]
        self.assertEqual(find_native_table_last_row(rows), 3)

    def test_annual_dossier_and_html(self):
        from src.services.monthly_ledger import build_annual_dossier, get_available_years
        from src.tabs.mural_financeiro import build_annual_dossier_table_html

        anos = get_available_years(self.df_receitas, self.df_despesas, incluir_proventos=False)
        self.assertEqual(anos, [2026])

        dossier = build_annual_dossier(self.df_receitas, self.df_despesas, ano=2026)
        self.assertEqual(dossier["meses_com_dados"], 2)
        self.assertEqual(dossier["meses_positivos"], 2)
        self.assertAlmostEqual(dossier["total_receitas"], 15500.0)
        self.assertAlmostEqual(dossier["total_despesas"], 4000.0)
        self.assertAlmostEqual(dossier["saldo_anual"], 11500.0)
        self.assertEqual(dossier["melhor_mes"]["mes_nome"], "Maio")
        self.assertEqual(dossier["mes_mais_caro"]["mes_nome"], "Maio")
        self.assertEqual(dossier["top_categorias"][0]["categoria"], "Moradia")

        html_out = build_annual_dossier_table_html(dossier, mask_privacy=False)
        self.assertIn("Abril", html_out)
        self.assertIn("Maio", html_out)
        self.assertIn("Total 2026", html_out)
        self.assertIn("+ R$ 15.500,00", html_out)
        self.assertIn("- R$ 4.000,00", html_out)


if __name__ == "__main__":
    unittest.main()
