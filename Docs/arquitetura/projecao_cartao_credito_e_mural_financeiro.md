🌐 **Language / Idioma:** **English** | [Português (PT-BR)](projecao_cartao_credito_e_mural_financeiro.pt-BR.md)

# 💳 Credit Card Projection & 🏠 Household Financial Board

<!-- doc-ref: src/services/credit_card_projection.py::calculate_credit_card_projections -->
<!-- doc-ref: src/services/credit_card_projection.py::extract_installment_info -->
<!-- doc-ref: src/services/monthly_ledger.py::get_available_months -->

> **Objective:** Document the architecture, business rules, and data flow of the monthly budget control module (**Household Financial Board**) and installment forecasting module (**Credit Card**).

---

## 1. Installment Control & Credit Card Projection

- **Service:** `src/services/credit_card_projection.py`
- **Interface:** `src/api/routers/cartao_credito.py` & `web/js/views/cartao_credito.js`
- **Unit Tests:** `tests/unit/test_credit_card_projection.py`

### 1.1 Installment Extraction (`extract_installment_info`)
The engine automatically detects installment purchases in expense descriptions using the regex `(\d+)\s*/\s*(\d+)`:
1. Strips purchase date tags beforehand (e.g., `(Compra: 07/08)`) to avoid day/month false positives.
2. Validates the accounting integrity of the fraction (`1 <= parcela_atual <= total_parcelas`).
3. Generates a normalized `nome_base` by removing installment markers (e.g., `- Parcela`), allowing all installments of the same purchase to be grouped together.

### 1.2 Consolidation & Future Projection (`calculate_credit_card_projections`)
From the credit-card-filtered expenses DataFrame, the service consolidates:
- **`compras_ativas`**: Purchases that still have upcoming installments as of the reference date.
- **`compras_finalizadas`**: Installment purchases whose final installment has already been paid off.
- **`projecao_mensal`**: Month-by-month aggregation of future installment commitments.
- **`detalhes_futuros`**: Analytical schedule of all projected installments.
- **`resumo`**: Total remaining debt balance, average monthly commitment, and active purchase count.

Additionally, `calculate_credit_card_health_indicators` and `generate_credit_card_diagnosis` cross-reference future commitments with income to produce accounting solvency indicators and automated diagnostics.

### 1.3 Subtabs & Deep Linking (`?tab=cartao_credito`)
The tab synchronizes the active view via the `subtab_cartao` query parameter:

| Subtab (`&subtab_cartao=`) | Purpose |
| :--- | :--- |
| `visao_geral` | Future bill projection, remaining balance KPIs, and consolidated charts |
| `analise_contabil` | Solvency indicators, income commitment ratio, and diagnosis |
| `compras_ativas` | Detailed table of ongoing installment purchases |
| `finalizacoes_mes` | Installments finishing per month and budget relief calculation |
| `detalhes_mensais` | Future monthly schedule of all upcoming installments |
| `historico_quitadas` | Historical record of already paid-off installment purchases |

---

## 2. Household Financial Board (Consolidated Monthly Statement)

- **Service:** `src/services/monthly_ledger.py`
- **Interface:** `src/api/routers/mural_financeiro.py` & `web/js/views/mural_financeiro.js`
- **Unit Tests:** `tests/unit/test_monthly_ledger.py`

### 2.1 Line-by-Line Chronological Consolidation
`monthly_ledger.py` unifies income and expenses for a given month into a standardized general ledger (`LEDGER_COLUMNS`):
- Safe date conversion (`_parse_dates_safe`) accepting `datetime`, ISO format (`YYYY-MM-DD`), and Brazilian format (`DD/MM/YYYY`).
- Monetary normalization via `clean_currency` and separation of dividend/distribution categories (`CATEGORIAS_PROVENTOS`).
- Calculation of **`valor_assinado`** (positive for inflows, negative for outflows) and **line-by-line running `saldo`**.
- Operational classification preserved per entry: `conta`, `fixo_variavel`, `essencial`, and `realizado`.

### 2.2 Month-over-Month Comparison & Monthly Health
Beyond the chronological statement, the service computes comparative indicators against the previous month, enabling tracking of income, expenses, net balance, and adherence to the household budget.
