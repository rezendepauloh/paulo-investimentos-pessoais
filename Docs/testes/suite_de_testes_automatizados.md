🌐 **Language / Idioma:** **English** | [Português (PT-BR)](suite_de_testes_automatizados.pt-BR.md)

# Automated Test Suite & Integrity

> **Objective:** Instructions and best practices for running the Paulo Investimentos Pessoais test suite.

---

## 1. Suite Overview

The test suite covers financial business rules, return calculations, hash-based deduplication, SQLite connections, and dedicated bank parsers:

- **Infrastructure & Runners (`tests/`):**
  - `run_all.py`: Unified runner with `ColoredTestRunner` for discovering and executing unit and integration suites.
  - `conftest.py`: Shared Pytest fixtures and mocks.
  - `test_helpers.py`: Environment initialization helpers and test data injection.
- **Unit Tests (`tests/unit/`):**
  - `test_formatting.py`: Currency formatting (BRL/USD), numbers, and privacy masking.
  - `test_logger.py`: Rotating logger, automatic secret redaction (`SecretRedactingFilter`), Unicode protection (`SafeStreamWrapper`), and `APP_LOG_DIR`.
  - `test_deduplication.py`: SHA-256 signature generation and duplicate detection.
  - `test_analytics.py`: TWR formulas, average cost, and return calculations (with offline quote mocks).
  - `test_bank_parsers.py`: Bank parsers (Inter, Sicredi, C6, Nubank, 99Pay, Vuon, etc.).
  - `test_ingestion_parser.py`: OFX/CSV statement ingestion dispatcher and entry normalization.
  - `test_credit_card_projection.py`: `X/Y` installment extraction, future bill projection, and solvency indicators.
  - `test_monthly_ledger.py`: Monthly Household Financial Board consolidation, line-by-line running balance, and month-over-month comparison.
  - `test_db_manager.py`: SQLite schema creation, indexes, and queries.
  - `test_portfolio_health.py`: Portfolio health diagnostics.
  - `test_fundamental_analysis.py`: Fundamental indicators validation.
  - `test_async_tasks.py`: Background async task lifecycle, duplicate guard, and error capture.
  - `test_cache.py`: Thread-safe TTL/resource caching, DataFrame key hashing, copy isolation, and zero-Streamlit guardrail for `src/services/`.
  - `test_data_loader.py`: Monetary sanitization (`clean_currency`), Native Table detection, and anti-Formula Injection protection.
  - `test_ai_allocator.py`: Gemini initialization and allocation recommendation generation with mocks.
  - `test_pluggy_service.py`: Fail-Closed authentication, JWT caching, and Open Finance transaction normalization with mocks.
  - `test_security.py`: Fail-Closed auth, PBKDF2, HMAC tokens, rate limiting (`401`/`429`), SQL/Ticker/Spreadsheet ID whitelists, anti-XSS, anti-Formula Injection, anti-XXE, anti-Zip-Bomb, and secret redaction.
  - `test_recurring_forecast.py`: Recurring income and expense forecasting.
  - `test_versioning.py`: SemVer format validation in `VERSION`, manifest synchronization, and version bump enforcement on functional changes.
- **Integration Tests (`tests/integration/`):**
  - `test_api_phase1.py`: FastAPI REST/SSE layer, Fail-Closed auth (`401`/`503`), Host Header rejection (`403`), Double-Submit CSRF protection, strict self-hosted CSP, Configurações endpoints, and zero-CDN PWA shell assets.
  - `test_api_phase2.py`: Phase 2 FastAPI endpoints (`visao_geral`, `mural_financeiro`, `cartao_credito`, `extratos`), auth enforcement, and offline JS view delivery.
  - `test_api_phase3.py`: Phase 3 FastAPI endpoints (`desempenho`, `fundamentalista`, `consultoria_ia`), geometric TWR rebasing, ticker whitelist validation, CSRF protection, and offline JS view delivery.
  - `test_api_phase4.py`: Phase 4 FastAPI endpoints (`importar_gastos` multipart CSV/receipt upload, SHA-256 dedup & commit; `editor_planilhas` whitelist, read, CSRF-protected bidirectional save) and offline JS view delivery.
  - `test_data_flow.py`: End-to-end reading, sanitization, and synchronization flow.
  - `test_security_audit.py`: Continuous secret scanning across `git ls-files`, Fail-Closed script validation (`00-iniciar.sh`, `remover_linha_eztc.py`), infrastructure hardening checks, and file permission checks (`.env` `chmod 600`).
  - `test_docs_governance.py`: Automated **Docs as Code** barrier — validates bilingual parity (`scripts/check-docs-i18n.sh`), indexing of `Docs/` in `Docs/README.md`, `Docs/README.pt-BR.md`, `README.md`, and `README.pt-BR.md`, module/script/test coverage in primary docs, relative Markdown link integrity in both languages, `# H1` heading presence in every `.md` and `.pt-BR.md` in `Docs/`, and sync between environment variables read in code and `.env.example`.

---

## 2. How to Run the Tests

Since `tests/` is excluded from the production image via `.dockerignore`, run via the launcher or by mounting test volumes read-only:

### Via Official Launcher (Recommended):

```bash
./00-iniciar.sh --test
```

### Via Docker Compose Run or Pytest:

```bash
docker compose run --rm -v "$(pwd)/tests:/app/tests:ro" -v "$(pwd)/scripts:/app/scripts:ro" app python tests/run_all.py

# Specific test via pytest:
docker compose run --rm -v "$(pwd)/tests:/app/tests:ro" app pytest tests/unit/test_security.py tests/integration/test_security_audit.py -v
```

---

## 3. Acceptance Criteria for New Features

As established in [AGENTS.md](../../AGENTS.md):
- **100% pass rate** on the test suite before any commit or deploy (0 failures, 0 errors).
