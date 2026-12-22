🌐 **Language / Idioma:** **English** | [Português (PT-BR)](backlog_e_historico_de_issues.pt-BR.md)

# Backlog & Delivery History

> **Objective:** Record of the lifecycle, completed deliveries, and architectural roadmap of Paulo Investimentos Pessoais.

---

## 📌 Roadmap & Upcoming Deliveries

- [ ] **Automated Dynamic Allocation:** Markowitz Efficient Frontier algorithm with user-configured constraints integration.
- [ ] **Monthly PDF Report Export:** Automated generation of monthly wealth closing reports with rendered Plotly charts.
- [ ] **Additional Open Finance Integration:** Continuous connection for D-0 checking account balance synchronization via Webhook.

---

## ✅ Recently Delivered Milestones

### Architectural & Documentation Consolidation (November/2026)
- Unified centralization of guidelines for autonomous coding agents in `AGENTS.md`.
- Migration of legacy rules and context files (`.antigravityrules`, `.antigravity-context.md`, `.antigravityignore`).
- Creation of the unified documentation hub in `Docs/` with architecture dossiers, guides, and test manuals.
- Refactoring of `README.md` with official badges and deep navigation.

### Dedicated Per-Institution Ingestion (October/2026)
- Creation of the `src/services/parsers/` package with a per-bank Strategy/Dispatcher architecture.
- Dedicated parsers for Sicredi, Inter, C6 Bank, Nubank, 99 Pay, Mercado Pago, B3, and store cards (Vuon/Renner).
- Multimodal receipt ingestion via Gemini Vision with structured extraction (Pydantic).
- Real-time duplicate entry detection and prevention via SHA-256 hashing in the interactive **Tabulator** grid.

### Performance Engine & Benchmarks
- Share-based historical returns (**TWR**).
- Real-time quote integration via `yfinance`.
- Automated comparison against official benchmarks (**CDI, IPCA, Ibovespa, and S&P 500**).
- Automatic reconciliation of stock splits (*splits*).
