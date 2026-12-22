🌐 **Idioma / Language:** [English](saude_patrimonial_e_processamento_assincrono.md) | **Português (PT-BR)**

# 🩺 Saúde Patrimonial & ⏳ Processamento Assíncrono

<!-- doc-ref: src/services/portfolio_health.py::calculate_portfolio_health_indicators -->
<!-- doc-ref: src/services/async_tasks.py::get_task_state -->

> **Objetivo:** Documentar o motor de diagnóstico de saúde financeira da carteira (`portfolio_health.py`) e a arquitetura de execução de tarefas em segundo plano com streaming SSE (`async_tasks.py` + `src/api/routers/tasks.py`).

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
- **API & Componente de UI:** `src/api/routers/tasks.py` (SSE `/api/tasks/stream`) e `web/js/app.js` (`#async-tasks-banner`)

### 2.1 Background Worker (`async_tasks.py`)
Para evitar que operações pesadas (cálculo de série histórica TWR, carga de cotações via `yfinance` ou sincronizações extensas) bloqueiem a navegação web:
- Mantém um registro global de tarefas em memória (`_TASKS`) protegido por `threading.Lock()`.
- Expõe controle de estado thread-safe: `get_task_state`, `is_task_running`, `get_task_result`, `set_task_result`, `clear_task_state` e leitura de logs parciais (`get_task_logs`).

### 2.2 Banner de Progresso em Tempo Real via SSE (`src/api/routers/tasks.py`)
O componente `render_async_task_expander` exibe um `st.expander` recolhível enquanto a tarefa estiver ativa:
- Utiliza **Server-Sent Events (SSE)** em `/api/tasks/stream` para transmitir status e logs em tempo real sem polling, mantendo toda a interface PWA totalmente responsiva.
- Ao detectar a conclusão da tarefa, exibe uma notificação (`st.toast`) e dispara um único `st.rerun()` para atualizar gráficos e tabelas automaticamente.
