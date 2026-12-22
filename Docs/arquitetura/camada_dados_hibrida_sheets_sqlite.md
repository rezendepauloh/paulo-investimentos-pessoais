🌐 **Language / Idioma:** **English** | [Português (PT-BR)](camada_dados_hibrida_sheets_sqlite.pt-BR.md)

# Hybrid Data Layer: Google Sheets + Local SQLite

<!-- doc-ref: src/database/db_manager.py::init_db -->
<!-- doc-ref: src/database/db_manager.py::save_dataframe_delta -->
<!-- doc-ref: src/services/data_loader.py::clean_currency -->

> **Objective:** Document the integration between the cloud source of truth (Google Sheets) and the local relational cache (SQLite), detailing incremental synchronization (Delta Sync).

---

## 1. Hybrid Architecture Principle

The system adopts a two-tier persistence strategy:

```mermaid
flowchart LR
    A["Google Sheets<br/>(Source of Truth)"] <-->|Delta Sync / gspread| B["Local SQLite<br/>(data/investimentos.db)"]
    B -->|Optimized Queries & Indexes| C["FastAPI + VanillaJS PWA & Analytics"]
```

### Why hybrid?
- **Google Sheets:** Enables easy and fast editing of entries from any mobile device or browser without requiring a heavy administrative interface.
- **Local SQLite:** Delivers millisecond speed for heavy aggregations, performance time windows, and joins between orders and daily quotes, while avoiding Google Sheets API quota limits (*Rate Limiting*).

---

## 2. SQLite Database Structure (`data/investimentos.db`)

Tables managed by `src/database/db_manager.py` include:

- **`ordens`:** Historical record of asset buys, sells, splits, and stock bonuses.
- **`despesas` / `receitas`:** Historical budget entries by year and category.
- **`proventos`:** Dividends, interest on equity (JCP), and REIT (FII) distributions received.
- **`cotacoes`:** Cache of daily historical quotes fetched from `yfinance`.
- **`demonstrativos`:** Historical Balance Sheet, Income Statement (DRE), and Cash Flow data.
- **`hashes_transacoes`:** SHA-256 signature table for duplicate prevention.

---

## 3. Delta Sync Mechanism

Synchronization performed in `src/services/data_loader.py` operates incrementally:

1. **Metadata Check:** Verifies hashes and modification timestamps of Google Sheets tabs.
2. **Batch Fetch:** Reads only the required data, reducing `gspread` API calls.
3. **SQLite Upsert:** Updates modified records and inserts new entries while maintaining referential integrity.
4. **Safe Append:** When reconciling new expenses in the FastAPI + VanillaJS PWA UI, records are written atomically to SQLite and appended to the corresponding Google Sheets tab.
