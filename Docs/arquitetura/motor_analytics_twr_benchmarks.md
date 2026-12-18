🌐 **Language / Idioma:** **English** | [Português (PT-BR)](motor_analytics_twr_benchmarks.pt-BR.md)

# Analytics Engine: TWR, Benchmarks, and Holdings

<!-- doc-ref: src/services/analytics.py::calculate_portfolio_holdings -->
<!-- doc-ref: src/services/analytics.py::normalize_ticker -->

> **Objective:** Document the formulas, financial libraries, and wealth performance calculation methodologies implemented in `src/services/analytics.py`.

---

## 1. Time-Weighted Rate of Return (TWR)

To evaluate true portfolio performance without distortions caused by large capital inflows or withdrawals, the system uses the **TWR (Share-Based Return)** methodology:

$$R_{TWR} = \prod_{t=1}^{n} (1 + R_t) - 1$$

Where:
- $R_t = \frac{V_t - (V_{t-1} + C_t)}{V_{t-1} + C_t}$
- $V_t$: Portfolio value at the close of day $t$.
- $C_t$: Net cash flow (contributions minus withdrawals) on day $t$.

This ensures that returns strictly reflect asset allocation decisions and market movements.

---

## 2. Official Splits & Reverse Splits Adjustment

The engine reconciles stock and REIT (FII) splits and reverse splits:
- Historical quotes are adjusted via `yfinance`.
- The helper script `scripts/auto_ajustar_splits.py` validates and reconciles held share quantities to prevent distortions in average cost and cumulative return.

---

## 3. Market Benchmarks Integration

The dashboard compares the portfolio equity curve against 4 official references:
1. **Cumulative CDI:** Fetched via the Central Bank of Brazil API (SGS - Time Series Management System).
2. **IPCA & IPCA + 6% p.a.:** Official inflation index for measuring real capital gains.
3. **Ibovespa (`^BVSP`):** Main Brazilian equities index.
4. **S&P 500 (`^GSPC`):** Primary global and US equities benchmark.
