/**
 * View: 📈 Desempenho Histórico & Benchmarks (TWR)
 * Paridade funcional e visual com `src/tabs/desempenho.py` e `_render_sidebar_desempenho`.
 */

import { apiFetch } from "../api.js";
import { renderChart } from "../charts.js";
import { escapeHtml, formatPercent, renderMetricCard } from "../format.js";

const BENCHMARKS = [
  { key: "cdi", label: "CDI" },
  { key: "ipca", label: "IPCA (Inflação)" },
  { key: "ipca_6", label: "IPCA + 6%" },
  { key: "ibov", label: "Ibovespa" },
  { key: "sp500", label: "S&P 500" },
];

const perfState = {
  periodo: "all", // 'all' | '12m' | '6m' | '1m'
  activeBenchmarks: new Set(["cdi", "ipca", "ipca_6", "ibov", "sp500"]),
};

export async function renderDesempenhoView({ root, sidebar, showToast, updateModeBadge }) {
  root.innerHTML = `<div class="card"><p class="muted">⏳ Reconstruindo série histórica de rentabilidade diária (TWR) e benchmarks...</p></div>`;

  let data;
  try {
    data = await apiFetch(`/api/desempenho/series?periodo=${encodeURIComponent(perfState.periodo)}`);
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar Desempenho: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(data.effective_use_mock));
  const bcb = data.bcb_status || { cdi: "OK", ipca: "OK" };
  const hasBcbIssue = String(bcb.cdi || "").includes("TIMEOUT") || String(bcb.ipca || "").includes("TIMEOUT");
  const realRet = data.real_return || {};

  const benchChecksHtml = BENCHMARKS.map(
    (b) => `
    <label class="checkbox-item">
      <input type="checkbox" name="perf-bench" value="${b.key}" ${perfState.activeBenchmarks.has(b.key) ? "checked" : ""} />
      <span>${escapeHtml(b.label)}</span>
    </label>
  `
  ).join("");

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>📈 Desempenho</h3>
      <div class="form-group" style="margin-top: 10px;">
        <label for="perf-periodo">🗓️ Período de Análise</label>
        <select id="perf-periodo">
          <option value="all" ${perfState.periodo === "all" ? "selected" : ""}>Desde o início</option>
          <option value="12m" ${perfState.periodo === "12m" ? "selected" : ""}>Últimos 12 meses</option>
          <option value="6m" ${perfState.periodo === "6m" ? "selected" : ""}>Últimos 6 meses</option>
          <option value="1m" ${perfState.periodo === "1m" ? "selected" : ""}>Último mês</option>
        </select>
      </div>
      <div class="form-group">
        <label>📊 Benchmarks Visíveis</label>
        <div class="checkbox-list">${benchChecksHtml}</div>
      </div>
    </div>

    <div class="sidebar-section">
      <h3>🏦 API Banco Central (BCB)</h3>
      <p class="status-caption">
        ${hasBcbIssue ? "⚠️ Timeout detectado — usando taxa estimada." : "🟢 Séries do SGS/BCB sincronizadas."}
      </p>
      <button id="perf-refresh-bcb" type="button" class="btn ${hasBcbIssue ? "btn-primary" : ""} full-width" style="margin-top: 10px;">
        🔄 Atualizar CDI/IPCA (BCB)
      </button>
    </div>

    ${
      realRet.retorno_carteira !== undefined
        ? `<div class="sidebar-section">
            <h3>⚡ Resumo da Carteira</h3>
            <p class="status-caption">Rentabilidade no Período: <strong class="${realRet.retorno_carteira >= 0 ? "val-pos" : "val-neg"}">${escapeHtml(formatPercent(realRet.retorno_carteira, true))}</strong></p>
           </div>`
        : ""
    }
  `;

  const reload = () => renderDesempenhoView({ root, sidebar, showToast, updateModeBadge });

  sidebar.querySelector("#perf-periodo")?.addEventListener("change", (e) => {
    perfState.periodo = e.target.value;
    reload();
  });

  sidebar.querySelectorAll('input[name="perf-bench"]').forEach((cb) => {
    cb.addEventListener("change", () => {
      perfState.activeBenchmarks = new Set(
        Array.from(sidebar.querySelectorAll('input[name="perf-bench"]:checked')).map((i) => i.value)
      );
      renderDesempenhoContent(root, data);
    });
  });

  sidebar.querySelector("#perf-refresh-bcb")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/desempenho/refresh-bcb", { method: "POST" });
      showToast(res.message || "Atualização BCB iniciada!", "success");
    } catch (err) {
      showToast(`Erro ao atualizar BCB: ${err.message}`, "error");
    } finally {
      btn.disabled = false;
    }
  });

  renderDesempenhoContent(root, data);
}

function renderDesempenhoContent(root, data) {
  if (data.empty) {
    root.innerHTML = `<div class="alert alert-info">Sem ordens no histórico para calcular performance TWR.</div>`;
    return;
  }

  const visibleSeries = (data.series || []).filter(
    (s) => s.is_carteira || perfState.activeBenchmarks.has(s.key)
  );
  const visibleSummary = (data.summary || []).filter(
    (s) => s.is_carteira || perfState.activeBenchmarks.has(s.key)
  );
  const rr = data.real_return || {};

  const summaryRows = visibleSummary
    .map(
      (s) => `
      <tr>
        <td class="cell-card-title"><strong>${escapeHtml(s.label)}</strong></td>
        <td class="num-col ${s.return_pct >= 0 ? "val-pos" : "val-neg"}" data-label="Rentabilidade no Período">${escapeHtml(formatPercent(s.return_pct, true))}</td>
      </tr>
    `
    )
    .join("");

  root.innerHTML = `
    <div class="card">
      <h3>📈 Evolução da Rentabilidade Acumulada vs Benchmarks</h3>
      <p class="status-caption" style="margin-bottom: 12px;">
        Rentabilidade ponderada no tempo (TWR) comparada a CDI, IPCA, Ibovespa e S&amp;P 500 (base 0% no início da janela).
      </p>
      <div id="perf-chart" class="chart-box-tall"></div>
    </div>

    ${
      rr.ganho_real !== undefined
        ? `<div class="card">
            <h3>🎯 Diagnóstico de Poder de Compra &amp; Rentabilidade Real</h3>
            <p class="status-caption" style="margin-bottom: 14px;">Avaliação pela Equação de Fisher contra a inflação (IPCA) e custo de oportunidade (CDI).</p>
            <div class="grid-3">
              ${renderMetricCard({
                label: "Ganho Real da Carteira",
                value: formatPercent(rr.ganho_real, true),
                delta: "Acima da inflação (Fisher)",
                positive: rr.ganho_real >= 0,
              })}
              ${renderMetricCard({
                label: "Inflação Acumulada (IPCA)",
                value: formatPercent(rr.ipca_acumulado, true),
                delta: "Índice oficial SGS/BCB",
                positive: true,
              })}
              ${renderMetricCard({
                label: "Percentual do CDI",
                value: rr.pct_cdi !== null && rr.pct_cdi !== undefined ? `${String(rr.pct_cdi).replace(".", ",")}% CDI` : "—",
                delta: "Comparativo pós-fixado",
                positive: (rr.pct_cdi || 0) >= 100,
              })}
            </div>
           </div>`
        : ""
    }

    <div class="card">
      <h3>📋 Resumo Acumulado no Período Selecionado</h3>
      <div class="data-table-wrap has-cards">
        <table class="mural-table responsive-cards">
          <thead>
            <tr>
              <th>Benchmark / Portfólio</th>
              <th class="num-col">Rentabilidade no Período (%)</th>
            </tr>
          </thead>
          <tbody>${summaryRows}</tbody>
        </table>
      </div>
    </div>
  `;

  const traces = visibleSeries.map((s) => ({
    type: "scatter",
    mode: "lines",
    name: s.label,
    x: data.dates,
    y: s.values,
    line: { color: s.color, width: s.width },
    hovertemplate: `<b>${s.label}</b>: %{y:.2f}%<extra></extra>`,
  }));

  renderChart(root.querySelector("#perf-chart"), traces, {
    hovermode: "x unified",
    legend: { orientation: "h", y: 1.12 },
    xaxis: { title: "Data" },
    yaxis: { title: "Ganho / Perda (%)", ticksuffix: "%" },
  });
}
