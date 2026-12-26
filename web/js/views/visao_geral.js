/**
 * View: 📊 Visão Geral do Patrimônio & Orçamento
 * Paridade funcional e visual com `src/tabs/visao_geral.py` e `_render_sidebar_visao_geral`.
 */

import { apiFetch } from "../api.js";
import { renderChart } from "../charts.js";
import { escapeHtml, formatBRL, formatPercent, renderMetricCard } from "../format.js";

const viewState = {
  privacy: false,
  mesAno: "auto",
  essencial: "all",
  selectedClasses: null,
  alocacaoMode: "sunburst", // 'sunburst' | 'pies'
  despesasMode: "sunburst", // 'sunburst' | 'pies'
  custoVidaMode: "sunburst", // 'sunburst' | 'pies'
};

function fmtMoney(val) {
  return viewState.privacy ? "R$ ••••••" : formatBRL(val);
}

function fmtPct(val, showSign = false) {
  return viewState.privacy ? "•••%" : formatPercent(val, showSign);
}

function buildSunburstFromPaths(rows, pathKeys, valueKey) {
  const nodeValues = new Map();
  const nodeParents = new Map();
  const nodeLabels = new Map();

  for (const row of rows) {
    const val = Number(row[valueKey] || 0);
    if (val <= 0) continue;
    let parentId = "";
    for (let i = 0; i < pathKeys.length; i++) {
      const label = String(row[pathKeys[i]] || "Outros").trim() || "Outros";
      const id = parentId ? `${parentId} / ${label}` : label;
      nodeValues.set(id, (nodeValues.get(id) || 0) + val);
      nodeParents.set(id, parentId);
      nodeLabels.set(id, label);
      parentId = id;
    }
  }

  const ids = Array.from(nodeValues.keys());
  return {
    type: "sunburst",
    ids,
    labels: ids.map((id) => nodeLabels.get(id)),
    parents: ids.map((id) => nodeParents.get(id)),
    values: ids.map((id) => Number(nodeValues.get(id).toFixed(2))),
    branchvalues: "total",
    textinfo: "label+percent parent",
    hovertemplate: viewState.privacy
      ? "<b>%{label}</b><br>Proporção (Pai): %{percentParent:.1%}<br>Proporção (Total): %{percentRoot:.1%}<extra></extra>"
      : "<b>%{label}</b><br>Valor: R$ %{value:,.2f}<br>Proporção (Pai): %{percentParent:.1%}<br>Proporção (Total): %{percentRoot:.1%}<extra></extra>",
  };
}

function renderPie(el, items, title) {
  if (!el) return;
  if (!items || !items.length) {
    el.innerHTML = `<p class="muted" style="padding:20px;">Sem dados disponíveis para ${escapeHtml(title)}.</p>`;
    return;
  }
  renderChart(
    el,
    [
      {
        type: "pie",
        labels: items.map((i) => i.label),
        values: items.map((i) => i.value),
        hole: 0.45,
        textinfo: "percent",
        hovertemplate: viewState.privacy
          ? "<b>%{label}</b><br>%{percent}<extra></extra>"
          : "<b>%{label}</b><br>R$ %{value:,.2f} (%{percent})<extra></extra>",
      },
    ],
    {
      title: { text: title, font: { size: 15 } },
      margin: { t: 44, b: 16, l: 12, r: 12 },
      legend: { orientation: "h", y: -0.15 },
    }
  );
}

