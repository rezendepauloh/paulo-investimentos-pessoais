🌐 **Idioma / Language:** [English](saude_patrimonial_e_processamento_assincrono.md) | **Português (PT-BR)**

# 🩺 Saúde Patrimonial & ⏳ Processamento Assíncrono

<!-- doc-ref: src/services/portfolio_health.py::calculate_portfolio_health_indicators -->
<!-- doc-ref: src/services/async_tasks.py::get_task_state -->

> **Objetivo:** Documentar o motor de diagnóstico de saúde financeira da carteira (`portfolio_health.py`) e a arquitetura de execução de tarefas em segundo plano com atualização leve (`async_tasks.py` + `status_banner.py`).

---

## 1. Diagnóstico Patrimonial & Saúde Financeira

- **Serviço:** `src/services/portfolio_health.py`
- **Testes Unitários:** `tests/unit/test_portfolio_health.py`

A função `calculate_portfolio_health_indicators` cruza posições atuais (`df_holdings`), despesas (`df_despesas`), receitas (`df_receitas`) e performance histórica (`df_perf`) para consolidar quatro pilares:

1. **Índice de Cobertura da Reserva de Emergência:**
   - Identifica ativos de alta liquidez (`Renda Fixa`, `Tesouro Direto`, `Caixa`, `CDB`, `LCI`, `LCA`).
   - Calcula o custo de vida mensal médio (total e essencial, com fallback de 70% quando a classificação `Essencial vs. Não Essencial` não estiver preenchida).
   - Retorna quantos meses de custo essencial estão cobertos pela reserva.
2. **Taxa de Poupança & Capacidade de Aporte:**
   - Mede a relação entre receitas, despesas e sobra mensal média disponível para novos aportes.
3. **Rentabilidade Real vs. IPCA:**
   - Compara o retorno nominal acumulado da carteira contra a inflação acumulada (IPCA) e CDI para apurar o ganho real de poder de compra.
4. **Rebalanceamento & Alocação Orientada:**
   - Aponta desvios percentuais em relação às metas de alocação por classe de ativo.

---

## 2. Processamento Assíncrono em Segundo Plano

- **Serviço:** `src/services/async_tasks.py`
- **Componente de UI:** `src/components/status_banner.py`

### 2.1 Background Worker (`async_tasks.py`)
Para evitar que operações pesadas (cálculo de série histórica TWR, carga de cotações via `yfinance` ou sincronizações extensas) congelem a navegação do Streamlit:
- Mantém um registro global de tarefas em memória (`_TASKS`) protegido por `threading.Lock()`.
- Expõe controle de estado thread-safe: `get_task_state`, `is_task_running`, `get_task_result`, `set_task_result`, `clear_task_state` e leitura de logs parciais (`get_task_logs`).

### 2.2 Banner de Progresso sem Recarga Global (`status_banner.py`)
O componente `render_async_task_expander` exibe um `st.expander` recolhível enquanto a tarefa estiver ativa:
- Utiliza `@st.fragment(run_every="2s")` para atualizar apenas o bloco de logs a cada 2 segundos, mantendo o restante da interface totalmente responsiva.
- Ao detectar a conclusão da tarefa, exibe uma notificação (`st.toast`) e dispara um único `st.rerun()` para atualizar gráficos e tabelas automaticamente.
