🌐 **Language / Idioma:** **English** | [Português (PT-BR)](saude_patrimonial_e_processamento_assincrono.pt-BR.md)

# 🩺 Portfolio Health & ⏳ Asynchronous Processing

<!-- doc-ref: src/services/portfolio_health.py::calculate_portfolio_health_indicators -->
<!-- doc-ref: src/services/async_tasks.py::get_task_state -->

> **Objective:** Document the portfolio financial health diagnostics engine (`portfolio_health.py`) and the background task execution architecture with lightweight UI refresh (`async_tasks.py` + `status_banner.py`).

---

## 1. Wealth Diagnostics & Financial Health

- **Service:** `src/services/portfolio_health.py`
- **Unit Tests:** `tests/unit/test_portfolio_health.py`

The `calculate_portfolio_health_indicators` function cross-references current holdings (`df_holdings`), expenses (`df_despesas`), income (`df_receitas`), and historical performance (`df_perf`) to consolidate four pillars:

1. **Emergency Fund Coverage Ratio:**
   - Identifies high-liquidity assets (`Renda Fixa`, `Tesouro Direto`, `Caixa`, `CDB`, `LCI`, `LCA`).
   - Calculates average monthly cost of living (total and essential, with a 70% fallback when the `Essencial vs. Não Essencial` classification is not populated).
   - Returns how many months of essential expenses are covered by the emergency reserve.
2. **Savings Rate & Contribution Capacity:**
   - Measures the ratio between income, expenses, and average monthly surplus available for new investments.
3. **Real Return vs. IPCA:**
   - Compares cumulative nominal portfolio return against cumulative inflation (IPCA) and CDI to measure real purchasing-power gains.
4. **Rebalancing & Target Allocation:**
   - Highlights percentage deviations from target allocation weights per asset class.

---

## 2. Asynchronous Background Processing

- **Service:** `src/services/async_tasks.py`
- **API & UI Component:** `src/api/routers/tasks.py` (SSE `/api/tasks/stream`) & `web/js/app.js` (`#async-tasks-banner`)

### 2.1 Background Worker (`async_tasks.py`)
To prevent heavy operations (TWR historical series calculation, `yfinance` quote loading, or large synchronizations) from blocking web navigation:
- Maintains an in-memory global task registry (`_TASKS`) protected by `threading.Lock()`.
- Exposes thread-safe state controls: `get_task_state`, `is_task_running`, `get_task_result`, `set_task_result`, `clear_task_state`, and partial log streaming (`get_task_logs`).

### 2.2 Progress Banner Without Full-Page Reload (`status_banner.py`)
The `render_async_task_expander` component displays a collapsible `st.expander` while a task is active:
- Uses **Server-Sent Events (SSE)** at `/api/tasks/stream` to push real-time status and log updates to the browser without polling, keeping the entire PWA interface responsive.
- Upon detecting task completion, displays a notification (`st.toast`) and triggers a single `st.rerun()` to automatically refresh charts and tables.
