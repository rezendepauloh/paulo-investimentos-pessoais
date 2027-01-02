🌐 **Language / Idioma:** **English** | [Português (PT-BR)](README.pt-BR.md)

# 📈 Paulo Investimentos Pessoais — Financial Platform & Wealth Intelligence

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PWA Offline](https://img.shields.io/badge/PWA-100%25_Offline-00E676?style=for-the-badge&logo=pwa&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-Local%20Cache-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Google Sheets](https://img.shields.io/badge/Google%20Sheets-Source%20of%20Truth-34A853?style=for-the-badge&logo=googlesheets&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google%20Gemini-Vision%20%26%20AI-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Interactive%20Charts-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-Automated%20Suites-brightgreen?style=for-the-badge)

**Analytical platform and financial orchestrator for wealth management, allocation intelligence, TWR performance tracking, and bank reconciliation.**

[Documentation Hub (Docs)](Docs/README.md) • [Engineering Guidelines (AGENTS.md)](AGENTS.md) • [Docker Deployment Guide](Docs/guias/instalacao_e_deploy_docker.md)

</div>

---

## 📋 Executive Summary

- [1. Overview](#-1-overview)
- [2. System Architecture](#-2-system-architecture)
- [3. Modules & Features](#-3-modules--features)
  - [3.1 Wealth Dashboard & Overview](#31-wealth-dashboard--overview)
  - [3.2 Time-Weighted Rate of Return (TWR) & Benchmarks](#32-time-weighted-rate-of-return-twr--benchmarks)
  - [3.3 Analytical Statements, Income & Expenses](#33-analytical-statements-income--expenses)
  - [3.4 Fundamental Analysis (Stocks & REITs/FIIs)](#34-fundamental-analysis-stocks--reitsfiis)
  - [3.5 AI-Powered Allocation & Advisory](#35-ai-powered-allocation--advisory)
  - [3.6 Intelligent Ingestion & Hybrid Reconciliation](#36-intelligent-ingestion--hybrid-reconciliation)
  - [3.7 Interactive Data & Spreadsheet Editor](#37-interactive-data--spreadsheet-editor)
  - [3.8 System Settings & Diagnostics](#38-system-settings--diagnostics)
  - [3.9 Household Financial Board](#39-household-financial-board)
  - [3.10 Credit Card & Installment Control](#310-credit-card--installment-control)
- [4. Directory Structure](#-4-directory-structure)
- [5. How to Run (Docker Compose / WSL)](#-5-how-to-run-docker-compose--wsl)
- [6. Deep Linking & Quick URLs](#-6-deep-linking--quick-urls)
- [7. Automated Test Suite](#-7-automated-test-suite)
- [8. Technical Documentation Hub](#-8-technical-documentation-hub)

---

## 🎯 1. Overview

**Paulo Investimentos Pessoais** is a complete financial engineering and wealth intelligence ecosystem built in **Python (FastAPI)** with **VanillaJS + 100% Offline PWA** (zero CDNs), designed to unify investment management (Brazilian Stocks, FIIs, US Stocks/ETFs, and Fixed Income) with monthly and annual household budgeting.

The platform combines the flexibility of **Google Sheets** (as a durable cloud source of truth) with the analytical power and speed of **local SQLite**, enabling instant consolidations, intelligent bank statement reconciliation with dedicated parsers, and automated portfolio allocation advisory powered by **Google Gemini**.

---

## 🏛️ 2. System Architecture

The ecosystem operates in a decoupled, 100% containerized manner via **Docker Compose**:

```mermaid
flowchart TD
    subgraph Host["Host Machine (Windows / WSL2 / Linux)"]
        Browser["Web Browser (Port 8502)"]
        Launcher["00-iniciar.sh / 00-iniciar.cmd"]
    end

    subgraph DockerCompose["Docker Compose Stack"]
        subgraph AppContainer["paulo-investimentos-app (Python 3.12-slim)"]
            ST["FastAPI + VanillaJS PWA Offline (src/api/ & web/)"]
            DL["Data Loader & Delta Sync"]
            Analytics["TWR Performance Engine"]
            Parsers["Dedicated Bank Parser Dispatcher"]
            AI["AI Agent (Gemini Vision + Allocation)"]
        end

        subgraph Storage["Local Persistence (data/ Volumes)"]
            DB[("Local SQLite Cache (investimentos.db / financas.db)")]
            Creds["credentials.json (Google OAuth)"]
        end
    end

    subgraph Cloud["External & Cloud Services"]
        Sheets["Google Sheets API (gspread)"]
        YF["Yahoo Finance (Quotes & Splits)"]
        Pluggy["Pluggy Open Finance"]
        BCB["Central Bank of Brazil (CDI / IPCA)"]
    end

    Browser -->|HTTP :8502| ST
    Launcher -->|docker compose up| AppContainer
    AppContainer --> DB
    AppContainer --> Creds
    AppContainer --> Sheets
    AppContainer --> YF
    AppContainer --> Pluggy
    AppContainer --> BCB
```

---

## 🚀 3. Modules & Features

### 3.1 Wealth Dashboard & Overview
- Total net worth and consolidation in Brazilian Reais (**BRL**) with real-time dynamic FX conversion for international assets.
- Asset class allocation (Brazilian Stocks, FIIs, US Stocks/ETFs, Fixed Income) in interactive Plotly pie/treemap charts.
- Budget cash flow indicators, annual goals, and contribution tracking.

### 3.2 Time-Weighted Rate of Return (TWR) & Benchmarks
- Returns calculated using the official **Time-Weighted Rate of Return (TWR)** methodology, eliminating distortions from cash inflows and outflows.
- Automatic reconciliation of B3 stock splits and reverse splits.
- Direct comparison of the portfolio equity curve against official benchmarks: **CDI, IPCA, IPCA+6%, Ibovespa (^BVSP), and S&P 500 (^GSPC)**.

### 3.3 Analytical Statements, Income & Expenses
- Advanced filtering and analytical views by subtabs: income, expenses, dividends/JCP, and buy/sell orders.
- Breakdown by accounting period, accounts, and cost centers.

### 3.4 Fundamental Analysis (Stocks & REITs/FIIs)
- Balance Sheet, Income Statement (DRE), and Cash Flow history automatically imported via `yfinance` across multiple years and quarters.
- Valuation multiples and indicators (P/E, P/B, Dividend Yield, ROE, Net Debt/EBITDA).

### 3.5 AI-Powered Allocation & Advisory
- Didactic portfolio allocation recommendations guided by modern diversification principles.
- Risk/return balance analysis powered by the **Google Gemini** API.

### 3.6 Intelligent Ingestion & Hybrid Reconciliation
- **Multimodal OCR:** Reading of payment receipts and Pix slips via **Gemini Vision** with structured parsing via Pydantic.
- **Dedicated Bank Parsers:** Strategy pattern for `.OFX` and `.CSV` files with bank-specific sign and header rules for:
  - 🏦 Sicredi, Banco Inter, C6 Bank, Nubank, 99 Pay, Mercado Pago, XP/B3, and Store Cards (Vuon/Renner).
- **Duplicate Detection:** SHA-256 digital signature per transaction to flag repeated entries inside the interactive **Tabulator** grid.

### 3.7 Interactive Data & Spreadsheet Editor
- Editable **Tabulator** grid (100% offline in `web/vendor/`) for review, batch adjustments, and direct reconciliation with atomic persistence to SQLite and Google Sheets.

### 3.8 System Settings & Diagnostics
- Connection and API health monitoring (Google Sheets, Gemini, Pluggy, Yahoo Finance).
- Accounting consistency diagnostics and manual synchronization triggers.

### 3.9 Household Financial Board
- Consolidated monthly general ledger (`monthly_ledger.py`) unifying inflows and outflows in chronological order with a **line-by-line running balance**.
- Direct month-over-month comparison and household budget health indicators.

### 3.10 Credit Card & Installment Control
- Automatic extraction of installment purchases (`X/Y`) from credit card statements (`credit_card_projection.py`).
- Month-by-month future bill projection, remaining debt balance, accounting solvency analysis, budget relief as installments finish, and paid-off purchase history.

---

## 📁 4. Directory Structure

```text
paulo-investimentos-pessoais/
├── 00-iniciar.cmd              # Quick launch shortcut for Windows
├── 00-iniciar.sh               # Launcher for Linux / WSL (Docker Compose)
├── AGENTS.md                   # Universal guidelines for autonomous coding agents
├── Dockerfile                  # Python 3.12-slim-bookworm + uv + Uvicorn container
├── docker-compose.yml          # Development FastAPI + PWA app orchestration (port 8502)
├── docker-compose.server.yml   # Production / homelab server orchestration
├── pyproject.toml              # Dependencies managed via uv
├── uv.lock                     # Deterministic lockfile (uv)
├── cspell.json                 # Spell checker dictionary
│
├── .github/                    # CI/CD automation (GitHub Actions)
│   └── workflows/
│       └── deploy.yml          # Automated homelab (UmbrelOS) deploy via self-hosted runner
│
├── Docs/                       # 📚 Unified Technical Documentation Hub (EN + PT-BR)
│   ├── README.md               # Master navigable index (English)
│   ├── README.pt-BR.md         # Master navigable index (Portuguese)
│   ├── arquitetura/            # Architecture dossier, hybrid DB, TWR, and parsers
│   ├── guias/                  # Docker deploy, Google Sheets, reconciliation, maintenance
│   ├── testes/                 # Automated test suite guide
│   └── issues/                 # Official backlog and delivery history
│
├── assets/                     # Visual assets and styling
│   └── css/styles.css          # Design system, glassmorphism, and dark theme
│
├── data/                       # Local credentials and database storage
│   ├── credentials.json        # Google Cloud Service Account key (gitignored)
│   ├── investimentos.db        # Local SQLite database
│   └── financas.db             # Complementary SQLite database
│
├── logs/                       # Partitioned rotating logs (3MB, max 3 backups)
│   ├── app/                    # Lifecycle and general events
│   ├── components/             # Header and sidebar events
│   ├── database/               # SQLite transactions and delta sync logs
│   ├── services/               # External connectors and API logs
│   └── tabs/                   # Per-tab/module logs
│
├── src/                        # Modular application source code
│   ├── api/                    # FastAPI REST/SSE layer (main.py, auth.py, dependencies.py, routers/{tasks,configuracoes,visao_geral,mural_financeiro,cartao_credito,extratos,desempenho,fundamentalista,consultoria_ia,importar_gastos,editor_planilhas}.py)
│   ├── database/               # SQLite persistence layer (db_manager.py)
│   ├── services/               # Calculation engines, connectors, and intelligence
│   │   ├── parsers/            # Dedicated bank institution parsers
│   │   ├── data_loader.py      # Google Sheets / SQLite loading and sanitization
│   │   ├── analytics.py        # TWR calculation engine, quotes, and benchmarks
│   │   ├── async_tasks.py      # Background task manager (Background Worker)
│   │   ├── cache.py            # Thread-safe in-memory TTL and resource cache (UI-independent)
│   │   ├── credit_card_projection.py # Credit card installment projection & solvency
│   │   ├── fundamental_analysis.py   # Fundamental indicators and statements
│   │   ├── monthly_ledger.py   # Monthly consolidation of inflows, outflows & running balance
│   │   ├── portfolio_health.py # Wealth health diagnostics & emergency fund
│   │   ├── ai_allocator.py     # Portfolio advisory & optimization via Gemini
│   │   ├── deduplication.py    # SHA-256 hash generator & duplicate detector
│   │   ├── ingestion_parser.py # OFX, CSV, and multimodal OCR statement ingestion
│   │   └── pluggy_service.py   # Open Finance connector (Pluggy API)
│   └── utils/                  # Shared utilities (formatting, logger, security)
│
├── web/                        # Offline-first VanillaJS + PWA frontend (assets vendored in web/vendor/)
│
├── scripts/                    # Diagnostic, maintenance, and migration utility scripts
│   ├── auto_ajustar_splits.py  # Stock split reconciliation script
│   ├── check-docs-i18n.sh      # Automated bilingual docs parity checker (EN + PT-BR)
│   ├── corrigir_planilha.py    # Batch spreadsheet record sanitization & repair
│   ├── diagnostico.py          # Environment and database integrity validation
│   ├── download_libs.py        # Offline frontend libraries & local WOFF2 fonts downloader (Zero CDN)
│   └── remover_linha_eztc.py   # Surgical removal of a distorted spreadsheet entry
│
└── tests/                      # Automated test suite
    ├── conftest.py             # Shared Pytest fixtures and mocks
    ├── run_all.py              # Unified custom test runner
    ├── test_helpers.py         # Helpers for test data injection
    ├── unit/                   # Unit tests for services and utilities
    └── integration/            # Integration tests (SQLite flow, delta sync, parsers)
```

---

## ⚡ 5. How to Run (Docker Compose / WSL)

### 1. Clone or Navigate to the Directory

```bash
cd ~/Documentos/DevProjects/Python/paulo-investimentos-pessoais
```

### 2. Configure `.env`, Fail-Closed Authentication, and Credentials

```bash
cp .env.example .env
chmod 600 .env
```

Fill in the spreadsheet IDs, `GEMINI_API_KEY`, generate the access password hash (`DASHBOARD_AUTH_PASSWORD_HASH`) and session secret (`DASHBOARD_SESSION_SECRET`), and save `credentials.json` at `data/credentials.json` (with `chmod 600`). The dashboard runs in **Fail-Closed** mode with default binding restricted to `127.0.0.1`. For full instructions, see the [Credentials & Google Sheets Setup Guide](Docs/guias/configuracao_google_sheets_e_credenciais.md).

### 3. Start the Application

```bash
chmod 755 00-iniciar.sh
./00-iniciar.sh
```

The web interface will be available locally at: **`http://127.0.0.1:8502`** (or via SSH tunnel in remote environments).

#### Launcher CLI Flags (`00-iniciar.sh`)

| Flag | Aliases | Action |
| :--- | :--- | :--- |
| `--start` | `-s` | Starts the FastAPI + Offline PWA Dashboard via Docker Compose |
| `--build` | `-b` | Rebuilds the Docker image and starts the dashboard |
| `--api` | — | Alias for `--start` (starts the FastAPI + Offline PWA dashboard) |
| `--download-libs` | `-dl` | Downloads 100% offline frontend libraries & fonts into `web/vendor/` (`scripts/download_libs.py`) |
| `--diagnostico` | `--diag` | Runs the portfolio diagnostic script (`scripts/diagnostico.py`) |
| `--test` | `--tests`, `-t` | Runs the full automated test suite (`tests/run_all.py`) |
| `--rebuild` | `-r` | Rebuilds the Docker image from scratch (`--no-cache`) |
| `--down` | `--stop`, `-d` | Stops and removes system containers |
| `--deploy` | `-dp` | Runs remote deployment to the server / Homelab (Fail-Closed) |
| `--help` | `-h` | Displays full usage help in the terminal |

---

## 🧭 6. Deep Linking & Quick URLs

The application synchronizes tab and subtab state in the browser URL query parameters:

| Module | URL Parameter | Available Subtabs (`&subtab=`) |
| :--- | :--- | :--- |
| **📊 Overview & Budget** | `?tab=visao_geral` | — |
| **🏠 Household Financial Board** | `?tab=mural_financeiro` | — |
| **💳 Credit Card & Installments** | `?tab=cartao_credito` | `&subtab_cartao=visao_geral`, `analise_contabil`, `compras_ativas`, `finalizacoes_mes`, `detalhes_mensais`, `historico_quitadas` |
| **📈 Performance & Benchmarks** | `?tab=desempenho` | — |
| **📑 Statements & Entries** | `?tab=extratos` | `&subtab=receitas`, `&subtab=despesas`, `&subtab=dividendos`, `&subtab=ordens` |
| **🔍 Fundamental Analysis** | `?tab=fundamentalista` | `&subtab=balanco`, `&subtab=dre`, `&subtab=fluxo` |
| **🤖 AI Allocation Advisory** | `?tab=consultoria_ia` | — |
| **📥 Ingestion & Reconciliation** | `?tab=importar_gastos` | `&subtab=comprovantes`, `&subtab=arquivos`, `&subtab=open_finance` |
| **📝 Spreadsheet Editor** | `?tab=editor_planilhas` | — |
| **⚙️ System Settings** | `?tab=configuracoes` | — |

---

## 🧪 7. Automated Test Suite

Functional and security integrity is guaranteed by a comprehensive automated test suite (including secret scanning across `git ls-files`, Fail-Closed locks, HTTP `401`/`429` negative tests, and sanitization checks):

```bash
# Recommended execution via launcher (mounts tests/ and scripts/ read-only)
./00-iniciar.sh --test

# Or with the container directly (passing test volumes)
docker compose run --rm -v "$(pwd)/tests:/app/tests:ro" -v "$(pwd)/scripts:/app/scripts:ro" app python tests/run_all.py

# Or targeted execution via pytest
docker compose run --rm -v "$(pwd)/tests:/app/tests:ro" app pytest tests/unit/test_security.py -v
```

For more details on mocks and fixtures, see the [Automated Test Suite Manual](Docs/testes/suite_de_testes_automatizados.md).

---

## 📚 8. Technical Documentation Hub

For in-depth documentation on business rules, database modeling, OCR flows, and operational manuals, visit the [Technical Documentation Hub in Docs/](Docs/README.md):

- **🏛️ Architecture (`Docs/arquitetura/`):**
  - [Global System Architecture Dossier](Docs/arquitetura/dossie_arquitetura_sistema.md)
  - [Hybrid Data Layer (Google Sheets + SQLite)](Docs/arquitetura/camada_dados_hibrida_sheets_sqlite.md)
  - [Analytics Engine, TWR & Benchmarks](Docs/arquitetura/motor_analytics_twr_benchmarks.md)
  - [Ingestion Pipeline & Dedicated Parsers](Docs/arquitetura/pipeline_ingestao_parsers_dedicados.md)
  - [Parser Context & Roadmap](Docs/arquitetura/contexto_e_futuro_parsers.md)
  - [Credit Card Projection & Household Financial Board](Docs/arquitetura/projecao_cartao_credito_e_mural_financeiro.md)
  - [Portfolio Health & Asynchronous Processing](Docs/arquitetura/saude_patrimonial_e_processamento_assincrono.md)
  - [Fail-Closed Security & Hardening](Docs/arquitetura/seguranca_fail_closed_e_hardening.md)
- **📖 Operational Guides (`Docs/guias/`):**
  - [Installation & Docker Deployment](Docs/guias/instalacao_e_deploy_docker.md)
  - [Google Sheets & Credentials Setup](Docs/guias/configuracao_google_sheets_e_credenciais.md)
  - [Expense & Statement Reconciliation](Docs/guias/conciliacao_gastos_e_extratos.md)
  - [Maintenance & Stock Split Scripts](Docs/guias/scripts_manutencao_e_splits.md)
- **🧪 Testing & Quality (`Docs/testes/`):**
  - [Automated Test Suite & Governance](Docs/testes/suite_de_testes_automatizados.md)
- **🚨 Issues & Roadmap (`Docs/issues/`):**
  - [Backlog & Issue History](Docs/issues/backlog_e_historico_de_issues.md)
