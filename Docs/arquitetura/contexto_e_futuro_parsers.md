🌐 **Language / Idioma:** **English** | [Português (PT-BR)](contexto_e_futuro_parsers.pt-BR.md)

# Context Documentation & Future Vision — Paulo Investimentos Pessoais

> **Last Updated:** October 2026  
> **Status:** Active / Continuous Development  
> **Purpose:** Record of the technical ecosystem, business rules, and architectural planning for specialized per-institution financial ingestion.

---

## 1. System Overview

**Paulo Investimentos Pessoais** is a complete ecosystem for wealth management, financial intelligence, and budget control. The system integrates:

1. **Dashboard & Financial Visualization (FastAPI + VanillaJS + Plotly.js Offline + PWA):**
   - **Overview:** Net worth balance, asset class distribution (Brazilian Stocks, FIIs, US Stocks/ETFs, Fixed Income), goal tracking, and recent budget cash flow.
   - **Portfolio Performance:** Share-based historical return calculation (**TWR - Time-Weighted Rate of Return**), official splits, and direct comparison against market benchmarks (CDI, IPCA, IPCA+6%, Ibovespa, S&P 500).
   - **Statements & Entries:** Analytical visualization and granular filtering of income, expenses, contributions, and dividends.
   - **Fundamental Analysis:** Historical Balance Sheet, Income Statement (DRE), and Cash Flow automatically imported via `yfinance` across multiple years/quarters.
   - **AI-Powered Advisory:** Didactic recommendations and dynamic Markowitz-based allocation using **Google Gemini 1.5 Flash**.
   - **Intelligent Ingestion & Reconciliation:** Multimodal receipt reading (AI OCR), bank file decoding (.OFX / .CSV), Open Finance (Pluggy), and interactive review editor with real-time duplicate detection.
   - **Settings & Diagnostics:** Credential management, API health status, and database accounting consistency validation.

2. **Hybrid Data Layer (Google Sheets + Local SQLite):**
   - **Google Sheets:** User's historical source of truth accessed via the official Google API (`gspread`).
   - **Local SQLite (`data/investimentos.db`):** High-performance relational cache for incremental synchronization (Delta Sync), daily quotes, and historical financial statements.

3. **Automation, Infrastructure & Homelab:**
   - Docker container based on Debian Bookworm (`python:3.12-slim-bookworm`).
   - Local execution orchestrated via `docker compose` with full CLI launcher scripts for Linux (`./00-iniciar.sh`) and Windows (`00-iniciar.cmd`).
   - One-click remote deployment to a Mini PC / Homelab server (Dockge).

4. **Quality & Software Assurance:**
   - Comprehensive automated test suite (`tests/`) with `ColoredTestRunner` covering unit tests for financial rules, SQLite persistence, holdings calculation, and end-to-end reconciliation integration.

---

## 2. The Current Data Ingestion Challenge

Currently, the ingestion module (`src/services/ingestion_parser.py`) supports:
- Reading receipts and photos via **Gemini Multimodal Vision**.
- Reading `.OFX` files via a structured parser (`ofxtools` with Regex fallback).
- Generic `.CSV` reading with delimiter detection and dynamic column mapping.
- Open Finance connection via **Pluggy**.

### The Identified Problem:
Each commercial bank, credit union, or brokerage (Inter, Sicredi, C6, Nubank, XP, Mercado Pago, 99 Pay, Itaú, etc.) has:
1. **Opposite sign conventions:** In some banks, purchases appear as negative values (`-150.00`), whereas in other credit card statements purchases are positive and payments appear as credits.
2. **Heterogeneous CSV column layouts:** Columns such as `Data / Histórico / Lançamento / Saldo / Valor (R$) / Débito / Crédito / Categoria`.
3. **OFX description patterns and codes:** `<MEMO>`, `<NAME>` tags and `<TRNTYPE>` codes vary across financial institutions (e.g., an incoming Pix may arrive as `CREDIT`, `TRANSFER`, or `OTHER`).
4. **Screenshot/receipt formatting:** Each app has its own visual layout, fonts, and specific fields (e.g., Sicredi Pix receipts include sender branch/account, whereas Nubank prioritizes the end-to-end identifier).

---

## 3. Future Vision: Dedicated Per-Institution Parser Architecture

To achieve a **100% accurate, error-free experience tailored to the user's reality**, ingestion follows the **Strategy / Per-Institution Dispatcher Pattern**.

### 3.1. User Experience (FastAPI + VanillaJS PWA)

In the **Intelligent Ingestion & Expense Reconciliation** tab:
1. Before uploading files or images, the user sees a visual selector:
   ```text
   [ Select Financial Institution / Source ]
   ┌────────────────────────────────────────────────────────┐
   │ 🏦 Sicredi                                           ▼ │
   │   - 🏦 Banco Inter                                     │
   │   - 🏦 C6 Bank                                         │
   │   - 🟣 Nubank                                          │
   │   - 🟡 XP Investimentos                                │
   │   - 🟢 Mercado Pago                                    │
   │   - 🟠 99 Pay                                          │
   │   - 🏛️ Other / Generic (Auto-Detection)                │
   └────────────────────────────────────────────────────────┘
   ```
