🌐 **Language / Idioma:** **English** | [Português (PT-BR)](scripts_manutencao_e_splits.pt-BR.md)

# Maintenance, Diagnostics & Stock Split Scripts

> **Objective:** Document the purpose and usage of utility scripts located in the `scripts/` directory.

---

## 1. Stock Split Reconciliation (`scripts/auto_ajustar_splits.py`)

Adjusts the order history to reflect official B3 stock splits and reverse splits:

```bash
docker compose exec paulo-investimentos-app python scripts/auto_ajustar_splits.py
```

The script:
- Queries corporate split and reverse-split events from `yfinance`.
- Adjusts historical share quantity and average cost for each asset.
- Generates an audit report detailing all changes.

---

## 2. Integrity Diagnostics (`scripts/diagnostico.py`)

Validates connection health and database consistency:

```bash
docker compose exec paulo-investimentos-app python scripts/diagnostico.py
```

Checks:
- API connectivity and permissions for Google Sheets spreadsheets.
- Integrity of the local SQLite database (`data/investimentos.db`).
- Availability of the Gemini API and Yahoo Finance.
- Presence and formatting of variables in `.env`.
