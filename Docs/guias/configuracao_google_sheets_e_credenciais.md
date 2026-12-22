🌐 **Language / Idioma:** **English** | [Português (PT-BR)](configuracao_google_sheets_e_credenciais.pt-BR.md)

# Credentials & Google Sheets Setup

> **Objective:** Instructions for creating a Google Cloud Platform Service Account and configuring the `.env` file.

---

## 1. How to Obtain the Service Account Key (`credentials.json`)

1. Open the [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select the application project.
3. Enable the following APIs:
   - **Google Sheets API**
   - **Google Drive API**
4. Navigate to **IAM & Admin** ➔ **Service Accounts**.
5. Create a new service account and generate a key in **JSON** format.
6. Rename the downloaded file to `credentials.json` and save it at:
   ```text
   data/credentials.json
   ```
7. **Important:** Open each Google Sheets spreadsheet to be synchronized and share it with the service account email address (with *Editor* permission).

---

## 2. Configuring `.env` and Fail-Closed Security

Copy the example template and restrict file permissions immediately:

```bash
cp .env.example .env
chmod 600 .env
chmod 600 data/credentials.json
```

Core parameters:
- `SPREADSHEET_BUDGET_ID_<YEAR>`: Spreadsheet ID for the corresponding year's budget.
- `SPREADSHEET_ORDERS_ID`: Spreadsheet ID containing the asset buy/sell order history.
- `GEMINI_API_KEY`: Google Gemini API key obtained from [Google AI Studio](https://aistudio.google.com/).
- `REQUIRE_AUTH`: Keep `true` (Fail-Closed default — mandatory in production).
- `DASHBOARD_AUTH_PASSWORD_HASH`: PBKDF2-HMAC-SHA256 hash of the dashboard password (generate via `python3 -c "from src.utils.security import hash_password_pbkdf2; print(hash_password_pbkdf2('YOUR_PASSWORD'))"`).
- `DASHBOARD_SESSION_SECRET`: Random HMAC secret (`python3 -c "import secrets; print(secrets.token_hex(32))"`).
- `ALLOWED_HOSTS`: Comma-separated list of authorized `Host` headers (e.g., `localhost,127.0.0.1`).
- `PORT`: Local FastAPI + PWA web interface port (default: `8502`, bound to `127.0.0.1`).
- `PLUGGY_CLIENT_ID` / `PLUGGY_CLIENT_SECRET`: Open Finance credentials (optional).
- `HOMELAB_HOST` / `HOMELAB_USER` / `HOMELAB_DEST_DIR`: Required when using remote deployment (`./00-iniciar.sh --deploy`).
