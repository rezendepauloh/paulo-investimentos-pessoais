🌐 **Language / Idioma:** **English** | [Português (PT-BR)](README.pt-BR.md)

# 📚 Technical Documentation — Paulo Investimentos Pessoais

> **Unified hub for engineering, architecture, operational manuals, and system guides.**  
> Financial analytics platform and ecosystem built in **Python (FastAPI)** with **VanillaJS + 100% Offline PWA**, designed for wealth management, financial intelligence, portfolio tracking, and budget control.

---

## 🗂️ Documentation Structure & Navigation Map

```text
Docs/
├── README.md                                         # This unified master index (English)
├── README.pt-BR.md                                   # Unified master index (Portuguese)
│
├── 🏛️ arquitetura/                                   # Core engineering and modeling decisions
│   ├── dossie_arquitetura_sistema.md                 # Global architecture overview, data flow, and services
│   ├── camada_dados_hibrida_sheets_sqlite.md         # Hybrid Google Sheets + SQLite model (Delta Sync & indexes)
│   ├── motor_analytics_twr_benchmarks.md             # TWR engine, splits, market quotes, and benchmarks
│   ├── pipeline_ingestao_parsers_dedicados.md        # Bank dispatcher (OFX, CSV), multimodal AI & SHA-256 dedup
│   ├── contexto_e_futuro_parsers.md                  # Detailed operational context & per-bank Strategy pattern
│   ├── projecao_cartao_credito_e_mural_financeiro.md # Credit card installment control & monthly Financial Board
│   ├── saude_patrimonial_e_processamento_assincrono.md # Portfolio health diagnostics & async background workers
│   └── seguranca_fail_closed_e_hardening.md          # Fail-Closed auth, PBKDF2/HMAC, whitelists, and hardening
│
├── 📖 guias/                                         # Practical operation, installation, and utility manuals
│   ├── instalacao_e_deploy_docker.md                 # Docker Compose deployment (WSL, Linux, and Homelab Server)
│   ├── configuracao_google_sheets_e_credenciais.md   # OAuth, Service Account, and .env keys setup
│   ├── conciliacao_gastos_e_extratos.md              # Reconciliation UI, statement & receipt import usage
│   └── scripts_manutencao_e_splits.md                # Diagnostic, migration, and split reconciliation scripts
│
├── 🧪 testes/                                        # Automated test suite and integrity checks
│   └── suite_de_testes_automatizados.md              # Manual for running tests with ColoredTestRunner in Docker
│
└── 🚨 issues/                                        # Roadmap, backlog, and improvement log
    └── backlog_e_historico_de_issues.md              # Delivery history and platform roadmap
```

---

## 🚀 Most Used Quick Links

### 1. Technical Operation & Daily Usage
- **How to run the system on Docker/WSL:** [Installation & Docker Deployment Guide](guias/instalacao_e_deploy_docker.md)
- **How to obtain and configure Google Sheets credentials:** [Credentials & Google Sheets Setup](guias/configuracao_google_sheets_e_credenciais.md)
- **How to reconcile bank and credit card statements:** [Expense Reconciliation & Ingestion Guide](guias/conciliacao_gastos_e_extratos.md)
- **How to adjust stock splits and run diagnostics:** [Maintenance & Stock Split Scripts](guias/scripts_manutencao_e_splits.md)

### 2. Software Engineering & Architecture
- **Macro view and system technical decisions:** [Global Architecture Dossier](arquitetura/dossie_arquitetura_sistema.md)
- **How hybrid persistence works (Google Sheets + SQLite):** [Hybrid Data Layer](arquitetura/camada_dados_hibrida_sheets_sqlite.md)
- **How returns (TWR) and benchmarks are calculated:** [Analytics Engine & Benchmarks](arquitetura/motor_analytics_twr_benchmarks.md)
- **How dedicated per-bank parsers work:** [Ingestion Pipeline & Dedicated Parsers](arquitetura/pipeline_ingestao_parsers_dedicados.md)
- **Detailed view and per-bank ingestion strategy:** [Parser Context & Roadmap](arquitetura/contexto_e_futuro_parsers.md)
- **How credit card projection and the Financial Board work:** [Credit Card Projection & Financial Board](arquitetura/projecao_cartao_credito_e_mural_financeiro.md)
- **How portfolio health and background tasks work:** [Portfolio Health & Asynchronous Processing](arquitetura/saude_patrimonial_e_processamento_assincrono.md)
- **How Fail-Closed security and hardening operate:** [Security Architecture (Fail-Closed & Hardening)](arquitetura/seguranca_fail_closed_e_hardening.md)

### 3. Quality, Testing & Roadmap
- **How to run the test suite with strict validation:** [Automated Test Suite Manual](testes/suite_de_testes_automatizados.md)
- **Tracking the project roadmap and deliveries:** [Backlog & Issue History](issues/backlog_e_historico_de_issues.md)
- **Guidelines for autonomous coding agents:** [AGENTS.md](../AGENTS.md)
