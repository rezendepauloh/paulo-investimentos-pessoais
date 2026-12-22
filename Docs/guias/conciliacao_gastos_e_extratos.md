🌐 **Language / Idioma:** **English** | [Português (PT-BR)](conciliacao_gastos_e_extratos.pt-BR.md)

# Expense Reconciliation & Ingestion Guide

> **Objective:** Operational instructions for importing bank statements, reconciling credit card bills, and processing receipts in the FastAPI + VanillaJS PWA interface.

---

## 1. Accessing the Import Tab

Navigate directly in your browser to:
```text
http://localhost:8502/?tab=importar_gastos
```

The tab is divided into three submenus:
1. **📸 Receipts (Gemini Vision OCR):** Upload screenshots and photos of Pix receipts, bills (boletos), or payment slips. Gemini Vision extracts date, amount, payee, and suggests a category.
2. **📁 Statement Files (.OFX / .CSV):** Upload structured bank files.
3. **🌐 Open Finance (Pluggy):** Direct synchronization of bank transactions.

---

## 2. Bank Statement Import Flow

1. Select the **Financial Institution** (e.g., *Sicredi, Inter, C6, Nubank, 99 Pay, Store Cards*).
2. Upload the `.ofx` or `.csv` file.
3. The dedicated parser normalizes signs and column names, displaying the table in the interactive **Tabulator** grid (100% offline).
4. **Duplicate Check:** Transactions already present in the local database or spreadsheet are automatically flagged to prevent duplicate entries.
5. Review categories and accounts, then click **Confirm and Save Entries**.