export async function renderVisaoGeralView({ root, sidebar, showToast, updateModeBadge }) {
  root.innerHTML = `<div class="card"><p class="muted">⏳ Carregando patrimônio, alocação e fluxo de caixa...</p></div>`;

  const params = new URLSearchParams();
  params.set("mes_ano", viewState.mesAno || "auto");
  params.set("essencial", viewState.essencial || "all");
  if (Array.isArray(viewState.selectedClasses) && viewState.selectedClasses.length > 0) {
    params.set("classes", viewState.selectedClasses.join(","));
  }

  let data;
  try {
    data = await apiFetch(`/api/visao-geral/summary?${params.toString()}`);
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar Visão Geral: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(data.effective_use_mock));
  const filters = data.filters || {};
  const availableClasses = filters.available_classes || [];
  const activeClasses = filters.selected_classes || availableClasses;
  const k = data.kpis || {};

  // --------------------------------------------------------------------------
  // SIDEBAR CONTEXTUAL (idêntica a _render_sidebar_visao_geral)
  // --------------------------------------------------------------------------
  const monthOptionsHtml = [
    `<option value="auto" ${viewState.mesAno === "auto" ? "selected" : ""}>Mais Recente (Automático)</option>`,
    ...(filters.available_months || []).map(
      (m) => `<option value="${escapeHtml(m)}" ${viewState.mesAno === m ? "selected" : ""}>${escapeHtml(m)}</option>`
    ),
  ].join("");

  const classesHtml = availableClasses
    .map(
      (cls) => `
      <label class="checkbox-item">
        <input type="checkbox" name="vg-class" value="${escapeHtml(cls)}" ${activeClasses.includes(cls) ? "checked" : ""} />
        <span>${escapeHtml(cls)}</span>
      </label>
    `
    )
    .join("");

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>📊 Visão Geral</h3>
      <label class="checkbox-item" style="margin-top: 8px;">
        <input id="vg-privacy-toggle" type="checkbox" ${viewState.privacy ? "checked" : ""} />
        <span>👁️ Modo Privacidade</span>
      </label>
    </div>

    <div class="sidebar-section">
      <h3>🎛️ Filtros da Página</h3>
      <div class="form-group">
        <label for="vg-month-select">🗓️ Competência (Mês/Ano)</label>
        <select id="vg-month-select">${monthOptionsHtml}</select>
      </div>
      <div class="form-group">
        <label for="vg-ess-select">🏷️ Essencialidade de Gastos</label>
        <select id="vg-ess-select">
          <option value="all" ${viewState.essencial === "all" ? "selected" : ""}>Todos os Gastos</option>
          <option value="essencial" ${viewState.essencial === "essencial" ? "selected" : ""}>Apenas Essenciais</option>
          <option value="nao_essencial" ${viewState.essencial === "nao_essencial" ? "selected" : ""}>Apenas Não Essenciais</option>
        </select>
      </div>
      ${
        availableClasses.length
          ? `<div class="form-group">
              <label>📈 Classes de Ativos</label>
              <div class="checkbox-list">${classesHtml}</div>
             </div>`
          : ""
      }
    </div>

    <div class="sidebar-section">
      <h3>💼 Resumo da Carteira</h3>
      <p class="status-caption">Patrimônio Filtrado: <strong>${escapeHtml(fmtMoney(k.patrimonio_atual))}</strong></p>
      <p class="status-caption">Lucro / Prejuízo: <strong class="${(k.lucro_prejuizo || 0) >= 0 ? "val-pos" : "val-neg"}">${escapeHtml(fmtMoney(k.lucro_prejuizo))} (${escapeHtml(fmtPct(k.retorno_pct, true))})</strong></p>
      <p class="status-caption">Ativos em Exibição: <strong>${escapeHtml(k.ativos_count ?? 0)}</strong></p>
    </div>

    <div class="sidebar-section">
      <h3>🔄 Sincronização Rápida</h3>
      <p class="status-caption">🕒 Última sinc: <strong>${escapeHtml(data.last_sync || "Nunca")}</strong></p>
      <button id="vg-sync-btn" type="button" class="btn btn-primary full-width" style="margin-top: 10px;">
        🔄 Sincronizar Sheets
      </button>
    </div>
  `;

  // Eventos da Sidebar
  sidebar.querySelector("#vg-privacy-toggle")?.addEventListener("change", (ev) => {
    viewState.privacy = ev.target.checked;
    renderVisaoGeralView({ root, sidebar, showToast, updateModeBadge });
  });
  sidebar.querySelector("#vg-month-select")?.addEventListener("change", (ev) => {
    viewState.mesAno = ev.target.value;
    renderVisaoGeralView({ root, sidebar, showToast, updateModeBadge });
  });
  sidebar.querySelector("#vg-ess-select")?.addEventListener("change", (ev) => {
    viewState.essencial = ev.target.value;
    renderVisaoGeralView({ root, sidebar, showToast, updateModeBadge });
  });
  sidebar.querySelectorAll('input[name="vg-class"]').forEach((cb) => {
    cb.addEventListener("change", () => {
      const checked = Array.from(sidebar.querySelectorAll('input[name="vg-class"]:checked')).map((i) => i.value);
      viewState.selectedClasses = checked.length ? checked : availableClasses;
      renderVisaoGeralView({ root, sidebar, showToast, updateModeBadge });
    });
  });
  sidebar.querySelector("#vg-sync-btn")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/tasks/sync-sheets", { method: "POST" });
      if (res?.snapshot && typeof window.__updateTasksBanner === "function") {
        window.__updateTasksBanner(res.snapshot);
      }
      showToast(
        res.started ? "Sincronização do Google Sheets iniciada em segundo plano!" : "Sincronização já está em andamento.",
        "success"
      );
    } catch (err) {
      showToast(`Erro ao sincronizar: ${err.message}`, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // --------------------------------------------------------------------------
  // CONTEÚDO PRINCIPAL
  // --------------------------------------------------------------------------
  const profitPos = (k.lucro_prejuizo || 0) >= 0;
  const savingPos = (k.poupanca_mes || 0) >= 0;
  const diagCardsHtml = (data.health_diagnostics || [])
    .map((d) => {
      const rawVal = String(d.valor ?? "");
      const displayVal =
        viewState.privacy && (rawVal.includes("R$") || rawVal.includes("meses")) ? "••••••" : rawVal;
      return `
        <div class="diag-card">
          <div class="diag-card-title">${escapeHtml(d.icone || "")} ${escapeHtml(d.titulo || "")}</div>
          <div class="diag-card-value">${escapeHtml(displayVal)}</div>
          <div class="diag-card-msg">${escapeHtml(d.mensagem || "")}</div>
        </div>
      `;
    })
    .join("");

  root.innerHTML = `
    ${
      data.fallback_triggered
        ? `<div class="alert alert-info">ℹ️ Planilhas reais não configuradas ou vazias — exibindo <strong>Modo Demonstração</strong> como fallback.</div>`
        : ""
    }

    <!-- 4 Cards de Métricas Premium -->
    <div class="grid-4" style="margin-bottom: 18px;">
      ${renderMetricCard({
        label: "Patrimônio Atual",
        value: fmtMoney(k.patrimonio_atual),
        delta: "Posição em Tempo Real",
        positive: true,
      })}
      ${renderMetricCard({
        label: "Capital Investido",
        value: fmtMoney(k.capital_investido),
        delta: "Aportes Acumulados",
        positive: true,
      })}
      ${renderMetricCard({
        label: "Lucro/Prejuízo Total",
        value: `${profitPos ? "+" : "-"}${fmtMoney(Math.abs(k.lucro_prejuizo || 0))}`,
        delta: `${fmtPct(k.retorno_pct, true)} de Retorno`,
        positive: profitPos,
      })}
      ${renderMetricCard({
        label: k.poupanca_label || "Poupança do Mês",
        value: fmtMoney(k.poupanca_mes),
        delta: `${fmtPct(k.poupanca_pct, savingPos)} da receita ${savingPos ? "poupado" : "de déficit"}`,
        positive: savingPos,
      })}
    </div>

    ${
      diagCardsHtml
        ? `<div class="card">
            <h3>🎯 Diagnóstico de Saúde Patrimonial &amp; Decisão</h3>
            <p class="status-caption" style="margin-bottom: 14px;">Visão macro de liquidez, solvência de longo prazo e preservação do poder de compra.</p>
            <div class="grid-3">${diagCardsHtml}</div>
           </div>`
        : ""
    }

    <!-- Alocação de Recursos -->
    <div class="card">
      <div class="section-header-row">
        <h3>📊 Alocação de Recursos</h3>
        <div class="segmented-toggle" data-group="alocacao">
          <button type="button" data-mode="sunburst" class="${viewState.alocacaoMode === "sunburst" ? "active" : ""}">Hierárquica (Sunburst)</button>
          <button type="button" data-mode="pies" class="${viewState.alocacaoMode === "pies" ? "active" : ""}">Detalhada (3 Gráficos)</button>
        </div>
      </div>
      ${
        viewState.alocacaoMode === "sunburst"
          ? `<div id="vg-chart-aloc-sunburst" class="chart-box-tall"></div>`
          : `<div class="grid-3">
              <div id="vg-chart-aloc-type" class="chart-box"></div>
              <div id="vg-chart-aloc-sector" class="chart-box"></div>
              <div id="vg-chart-aloc-asset" class="chart-box"></div>
             </div>`
      }
    </div>

    <!-- Fluxo de Caixa e Proventos -->
    <div class="card">
      <h3>💵 Fluxo de Caixa e Proventos Passivos</h3>
      <div class="grid-2">
        <div id="vg-chart-cashflow" class="chart-box"></div>
        <div id="vg-chart-dividends" class="chart-box"></div>
      </div>
    </div>

    <!-- Distribuição de Receitas e Despesas -->
    <div class="card">
      <div class="section-header-row">
        <h3>🏷️ Distribuição de Receitas e Despesas Realizadas</h3>
        <div class="segmented-toggle" data-group="despesas">
          <button type="button" data-mode="sunburst" class="${viewState.despesasMode === "sunburst" ? "active" : ""}">Hierárquica (Sunburst)</button>
          <button type="button" data-mode="pies" class="${viewState.despesasMode === "pies" ? "active" : ""}">Detalhada (3 Gráficos)</button>
        </div>
      </div>
      ${
        viewState.despesasMode === "sunburst"
          ? `<div id="vg-chart-desp-sunburst" class="chart-box-tall"></div>`
          : `<div class="grid-3">
              <div id="vg-chart-rec-cat" class="chart-box"></div>
              <div id="vg-chart-desp-cat" class="chart-box"></div>
              <div id="vg-chart-desp-acc" class="chart-box"></div>
             </div>`
      }
    </div>

    <!-- Custo de Vida e Saúde Financeira -->
    <div class="card">
      <div class="section-header-row">
        <h3>🏷️ Custo de Vida e Saúde Financeira (Realizado)</h3>
        <div class="segmented-toggle" data-group="custovida">
          <button type="button" data-mode="sunburst" class="${viewState.custoVidaMode === "sunburst" ? "active" : ""}">Hierárquica (Sunburst)</button>
          <button type="button" data-mode="pies" class="${viewState.custoVidaMode === "pies" ? "active" : ""}">Detalhada (2 Gráficos)</button>
        </div>
      </div>
      ${
        viewState.custoVidaMode === "sunburst"
          ? `<div id="vg-chart-cv-sunburst" class="chart-box-tall"></div>`
          : `<div class="grid-2">
              <div id="vg-chart-cv-fixo" class="chart-box"></div>
              <div id="vg-chart-cv-ess" class="chart-box"></div>
             </div>`
      }
    </div>

    <!-- Evolução Mensal -->
    <div class="card">
      <div class="section-header-row">
        <h3>📊 Evolução Mensal de Receitas, Despesas e Dividendos</h3>
        <div class="form-group header-control-select">
          <select id="vg-monthly-year" aria-label="Filtrar ano da evolução mensal">
            <option value="all">Todos os anos</option>
          </select>
        </div>
      </div>
      <div id="vg-chart-monthly" class="chart-box-tall"></div>
    </div>
  `;

  // Toggles de visualização Sunburst vs Pies
  root.querySelectorAll(".segmented-toggle button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const group = btn.closest(".segmented-toggle")?.dataset.group;
      const mode = btn.dataset.mode;
      if (group === "alocacao") viewState.alocacaoMode = mode;
      if (group === "despesas") viewState.despesasMode = mode;
      if (group === "custovida") viewState.custoVidaMode = mode;
      renderVisaoGeralView({ root, sidebar, showToast, updateModeBadge });
    });
  });

  // Renderização dos Gráficos Plotly Offline
  const alloc = data.allocation || {};
  const cf = data.cashflow || {};

  if (viewState.alocacaoMode === "sunburst") {
    const el = root.querySelector("#vg-chart-aloc-sunburst");
    if (alloc.holdings?.length) {
      renderChart(el, [buildSunburstFromPaths(alloc.holdings, ["tipo", "setor_economico", "ticker"], "valor_atual")], {
        margin: { t: 16, b: 16, l: 16, r: 16 },
      });
    } else if (el) {
      el.innerHTML = `<p class="muted" style="padding:20px;">Nenhuma posição ativa na carteira para exibir.</p>`;
    }
  } else {
    renderPie(root.querySelector("#vg-chart-aloc-type"), alloc.by_type, "Por Classe de Ativos");
    renderPie(root.querySelector("#vg-chart-aloc-sector"), alloc.by_sector, "Por Setor Econômico");
    renderPie(root.querySelector("#vg-chart-aloc-asset"), alloc.by_asset, "Por Ativo Específico");
  }

  // Comparativo de Caixa
  const totals = cf.totals || [];
  renderChart(
    root.querySelector("#vg-chart-cashflow"),
    [
      {
        type: "bar",
        x: totals.map((t) => t.label),
        y: totals.map((t) => t.value),
        marker: { color: ["#00e676", "#ff5252", "#38bdf8"] },
        text: totals.map((t) => fmtMoney(t.value)),
        textposition: "outside",
        textangle: 0,
        cliponaxis: false,
      },
    ],
    {
      title: { text: "Comparativo de Caixa Realizado", font: { size: 15 } },
      showlegend: false,
      margin: { t: 48, b: 48 },
    }
  );

  // Maiores Proventos por Ativo
  const topDivs = cf.top_dividends || [];
  const divEl = root.querySelector("#vg-chart-dividends");
  if (topDivs.length) {
    renderChart(
      divEl,
      [
        {
          type: "bar",
          x: topDivs.map((d) => d.label),
          y: topDivs.map((d) => d.value),
          marker: { color: "#00e676" },
          text: topDivs.map((d) => fmtMoney(d.value)),
          textposition: "outside",
          textangle: 0,
          cliponaxis: false,
        },
      ],
      {
        title: { text: "Maiores Proventos por Ativo", font: { size: 15 } },
        showlegend: false,
        margin: { t: 48, b: 48 },
      }
    );
  } else if (divEl) {
    divEl.innerHTML = `<p class="muted" style="padding:20px;">Nenhum provento registrado no período.</p>`;
  }

  // Distribuição de Receitas & Despesas
  if (viewState.despesasMode === "sunburst") {
    const el = root.querySelector("#vg-chart-desp-sunburst");
    if (cf.despesas_sunburst?.length) {
      renderChart(el, [buildSunburstFromPaths(cf.despesas_sunburst, ["conta", "categoria"], "valor")], {
        margin: { t: 16, b: 16, l: 16, r: 16 },
      });
    } else if (el) {
      el.innerHTML = `<p class="muted" style="padding:20px;">Sem despesas realizadas para exibir.</p>`;
    }
  } else {
    renderPie(root.querySelector("#vg-chart-rec-cat"), cf.receitas_by_cat, "Receitas por Categoria");
    renderPie(root.querySelector("#vg-chart-desp-cat"), cf.despesas_by_cat, "Despesas por Categoria");
    renderPie(root.querySelector("#vg-chart-desp-acc"), cf.despesas_by_account, "Despesas por Conta");
  }

  // Custo de Vida
  const cv = cf.custo_vida || {};
  if (viewState.custoVidaMode === "sunburst") {
    const el = root.querySelector("#vg-chart-cv-sunburst");
    if (cv.sunburst?.length) {
      renderChart(el, [buildSunburstFromPaths(cv.sunburst, ["fixo", "essencial", "categoria"], "valor")], {
        margin: { t: 16, b: 16, l: 16, r: 16 },
      });
    } else if (el) {
      el.innerHTML = `<p class="muted" style="padding:20px;">Sem dados de custo de vida.</p>`;
    }
  } else {
    renderPie(root.querySelector("#vg-chart-cv-fixo"), cv.fixo_vs_variavel, "Fixo vs. Variável");
    renderPie(root.querySelector("#vg-chart-cv-ess"), cv.essencial_vs_nao, "Essencial vs. Não Essencial");
  }

  // Evolução Mensal com filtro por Ano
  const monthly = cf.monthly_evolution || [];
  const monthlyEl = root.querySelector("#vg-chart-monthly");
  const yearSel = root.querySelector("#vg-monthly-year");

  const extractYear = (mesAno) => {
    const s = String(mesAno || "");
    const m = s.match(/(\d{4})/);
    return m ? m[1] : "";
  };

  const renderMonthlyChart = (selectedYear = "all") => {
    if (!monthlyEl) return;
    const filtered =
      selectedYear === "all"
        ? monthly
        : monthly.filter((m) => extractYear(m.mes_ano) === selectedYear);

    if (!filtered.length) {
      monthlyEl.innerHTML = `<p class="muted" style="padding:20px;">Sem histórico mensal para o ano selecionado.</p>`;
      return;
    }

    renderChart(
      monthlyEl,
      [
        {
          type: "bar",
          name: "Receitas",
          x: filtered.map((m) => m.mes_ano),
          y: filtered.map((m) => m.receitas),
          marker: { color: "#00e676" },
        },
        {
          type: "bar",
          name: "Despesas",
          x: filtered.map((m) => m.mes_ano),
          y: filtered.map((m) => m.despesas),
          marker: { color: "#ff5252" },
        },
        {
          type: "bar",
          name: "Dividendos",
          x: filtered.map((m) => m.mes_ano),
          y: filtered.map((m) => m.dividendos),
          marker: { color: "#38bdf8" },
        },
      ],
      {
        barmode: "group",
        legend: { orientation: "h", y: 1.12 },
        yaxis: { title: viewState.privacy ? "" : "Valor (R$)" },
      }
    );
  };

  if (yearSel && monthly.length) {
    const years = Array.from(new Set(monthly.map((m) => extractYear(m.mes_ano)).filter(Boolean))).sort().reverse();
    if (!viewState.monthlyYear || (viewState.monthlyYear !== "all" && !years.includes(viewState.monthlyYear))) {
      viewState.monthlyYear = years[0] || "all";
    }
    yearSel.innerHTML = [
      `<option value="all" ${viewState.monthlyYear === "all" ? "selected" : ""}>Todos os anos</option>`,
      ...years.map(
        (y) => `<option value="${escapeHtml(y)}" ${viewState.monthlyYear === y ? "selected" : ""}>${escapeHtml(y)}</option>`
      ),
    ].join("");
    yearSel.addEventListener("change", (e) => {
      viewState.monthlyYear = e.target.value;
      renderMonthlyChart(viewState.monthlyYear);
    });
    renderMonthlyChart(viewState.monthlyYear);
  } else {
    renderMonthlyChart("all");
  }
}
