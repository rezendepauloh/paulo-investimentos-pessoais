🌐 **Idioma / Language:** [English](projecao_cartao_credito_e_mural_financeiro.md) | **Português (PT-BR)**

# 💳 Projeção de Cartão de Crédito & 🏠 Mural Financeiro da Casa

<!-- doc-ref: src/services/credit_card_projection.py::calculate_credit_card_projections -->
<!-- doc-ref: src/services/credit_card_projection.py::extract_installment_info -->
<!-- doc-ref: src/services/monthly_ledger.py::get_available_months -->

> **Objetivo:** Documentar a arquitetura, regras de negócio e fluxo de dados dos módulos de controle orçamentário mensal (**Mural Financeiro**) e previsão de parcelamentos (**Cartão de Crédito**).

---

## 1. Controle de Parcelas & Projeção de Cartão de Crédito

- **Serviço:** `src/services/credit_card_projection.py`
- **Interface:** `src/api/routers/cartao_credito.py` e `web/js/views/cartao_credito.js`
- **Testes Unitários:** `tests/unit/test_credit_card_projection.py`

### 1.1 Extração de Parcelamentos (`extract_installment_info`)
O motor identifica automaticamente compras parceladas nas descrições de despesas utilizando a regex `(\d+)\s*/\s*(\d+)`:
1. Remove previamente tags de data de compra (ex.: `(Compra: 07/08)`) para evitar falsos positivos de dia/mês.
2. Valida a integridade contábil da fração (`1 <= parcela_atual <= total_parcelas`).
3. Gera um `nome_base` normalizado removendo marcadores de parcela (ex.: `- Parcela`), permitindo agrupar todas as parcelas de uma mesma compra.

### 1.2 Consolidação e Projeção Futura (`calculate_credit_card_projections`)
A partir do DataFrame de despesas filtradas por cartão de crédito, o serviço consolida:
- **`compras_ativas`**: Compras que ainda possuem parcelas vincendas a partir da data de referência.
- **`compras_finalizadas`**: Compras parceladas cuja última parcela já foi quitada.
- **`projecao_mensal`**: Agregação mês a mês do compromisso futuro de parcelas.
- **`detalhes_futuros`**: Cronograma analítico de todas as parcelas projetadas.
- **`resumo`**: Saldo residual devedor total, média mensal comprometida e quantidade de compras ativas.

Complementarmente, `calculate_credit_card_health_indicators` e `generate_credit_card_diagnosis` cruzam o comprometimento futuro com as receitas para gerar indicadores contábeis de solvência e diagnóstico automatizado.

### 1.3 Subabas e Deep Linking (`?tab=cartao_credito`)
A aba sincroniza a visualização ativa via parâmetro `subtab_cartao`:

| Subaba (`&subtab_cartao=`) | Finalidade |
| :--- | :--- |
| `visao_geral` | Projeção de faturas futuras, KPIs de saldo residual e gráficos consolidados |
| `analise_contabil` | Indicadores de solvência, comprometimento de renda e diagnóstico |
| `compras_ativas` | Tabela detalhada de compras parceladas em andamento |
| `finalizacoes_mes` | Término de parcelas por mês e cálculo de alívio orçamentário |
| `detalhes_mensais` | Cronograma mensal futuro de todas as parcelas vincendas |
| `historico_quitadas` | Registro histórico de parcelamentos já finalizados |

---

## 2. Mural Financeiro da Casa (Extrato Mensal Consolidado)

- **Serviço:** `src/services/monthly_ledger.py`
- **Interface:** `src/api/routers/mural_financeiro.py` e `web/js/views/mural_financeiro.js`
- **Testes Unitários:** `tests/unit/test_monthly_ledger.py`

### 2.1 Consolidação Cronológica Linha a Linha
O `monthly_ledger.py` unifica receitas e despesas de um mês específico em um livro-razão (*ledger*) padronizado (`LEDGER_COLUMNS`):
- Conversão segura de datas (`_parse_dates_safe`) aceitando `datetime`, formato ISO (`YYYY-MM-DD`) e padrão brasileiro (`DD/MM/YYYY`).
- Normalização monetária via `clean_currency` e separação de categorias de proventos (`CATEGORIAS_PROVENTOS`).
- Cálculo de **`valor_assinado`** (positivo para entradas, negativo para saídas) e **`saldo` acumulado linha a linha**.
- Classificação operacional preservada por lançamento: `conta`, `fixo_variavel`, `essencial` e `realizado`.

### 2.2 Comparativo e Saúde Mensal
Além do extrato cronológico, o serviço calcula indicadores comparativos em relação ao mês anterior, permitindo acompanhar evolução de receitas, despesas, saldo líquido e aderência ao orçamento doméstico.
