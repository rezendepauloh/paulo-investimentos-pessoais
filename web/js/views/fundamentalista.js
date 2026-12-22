/**
 * View: 🔍 Análise Fundamentalista & Demonstrativos
 * Paridade funcional e visual com `src/tabs/fundamentalista.py` (Ações BR/EUA e FIIs).
 */

import { apiFetch } from "../api.js";
import { renderChart } from "../charts.js";
import { escapeHtml, formatBRL, formatUSD, renderMetricCard } from "../format.js";
import { renderDataGrid } from "../grid.js";

const SUBTABS = [
  { id: "analise", label: "📊 Análise Contábil & Diagnóstico" },
  { id: "balanco", label: "Balanço Patrimonial" },
  { id: "dre", label: "DRE (Resultado)" },
  { id: "fluxo", label: "Fluxo de Caixa" },
];

const RATIO_GROUPS = [
  {
    id: "liq",
    title: "💧 Liquidez",
    metrics: [
      { key: "Liquidez Corrente", color: "#00E5FF" },
      { key: "Liquidez Seca", color: "#FFC107" },
      { key: "Liquidez Imediata", color: "#00E676" },
    ],
    isPct: false,
    yTitle: "Índice (x)",
  },
  {
    id: "endiv",
    title: "⚖️ Estrutura & Solvência",
    metrics: [
      { key: "Endividamento Geral (Passivo/Ativo)", color: "#FF5252" },
      { key: "Composição do Endividamento (CP/Total)", color: "#FFC107" },
    ],
    isPct: true,
    yTitle: "Percentual (%)",
  },
  {
    id: "rent",
    title: "💰 Rentabilidade & Margens",
    metrics: [
      { key: "Margem Bruta", color: "#00E5FF" },
      { key: "Margem Líquida", color: "#00E676" },
      { key: "ROE", color: "#E040FB" },
      { key: "ROIC", color: "#FFC107" },
    ],
    isPct: true,
    yTitle: "Percentual (%)",
  },
  {
    id: "caixa",
    title: "💵 Fluxo de Caixa (FCO / FCL)",
    metrics: [
      { key: "FCO (Fluxo de Caixa Operacional)", color: "#00E676" },
      { key: "FCL (Fluxo de Caixa Livre)", color: "#38BDF8" },
    ],
    isCurrency: true,
    yTitle: "Valor",
  },
];

const fundState = {
  ticker: "",
  periodo: "anual",
  subtab: "analise",
};

function fmtCurrency(val, moeda = "BRL") {
  if (val === null || val === undefined) return "—";
  return moeda === "USD" ? formatUSD(val) : formatBRL(val);
}

function fmtRatioValue(val, metricName, moeda) {
  if (val === null || val === undefined) return "—";
  const num = Number(val);
  if (!Number.isFinite(num)) return "—";
  if (
    metricName.includes("Margem") ||
    metricName.includes("ROE") ||
    metricName.includes("ROIC") ||
    metricName.includes("(Passivo/Ativo)") ||
    metricName.includes("(CP/Total)")
  ) {
    return `${(num * 100).toFixed(2).replace(".", ",")}%`;
  }
  if (metricName.includes("FCO") || metricName.includes("FCL")) {
    return fmtCurrency(num, moeda);
  }
  return `${num.toFixed(2).replace(".", ",")}x`;
}

