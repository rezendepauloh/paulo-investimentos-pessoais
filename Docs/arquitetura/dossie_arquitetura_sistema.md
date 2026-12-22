🌐 **Language / Idioma:** **English** | [Português (PT-BR)](dossie_arquitetura_sistema.pt-BR.md)

# Paulo Investimentos Pessoais — Global Architecture Context Dossier

> **Last Updated:** November 2026  
> **Status:** Active / Personal Production  
> **Objective:** Restore point, technical alignment, and global understanding of the Paulo Investimentos Pessoais ecosystem.
>
> 📌 *The navigation map and master documentation index can be found at [Docs/README.md](../README.md).*

---

## 1. System Overview

**Paulo Investimentos Pessoais** is a complete ecosystem for wealth management, financial intelligence, holdings tracking, and budget control.

- **Purpose:** Deliver consolidated wealth visibility (Brazilian Stocks, FIIs, US Stocks/ETFs, Fixed Income), real-time tracking against market benchmarks (**CDI, IPCA, Ibovespa, S&P 500**), granular budget management, and intelligent bank reconciliation backed by generative AI.
- **Architectural Principles:**
  1. **Speed & Responsiveness:** Local SQLite relational cache for instant queries and fluid FastAPI + VanillaJS + Plotly.js Offline visualizations without network request overhead.
  2. **Decoupled Source of Truth:** Google Sheets spreadsheets maintain durable, user-editable history, integrated via incremental Delta Sync.
  3. **Ingestion Resilience:** Institution-specific dispatchers to handle sign conventions (+/-), layouts, and OFX/CSV tags.
  4. **Containerized Execution:** 100% reproducible environment via Docker Compose with zero local host dependency requirements.

---

## 2. Infrastructure & Container Topology

The ecosystem is orchestrated via **Docker Compose**:

```mermaid
flowchart TD
    subgraph Host ["Host Machine (WSL2 / Linux / Windows)"]
        Browser["Web Browser<br/>(Port 8502)"]
        Script["00-iniciar.sh / 00-iniciar.cmd"]
    end

    subgraph DockerNet ["Internal Docker Network (bridge)"]
        subgraph AppContainer ["Container: paulo-investimentos-app"]
            FastAPI["FastAPI + VanillaJS PWA Offline (src/api/ & web/)"]
            DataLoader["Data Loader & Delta Sync"]
            Analytics["Performance Engine (TWR)"]
            Parsers["Dedicated Institution Parsers"]
            Gemini["Google Gemini (Vision OCR & Allocation)"]
        end

        subgraph LocalData ["Local Persistence (data/)"]
            SQLiteDB[("SQLite: investimentos.db / financas.db")]
            Creds["credentials.json"]
        end
    end

    subgraph ExternalServices ["External / Cloud Services"]
        GSheets["Google Sheets API (gspread)"]
        YFinance["Yahoo Finance API"]
        Pluggy["Pluggy Open Finance API"]
        BCB["Central Bank / Benchmark APIs"]
    end

    Browser -->|HTTP :8502| FastAPI
    Script -->|docker compose up| AppContainer
    AppContainer --> SQLiteDB
    AppContainer --> Creds
    AppContainer --> GSheets
    AppContainer --> YFinance
    AppContainer --> Pluggy
    AppContainer --> BCB
```

---

## 3. System Modules & Components

1. **API & Offline PWA UI (`src/api/`, `web/`):**
   - FastAPI REST/SSE backend + VanillaJS SPA/PWA (100% offline with Service Worker + IndexedDB + zero CDNs in `web/vendor/`), floating popover drawer navigation and URL query parameters (`?tab=...&subtab=...`).
   - Modules for Overview, Performance, Statements, Fundamental Analysis, AI Advisory, Expense Import, Spreadsheet Editor, and Settings.
2. **Business Services (`src/services/`):**
   - `analytics.py`: Time-Weighted Rate of Return (**TWR**), quote normalization, splits, and holdings calculation.
   - `data_loader.py`: Sanitization and bidirectional synchronization between Google Sheets and SQLite.
   - `deduplication.py`: SHA-256 digital signatures and duplicate entry detection.
   - `ai_allocator.py`: Rebalancing suggestions via the Gemini API based on asset allocation models.
   - `ingestion_parser.py` and `src/services/parsers/`: Multimodal and structured bank ingestion.
3. **Persistence (`src/database/db_manager.py`):**
   - Automatic table creation, indexing, and local transactional control for order history, budgets, dividends, and quotes.
