🌐 **Language / Idioma:** **English** | [Português (PT-BR)](pipeline_ingestao_parsers_dedicados.pt-BR.md)

# Ingestion Pipeline & Dedicated Per-Institution Parsers

<!-- doc-ref: src/services/ingestion_parser.py::parse_csv -->
<!-- doc-ref: src/services/deduplication.py::identify_duplicates -->
<!-- doc-ref: src/services/parsers/base_parser.py::BaseBankParser -->

> **Objective:** Document the architecture of bank parsers (`src/services/parsers/`), multimodal ingestion via Gemini Vision, and duplicate prevention.

---

## 1. Per-Bank Strategy / Dispatcher Pattern

To handle different sign conventions (+/-), column naming schemes, and tags in bank files, ingestion adopts the Strategy pattern:

```mermaid
flowchart TD
    Arquivo["File Upload (.OFX / .CSV / Image)"] --> Dispatcher["Central Dispatcher (parsers/__init__.py)"]
    Dispatcher -->|Sicredi| P_Sicredi["sicredi_parser.py"]
    Dispatcher -->|Inter| P_Inter["inter_parser.py"]
    Dispatcher -->|C6 Bank| P_C6["c6_parser.py"]
    Dispatcher -->|Nubank| P_Nubank["nubank_parser.py"]
    Dispatcher -->|99Pay| P_99["pay99_parser.py"]
    Dispatcher -->|Mercado Pago| P_MP["mercadopago_parser.py"]
    Dispatcher -->|XP / B3| P_B3["b3_parser.py / xp_parser.py"]
    Dispatcher -->|Store Cards (Vuon/Renner)| P_Cards["store_cards_parser.py / vuon_parser.py"]
    Dispatcher -->|Receipt Image| OCR["Gemini Vision Multimodal OCR"]
    Dispatcher -->|Unknown| Generic["generic_parser.py (Heuristics)"]

    P_Sicredi & P_Inter & P_C6 & P_Nubank & P_99 & P_MP & P_B3 & P_Cards & OCR & Generic --> Normalizador["Standardized DataFrame<br/>(Date, Description, Amount, Category, Account, Hash)"]
```

---

## 2. Duplicate Prevention (SHA-256 Deduplication)

To avoid repeated entries when importing statements with overlapping date ranges:
- The `src/services/deduplication.py` module computes a hash signature based on `(data, valor_normalizado, descricao_sanitizada, conta_origem)`.
- The interactive editor (`st.data_editor`) visually highlights transactions already present in SQLite/Google Sheets, allowing the user to uncheck or confirm inclusion.
