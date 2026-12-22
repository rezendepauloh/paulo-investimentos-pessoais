🌐 **Language / Idioma:** **English** | [Português (PT-BR)](seguranca_fail_closed_e_hardening.pt-BR.md)

# 🔒 Security Architecture (Fail-Closed & Hardening)

<!-- doc-ref: src/utils/security.py::hash_password_pbkdf2 -->
<!-- doc-ref: src/utils/security.py::redact_secrets -->
<!-- doc-ref: src/utils/logger.py::SecretRedactingFilter -->

> **Objective:** Document the defense layers, authentication, sanitization, and automated auditing implemented in `src/utils/security.py` and the FastAPI middleware/auth layer (`src/api/main.py` and `src/api/auth.py`).

---

## 1. Fail-Closed Principle

The application enforces a **Fail-Closed** posture by default: when `REQUIRE_AUTH=true`, the dashboard **blocks startup** (`st.stop()`) if mandatory credentials are not properly configured in the environment.

### Critical Variables (`.env` with `chmod 600`)
- `REQUIRE_AUTH`: Enables the authentication barrier (`true` recommended in production).
- `DASHBOARD_AUTH_PASSWORD_HASH`: PBKDF2 hash of the access password (generated via `hash_password_pbkdf2`).
- `DASHBOARD_SESSION_SECRET`: HMAC secret with at least 16 characters (recommended >= 32).
- `ALLOWED_HOSTS`: Whitelist of allowed Host Headers (default: `localhost,127.0.0.1`).
- `BIND_ADDRESS`: Docker container bind interface (default restricted to `127.0.0.1`).

---

## 2. Security Gate in FastAPI (`src/api/main.py` & `src/api/auth.py`)

Before serving any financial data, FastAPI executes the validation chain:

```mermaid
flowchart TD
    A["WebUI Request"] --> B{"Host Header in\nALLOWED_HOSTS?"}
    B -- No --> B1["403 Forbidden (st.stop)"]
    B -- Yes --> C{"validate_runtime_security_config()\nOK?"}
    C -- No --> C1["Fail-Closed Block (st.stop)"]
    C -- Yes --> D{"REQUIRE_AUTH=true?"}
    D -- No --> G["Allow Dashboard"]
    D -- Yes --> E{"Valid HMAC Token\n(session_state / cookie)?"}
    E -- Yes --> G
    E -- No --> F["Login Form\n(AuthService + Rate Limit)"]
```

- **Signed Session:** Expiring HMAC tokens persisted in `st.session_state` and synchronized in the `paulo_inv_session` cookie (`SameSite=Lax`).
- **Rate Limiting:** Brute-force protection with semantic responses `401` (invalid credentials) and `429` (too many attempts).

---

## 3. Sanitization Controls & Defense in Depth

Implemented in `src/utils/security.py` and `src/utils/logger.py`:

| Layer | Implemented Control |
| :--- | :--- |
| **SQL Injection** | Strict whitelists of SQL identifiers (tables and columns) before any dynamic query |
| **Tickers & Sheets** | Validation of allowed formats for asset tickers and Google Sheets Spreadsheet IDs |
| **XSS / HTML** | `sanitize_html` to neutralize unsafe markup before rendering |
| **Formula Injection** | `sanitize_spreadsheet_cell` to neutralize cells starting with `=`, `+`, `-`, `@` before exporting/writing to spreadsheets |
| **XXE / Zip-Bomb / DoS** | Size limits and hardened parsing for XML/OFX and compressed archives |
| **Log Leakage** | `redact_secrets` filter attached to the centralized rotating logger to mask tokens, passwords, and API keys |
| **Container Hardening** | Non-root user (`appuser`), `no-new-privileges:true`, `cap_drop: [ALL]`, and code volumes mounted read-only (`:ro`) |

---

## 4. Automated Auditing

Security compliance is continuously verified by the test suite:
- **`tests/unit/test_security.py`**: Validates PBKDF2, HMAC, rate limiting (`401`/`429`), whitelists, anti-XSS, anti-Formula Injection, anti-XXE, anti-Zip-Bomb, and secret redaction.
- **`tests/integration/test_security_audit.py`**: Runs secret scanning across tracked files (`git ls-files`), validates Fail-Closed behavior of operational scripts, and checks security file permissions.