2. After selecting a bank, the system displays institution-specific guidance (e.g., *"Tip: In Sicredi Internet Banking, export the checking account statement in .OFX or .CSV format"*).
3. The selector dispatches parsing to the **dedicated function (`def`)** for that institution, ensuring:
   - Value sanitization and exact sign handling.
   - Automatic normalization of credit/debit accounts (`Conta debitada = 'Sicredi'`).
   - Accurate identification of fees, interest on equity, cashback, refunds, and internal transfers between own accounts.

### 3.2. Planned Dedicated Parsers Layout

The `src/services/` folder contains organized submodules for each institution:

```text
src/services/parsers/
├── __init__.py                # Unified dispatcher (bank registry)
├── base_parser.py             # Base class/interface standardizing the output DataFrame
├── inter_parser.py            # def parse_inter_csv / parse_inter_ofx / parse_inter_receipt
├── sicredi_parser.py          # def parse_sicredi_csv / parse_sicredi_ofx / parse_sicredi_receipt
├── c6_parser.py               # def parse_c6_csv / parse_c6_ofx
├── nubank_parser.py           # def parse_nubank_csv / parse_nubank_ofx
├── xp_parser.py               # def parse_xp_csv (brokerage notes and dividends)
├── mercadopago_parser.py      # def parse_mercadopago_csv / receipts
├── pay99_parser.py            # def parse_99pay_csv / receipts
└── generic_parser.py          # Fallback with heuristics and universal OCR
```

### 3.3. Known Bank / Fintech Specifics

| Institution | Key Formats | Known Specifics |
| :--- | :--- | :--- |
| **Sicredi** | `.ofx`, `.csv`, Pix receipts | `;` CSV delimiter, ANSI/Windows-1252 encoding, descriptions prefixed with `PIX ENVIADO`, `PIX RECEBIDO`, `COMPRA CARTAO DEB`. |
| **Banco Inter** | `.ofx`, `.csv`, card statements | Separate checking account and investment statements; supports identifying dividends and account yields. |
| **C6 Bank** | `.csv`, statements | PDF/CSV statements with installment breakdown `(01/10)` and USD conversion for international purchases. |
| **Nubank** | `.csv`, `.ofx` | Standardized UTF-8 CSV with `date`, `category`, `title`, `amount` columns; positive values on card statements represent payments/refunds. |
| **XP Investimentos** | `.csv`, `.xlsx` | Digital account statement vs. custody statement and B3 brokerage notes. |
| **Mercado Pago** | `.csv`, app screenshots | Detailed CSV with service fees, payouts, and automatic balance yield. |
| **99 Pay** | `.csv`, balance receipts | Daily CDI yield bonuses and bill (boleto) payments. |

---

## 4. Implementation Status & Roadmap

### 4.1. Current Status (Completed ✅)
- [x] **Base Architecture**: Implemented `src/services/parsers/base_parser.py` and the `BaseBankParser` contract.
- [x] **Central Dispatcher**: Implemented `src/services/parsers/__init__.py` with `parse_bank_file()`, central registry, and safe fallback to `GenericBankParser`.
- [x] **UI with Visual Selector & Contextual Tips**: Added bank institution selector with dynamic tip boxes in `web/js/views/importar_gastos.js` and `src/api/routers/importar_gastos.py`.
- [x] **Consolidated Production Parsers**:
  - `SicrediParser` (`src/services/parsers/sicredi_parser.py`): `;` delimiter, latin-1/windows-1252 encoding, operational prefix sanitization (`PIX ENVIADO`, `COMPRA CARTAO DEB`), automatic normalization to Account = 'Sicredi'.
  - `NubankParser` (`src/services/parsers/nubank_parser.py`): Support for credit card statements (`date`, `category`, `title`, `amount`), sign inversion for payments/refunds, and Account = 'Nubank'.
  - `InterParser` (`src/services/parsers/inter_parser.py`): CSV and OFX statements mapped to Banco Inter.
  - `GenericBankParser` (`src/services/parsers/generic_parser.py`): Smart universal fallback using regex and AI.
- [x] **Structural Modules Ready (Skeleton for gradual evolution)**:
  - `C6BankParser` (`src/services/parsers/c6_parser.py`)
  - `XPParser` (`src/services/parsers/xp_parser.py`)
  - `MercadoPagoParser` (`src/services/parsers/mercadopago_parser.py`)
  - `Pay99Parser` (`src/services/parsers/pay99_parser.py`)
- [x] **Asynchronous Loading & Log Accordion (Workbench Pattern)**:
  - Implemented `src/services/async_tasks.py` for non-blocking background thread execution with log and elapsed-time tracking.
  - Implemented real-time SSE streaming in `src/api/routers/tasks.py` (`/api/tasks/stream`) with reactive `#async-tasks-banner` and toast notifications in `web/js/app.js`.
  - Sidebar Google Sheets sync and heavy historical return reconstruction (10 years / BCB) decoupled from initial startup, enabling 100% immediate and responsive access to Overview and all other tabs.

### 4.2. Next Steps for Gradual Evolution
1. **C6 Bank Installment Statements**:
   - Detailed parsing of text installments `(01/10)` and USD exchange rate conversion for international purchases.
2. **XP Dividends & Brokerage Statements**:
   - Smart routing of B3 brokerage notes and credited dividends directly into the `dividendos` table.
3. **Specialized Multimodal OCR Prompts (Gemini Vision)**:
   - Injection of bank-specific contextual instructions into the AI prompt based on the institution selected in the receipts tab.