export async function renderFundamentalistaView({ root, sidebar, showToast, updateModeBadge, subtab, onSubtabChange }) {
  if (subtab && SUBTABS.some((s) => s.id === subtab)) {
    fundState.subtab = subtab;
  }

  root.innerHTML = `<div class="card"><p class="muted">⏳ Carregando ativos elegíveis e demonstrativos contábeis...</p></div>`;

  let tickersResp;
  try {
    tickersResp = await apiFetch("/api/fundamentalista/tickers");
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao listar ativos: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(tickersResp.effective_use_mock));
  const tickers = tickersResp.tickers || [];
  if (!tickers.length) {
    sidebar.innerHTML = `<div class="sidebar-section"><h3>🔍 Fundamentalista</h3><p class="status-caption">Nenhum ativo elegível na carteira.</p></div>`;
    root.innerHTML = `<div class="alert alert-info">Nenhum ativo elegível para análise fundamentalista em carteira.</div>`;
    return;
  }

  if (!fundState.ticker || !tickers.some((t) => t.ticker === fundState.ticker)) {
    fundState.ticker = tickers[0].ticker;
  }

  const tickerOpts = tickers
    .map(
      (t) =>
        `<option value="${escapeHtml(t.ticker)}" ${t.ticker === fundState.ticker ? "selected" : ""}>${escapeHtml(t.ticker)} (${escapeHtml(t.tipo)})</option>`
    )
    .join("");

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>🔍 Análise Fundamentalista</h3>
      <div class="form-group" style="margin-top: 10px;">
        <label for="fund-ticker">📌 Ativo da Carteira</label>
        <select id="fund-ticker">${tickerOpts}</select>
      </div>
      <div class="form-group">
        <label for="fund-periodo">🗓️ Periodicidade</label>
        <select id="fund-periodo">
          <option value="anual" ${fundState.periodo === "anual" ? "selected" : ""}>Anual</option>
          <option value="trimestral" ${fundState.periodo === "trimestral" ? "selected" : ""}>Trimestral</option>
        </select>
      </div>
    </div>
    <div class="sidebar-section">
      <h3>🔄 Atualização Yahoo Finance</h3>
      <button id="fund-sync-btn" type="button" class="btn btn-primary full-width">
        📊 Sincronizar Demonstrativos
      </button>
    </div>
  `;

  const reload = () =>
    renderFundamentalistaView({ root, sidebar, showToast, updateModeBadge, subtab: fundState.subtab, onSubtabChange });

  sidebar.querySelector("#fund-ticker")?.addEventListener("change", (e) => {
    fundState.ticker = e.target.value;
    reload();
  });
  sidebar.querySelector("#fund-periodo")?.addEventListener("change", (e) => {
    fundState.periodo = e.target.value;
    reload();
  });
  sidebar.querySelector("#fund-sync-btn")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/tasks/sync-fundamentalista", { method: "POST" });
      showToast(
        res.started ? "Sincronização fundamentalista iniciada em segundo plano!" : "Sincronização já está em andamento.",
        "success"
      );
    } catch (err) {
      showToast(`Erro ao sincronizar demonstrativos: ${err.message}`, "error");
    } finally {
      btn.disabled = false;
    }
  });

  let asset;
  try {
    asset = await apiFetch(
      `/api/fundamentalista/asset/${encodeURIComponent(fundState.ticker)}?periodo=${encodeURIComponent(fundState.periodo)}`
    );
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar ativo ${escapeHtml(fundState.ticker)}: ${escapeHtml(err.message)}</div>`;
    return;
  }

  // Caso especial: FIIs
  if (asset.is_fii) {
    root.innerHTML = `
      <div class="card">
        <h3>🏢 Análise de FII: ${escapeHtml(asset.ticker)}</h3>
        <div class="alert alert-info">
          FIIs (Fundos Imobiliários) não possuem demonstrativos contábeis corporativos convencionais (DRE/Balanço). A análise foca nos proventos recebidos e na posição em carteira.
        </div>
        <div class="grid-2" style="margin-bottom: 16px;">
          ${renderMetricCard({
            label: "Total de Proventos Recebidos",
            value: formatBRL(asset.total_proventos),
            positive: true,
          })}
          ${renderMetricCard({
            label: "Quantidade Atual em Custódia",
            value: String(Math.round(Number(asset.quantidade || 0))),
            positive: true,
          })}
        </div>
        <h4>🪙 Histórico de Proventos Recebidos</h4>
        <div id="fund-fii-grid"></div>
      </div>
    `;
    renderDataGrid(
      root.querySelector("#fund-fii-grid"),
      [
        { title: "Data de Recebimento", field: "Recebido em", width: 180 },
        { title: "Valor Pago", field: "Valor", hozAlign: "right", formatter: (c) => formatBRL(c.getValue()) },
      ],
      asset.proventos_history || []
    );
    return;
  }

  // Ações / Stocks
  const subtabsHtml = SUBTABS.map(
    (s) =>
      `<button type="button" class="subtab-btn ${fundState.subtab === s.id ? "active" : ""}" data-subtab="${s.id}" role="tab">${s.label}</button>`
  ).join("");

  root.innerHTML = `
    <div class="subtabs" role="tablist">${subtabsHtml}</div>
    <div id="fund-sub-root"></div>
  `;

  root.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      fundState.subtab = btn.dataset.subtab;
      if (typeof onSubtabChange === "function") onSubtabChange(fundState.subtab);
      reload();
    });
  });

  const subRoot = root.querySelector("#fund-sub-root");

  if (!asset.has_data) {
    subRoot.innerHTML = `
      <div class="alert alert-warning">
        ⚠️ Nenhum dado contábil local encontrado no SQLite para <strong>${escapeHtml(asset.ticker)}</strong> (${escapeHtml(asset.periodo)}).
        Clique em <strong>📊 Sincronizar Demonstrativos</strong> na barra lateral para baixar via Yahoo Finance.
      </div>
    `;
    return;
  }

  if (fundState.subtab === "analise") {
    const diagHtml = (asset.diagnostics || [])
      .map(
        (d) => `
        <div class="diag-card">
          <div class="diag-card-title">${escapeHtml(d.icone || "")} ${escapeHtml(d.titulo || "")}</div>
          <div class="diag-card-value">${escapeHtml(d.valor || "")}</div>
          <div class="diag-card-msg">${escapeHtml(d.mensagem || "")}</div>
        </div>
      `
      )
      .join("");

    const periods = asset.ratios?.periods || [];
    const metrics = asset.ratios?.metrics || {};
    const chartPeriods = [...periods].reverse();

    const groupsHtml = RATIO_GROUPS.map((g) => {
      const present = g.metrics.filter((m) => m.key in metrics);
      if (!present.length) return "";
      const headerCols = periods.map((p) => `<th class="num-col">${escapeHtml(p)}</th>`).join("");
      const bodyRows = present
        .map((m) => {
          const cells = (metrics[m.key] || [])
            .map((v) => `<td class="num-col">${escapeHtml(fmtRatioValue(v, m.key, asset.moeda))}</td>`)
            .join("");
          return `<tr><td><strong>${escapeHtml(m.key)}</strong></td>${cells}</tr>`;
        })
        .join("");
      return `
        <div class="card">
          <h3>${g.title}</h3>
          <div class="data-table-wrap" style="margin-bottom: 14px;">
            <table class="mural-table">
              <thead><tr><th>Indicador</th>${headerCols}</tr></thead>
              <tbody>${bodyRows}</tbody>
            </table>
          </div>
          <div id="fund-chart-${g.id}" class="chart-box"></div>
        </div>
      `;
    }).join("");

    subRoot.innerHTML = `
      <div class="card">
        <h3>🎯 Diagnóstico Contábil &amp; Tomada de Decisão: ${escapeHtml(asset.ticker)}</h3>
        <p class="status-caption" style="margin-bottom: 14px;">Periodicidade: <strong>${escapeHtml(asset.periodo)}</strong> | Moeda: <strong>${escapeHtml(asset.moeda)}</strong></p>
        <div class="grid-3">${diagHtml || `<p class="muted">Sem pareceres calculados.</p>`}</div>
      </div>
      ${groupsHtml}
    `;

    RATIO_GROUPS.forEach((g) => {
      const el = subRoot.querySelector(`#fund-chart-${g.id}`);
      if (!el) return;
      const present = g.metrics.filter((m) => m.key in metrics);
      const traces = present.map((m) => {
        const rawVals = [...(metrics[m.key] || [])].reverse();
        const yVals = rawVals.map((v) => (v === null || v === undefined ? null : g.isPct ? Number(v) * 100 : Number(v)));
        return {
          type: g.isCurrency ? "bar" : "scatter",
          mode: "lines+markers",
          name: m.key,
          x: chartPeriods,
          y: yVals,
          line: { color: m.color, width: 3 },
          marker: { color: m.color, size: 7 },
        };
      });
      renderChart(el, traces, {
        hovermode: "x unified",
        legend: { orientation: "h", y: 1.14 },
        yaxis: { title: g.yTitle, ticksuffix: g.isPct ? "%" : "" },
      });
    });
  } else {
    const stmt = asset.statements?.[fundState.subtab] || { periods: [], rows: [] };
    const subTitle = SUBTABS.find((s) => s.id === fundState.subtab)?.label || fundState.subtab;
    subRoot.innerHTML = `
      <div class="card">
        <h3>${escapeHtml(subTitle)} — ${escapeHtml(asset.ticker)} (${escapeHtml(asset.moeda)})</h3>
        <div id="fund-stmt-grid"></div>
      </div>
    `;
    const cols = [
      { title: "Conta Contábil", field: "conta", minWidth: 240 },
      ...(stmt.periods || []).map((p) => ({
        title: p,
        field: p,
        hozAlign: "right",
        formatter: (cell) => fmtCurrency(cell.getValue(), asset.moeda),
      })),
    ];
    renderDataGrid(subRoot.querySelector("#fund-stmt-grid"), cols, stmt.rows || [], { paginationSize: 30 });
  }
}
