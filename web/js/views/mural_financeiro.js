/**
 * View: 🏠 Mural Financeiro da Casa
 * Paridade funcional e visual com `src/tabs/mural_financeiro.py` e `_render_sidebar_mural_financeiro`.
 */

import { apiFetch } from "../api.js";
import { escapeHtml, formatBRL, formatPercent, renderMetricCard } from "../format.js";

const muralState = {
  mesAno: "",
  somenteRealizados: false,
  tipo: "Todos",
  categoria: "Todas",
  conta: "Todas",
  busca: "",
  incluirProventos: false,
  incluirPrevisoes: true,
  saldoInicial: 0,
  privacy: false,
  metaModo: "poupanca", // 'poupanca' | 'teto' | 'off'
  metaPoupancaPct: 20,
  tetoManual: 5000,
  sortCol: "data_iso",
  sortAsc: true,
};

function fmtSigned(val, isReceita = null) {
  if (muralState.privacy) {
    if (isReceita === true) return "+ R$ ••••••";
    if (isReceita === false) return "- R$ ••••••";
    return "R$ ••••••";
  }
  const abs = formatBRL(Math.abs(Number(val || 0)));
  if (isReceita === true) return val >= 0 ? `+ ${abs}` : `- ${abs}`;
  if (isReceita === false) return val <= 0 ? `- ${abs}` : `+ ${abs}`;
  return val < 0 ? `- ${abs}` : abs;
}

function fmtMoney(val) {
  return muralState.privacy ? "R$ ••••••" : formatBRL(val);
}

function buildDeltaText(deltaPct, prevLabel, higherIsBetter = true) {
  if (deltaPct === null || deltaPct === undefined || !prevLabel) return { text: "", positive: true };
  if (muralState.privacy) return { text: `•••% vs ${prevLabel}`, positive: true };
  const isUp = deltaPct >= 0;
  const arrow = isUp ? "↑" : "↓";
  const isGood = higherIsBetter ? isUp : !isUp;
  return {
    text: `${arrow} ${formatPercent(Math.abs(deltaPct))} vs ${prevLabel}`,
    positive: isGood,
  };
}

function buildGoalHtml(summary) {
  if (muralState.metaModo === "off") return "";
  const totalRec = Number(summary.total_receitas || 0);
  const totalDesp = Number(summary.total_despesas || 0);

  let teto = 0;
  let titulo = "";
  if (muralState.metaModo === "poupanca") {
    if (totalRec <= 0) {
      return `<p class="status-caption" style="margin-bottom: 14px;">🎯 Meta de Poupança ativa — adicione receitas no mês para calcular o teto automático.</p>`;
    }
    teto = totalRec * (1 - muralState.metaPoupancaPct / 100);
    titulo = `🎯 Teto de Gastos (Meta: poupar ${muralState.metaPoupancaPct}% da renda)`;
  } else {
    teto = Number(muralState.tetoManual || 0);
    if (teto <= 0) return "";
    titulo = "🎯 Teto Mensal de Gastos do Casal";
  }

  const pctUsado = teto > 0 ? (totalDesp / teto) * 100 : 0;
  const pctBar = Math.min(100, Math.max(0, pctUsado));
  const restante = teto - totalDesp;
  const barColor = pctUsado <= 75 ? "#00e676" : pctUsado < 100 ? "#facc15" : "#ff5252";
  const pctTxt = muralState.privacy ? "•••%" : formatPercent(pctUsado);
  const statusRight =
    restante >= 0 ? `Restam ${fmtMoney(Math.abs(restante))}` : `Excedido em ${fmtMoney(Math.abs(restante))}`;

  return `
    <div class="goal-card">
      <div class="goal-header">
        <span style="font-weight: 600; font-size: 13.5px;">${escapeHtml(titulo)}</span>
        <span class="mono" style="font-size: 13px; color: ${barColor}; font-weight: 600;">
          ${escapeHtml(pctTxt)} (${escapeHtml(fmtMoney(totalDesp))} / ${escapeHtml(fmtMoney(teto))}) · ${escapeHtml(statusRight)}
        </span>
      </div>
      <div class="goal-track">
        <div class="goal-fill" style="width: ${pctBar.toFixed(1)}%; background: ${barColor};"></div>
      </div>
    </div>
  `;
}

async function openAnnualDossierModal(anoInicial = null) {
  const dialog = document.getElementById("app-dialog");
  const titleEl = document.getElementById("app-dialog-title");
  const bodyEl = document.getElementById("app-dialog-body");
  if (!dialog || !bodyEl) return;

  titleEl.textContent = "📘 Dossiê Financeiro do Ano";
  bodyEl.innerHTML = `<p class="muted">⏳ Consolidando meses do ano...</p>`;
  if (!dialog.open) dialog.showModal();

  const loadYear = async (ano) => {
    const qs = new URLSearchParams({
      incluir_proventos: String(muralState.incluirProventos),
      incluir_previsoes: String(muralState.incluirPrevisoes),
      somente_realizados: String(muralState.somenteRealizados),
    });
    if (ano) qs.set("ano", String(ano));

    try {
      const dossier = await apiFetch(`/api/mural/annual-dossier?${qs.toString()}`);
      if (dossier.empty) {
        bodyEl.innerHTML = `<div class="alert alert-info">Sem dados anuais disponíveis para o filtro atual.</div>`;
        return;
      }

      const yearOpts = (dossier.available_years || [])
        .map((y) => `<option value="${y}" ${y === dossier.ano ? "selected" : ""}>${y}</option>`)
        .join("");

      const s = dossier.summary || {};
      const rowsHtml = (dossier.months || [])
        .map((m) => {
          const res = Number(m.saldo_mes ?? m.resultado ?? 0);
          const rec = Number(m.receitas ?? m.total_receitas ?? 0);
          const desp = Number(m.despesas ?? m.total_despesas ?? 0);
          const poup = rec > 0 ? ((rec - desp) / rec) * 100 : 0;
          return `
            <tr>
              <td class="cell-card-title"><strong>${escapeHtml(m.mes_nome || m.mes_ano)}</strong></td>
              <td class="num-col val-pos" data-label="Entradas">${escapeHtml(fmtMoney(rec))}</td>
              <td class="num-col val-neg" data-label="Saídas">${escapeHtml(fmtMoney(desp))}</td>
              <td class="num-col ${res >= 0 ? "val-pos" : "val-neg"}" data-label="Resultado">${escapeHtml(fmtSigned(res))}</td>
              <td class="num-col" data-label="Poupança">${muralState.privacy ? "•••%" : escapeHtml(formatPercent(poup))}</td>
            </tr>
          `;
        })
        .join("");

      const saldoAnual = Number(s.saldo_anual ?? s.resultado_anual ?? 0);
      const taxaPoupAnual = Number(s.taxa_poupanca ?? s.taxa_poupanca_anual ?? 0);

      bodyEl.innerHTML = `
        <div class="section-header-row">
          <div class="form-group header-control-select">
            <label for="dossier-year-select">Ano de Referência</label>
            <select id="dossier-year-select">${yearOpts}</select>
          </div>
          <div class="muted" style="font-size: 13px;">Consolidado de ${dossier.months.length} mês(es) em ${dossier.ano}</div>
        </div>
        <div class="grid-3" style="margin-bottom: 16px;">
          ${renderMetricCard({ label: "Total Entradas", value: fmtMoney(s.total_receitas), positive: true })}
          ${renderMetricCard({ label: "Total Saídas", value: fmtMoney(s.total_despesas), positive: false })}
          ${renderMetricCard({
            label: "Resultado Anual",
            value: fmtSigned(saldoAnual),
            delta: muralState.privacy ? "•••%" : `${formatPercent(taxaPoupAnual)} poupado`,
            positive: saldoAnual >= 0,
          })}
        </div>
        <div class="data-table-wrap has-cards">
          <table class="mural-table responsive-cards">
            <thead>
              <tr>
                <th>Mês</th>
                <th class="num-col">Entradas</th>
                <th class="num-col">Saídas</th>
                <th class="num-col">Resultado</th>
                <th class="num-col">Poupança</th>
              </tr>
            </thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
      `;

      bodyEl.querySelector("#dossier-year-select")?.addEventListener("change", (ev) => {
        loadYear(Number(ev.target.value));
      });
    } catch (err) {
      bodyEl.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar dossiê anual: ${escapeHtml(err.message)}</div>`;
    }
  };

  await loadYear(anoInicial);
}

export async function renderMuralFinanceiroView({ root, sidebar, showToast, updateModeBadge }) {
  root.innerHTML = `<div class="card"><p class="muted">⏳ Consolidando Mural Financeiro da Casa...</p></div>`;

  const qs = new URLSearchParams({
    somente_realizados: String(muralState.somenteRealizados),
    tipo: muralState.tipo,
    categoria: muralState.categoria,
    conta: muralState.conta,
    busca: muralState.busca,
    incluir_proventos: String(muralState.incluirProventos),
    incluir_previsoes: String(muralState.incluirPrevisoes),
    saldo_inicial: String(muralState.saldoInicial || 0),
  });
  if (muralState.mesAno) qs.set("mes_ano", muralState.mesAno);

  let data;
  try {
    data = await apiFetch(`/api/mural/monthly?${qs.toString()}`);
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar Mural Financeiro: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(data.effective_use_mock));
  if (data.selected_month) muralState.mesAno = data.selected_month;

  const opts = data.filter_options || {};
  const monthOptsHtml = (data.available_months || [])
    .map(
      (m) =>
        `<option value="${escapeHtml(m.value)}" ${m.value === data.selected_month ? "selected" : ""}>${escapeHtml(m.label)}</option>`
    )
    .join("");
  const catOptsHtml = [
    `<option value="Todas" ${muralState.categoria === "Todas" ? "selected" : ""}>Todas</option>`,
    ...(opts.categorias || []).map(
      (c) => `<option value="${escapeHtml(c)}" ${muralState.categoria === c ? "selected" : ""}>${escapeHtml(c)}</option>`
    ),
  ].join("");
  const contaOptsHtml = [
    `<option value="Todas" ${muralState.conta === "Todas" ? "selected" : ""}>Todas</option>`,
    ...(opts.contas || []).map(
      (c) => `<option value="${escapeHtml(c)}" ${muralState.conta === c ? "selected" : ""}>${escapeHtml(c)}</option>`
    ),
  ].join("");

  // Sidebar Contextual do Mural
  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>🏠 Mural Financeiro</h3>
      <button id="mural-dossier-btn" type="button" class="btn btn-primary full-width" style="margin-bottom: 10px;">
        📘 Dossiê do Ano
      </button>
      <label class="checkbox-item">
        <input id="mural-privacy" type="checkbox" ${muralState.privacy ? "checked" : ""} />
        <span>👁️ Modo Privacidade</span>
      </label>
    </div>

    <div class="sidebar-section">
      <div class="form-group">
        <label for="mural-mes">🗓️ Mês de Referência</label>
        <select id="mural-mes">${monthOptsHtml}</select>
      </div>
      <div class="form-group">
        <label for="mural-escopo">⏱️ Escopo</label>
        <select id="mural-escopo">
          <option value="full" ${!muralState.somenteRealizados ? "selected" : ""}>Mês completo (Realizado + Previsto)</option>
          <option value="real" ${muralState.somenteRealizados ? "selected" : ""}>Somente Realizados</option>
        </select>
      </div>
      <div class="form-group">
        <label for="mural-busca">🔍 Buscar Lançamento</label>
        <input id="mural-busca" type="text" value="${escapeHtml(muralState.busca)}" placeholder="Mercado, Aluguel, Salário..." />
      </div>
      <div class="form-group">
        <label for="mural-tipo">Tipo</label>
        <select id="mural-tipo">
          <option value="Todos" ${muralState.tipo === "Todos" ? "selected" : ""}>Todos</option>
          <option value="Receita" ${muralState.tipo === "Receita" ? "selected" : ""}>Receitas</option>
          <option value="Despesa" ${muralState.tipo === "Despesa" ? "selected" : ""}>Despesas</option>
        </select>
      </div>
      <div class="form-group">
        <label for="mural-cat">Categoria</label>
        <select id="mural-cat">${catOptsHtml}</select>
      </div>
      <div class="form-group">
        <label for="mural-conta">Conta</label>
        <select id="mural-conta">${contaOptsHtml}</select>
      </div>
      <div class="form-group">
        <label for="mural-saldo-ini">Saldo Inicial (R$)</label>
        <input id="mural-saldo-ini" type="number" step="50" value="${escapeHtml(muralState.saldoInicial)}" />
      </div>
      <label class="checkbox-item" style="margin-bottom: 6px;">
        <input id="mural-previsoes" type="checkbox" ${muralState.incluirPrevisoes ? "checked" : ""} />
        <span>🔮 Incluir Previsões Recorrentes</span>
      </label>
      <label class="checkbox-item">
        <input id="mural-proventos" type="checkbox" ${muralState.incluirProventos ? "checked" : ""} />
        <span>📈 Incluir Proventos/Dividendos</span>
      </label>
    </div>

    <div class="sidebar-section">
      <h3>🎯 Meta da Casa</h3>
      <div class="form-group">
        <select id="mural-meta-modo">
          <option value="poupanca" ${muralState.metaModo === "poupanca" ? "selected" : ""}>Meta de Poupança (% da renda)</option>
          <option value="teto" ${muralState.metaModo === "teto" ? "selected" : ""}>Teto Fixo Mensal (R$)</option>
          <option value="off" ${muralState.metaModo === "off" ? "selected" : ""}>Desativada</option>
        </select>
      </div>
      ${
        muralState.metaModo === "poupanca"
          ? `<div class="form-group">
              <label for="mural-meta-pct">Poupar (% da renda): <strong>${muralState.metaPoupancaPct}%</strong></label>
              <input id="mural-meta-pct" type="range" min="5" max="70" step="5" value="${muralState.metaPoupancaPct}" />
             </div>`
          : muralState.metaModo === "teto"
          ? `<div class="form-group">
              <label for="mural-meta-teto">Teto Mensal (R$)</label>
              <input id="mural-meta-teto" type="number" step="100" value="${muralState.tetoManual}" />
             </div>`
          : ""
      }
    </div>
  `;

  // Listeners Sidebar
  const reload = () => renderMuralFinanceiroView({ root, sidebar, showToast, updateModeBadge });
  sidebar.querySelector("#mural-dossier-btn")?.addEventListener("click", () => {
    const year = data.selected_month ? Number(data.selected_month.split("/")[1]) : null;
    openAnnualDossierModal(year);
  });
  sidebar.querySelector("#mural-privacy")?.addEventListener("change", (e) => {
    muralState.privacy = e.target.checked;
    reload();
  });
  sidebar.querySelector("#mural-mes")?.addEventListener("change", (e) => {
    muralState.mesAno = e.target.value;
    muralState.categoria = "Todas";
    muralState.conta = "Todas";
    reload();
  });
  sidebar.querySelector("#mural-escopo")?.addEventListener("change", (e) => {
    muralState.somenteRealizados = e.target.value === "real";
    reload();
  });
  sidebar.querySelector("#mural-busca")?.addEventListener("change", (e) => {
    muralState.busca = e.target.value.trim();
    reload();
  });
  sidebar.querySelector("#mural-tipo")?.addEventListener("change", (e) => {
    muralState.tipo = e.target.value;
    reload();
  });
  sidebar.querySelector("#mural-cat")?.addEventListener("change", (e) => {
    muralState.categoria = e.target.value;
    reload();
  });
  sidebar.querySelector("#mural-conta")?.addEventListener("change", (e) => {
    muralState.conta = e.target.value;
    reload();
  });
  sidebar.querySelector("#mural-saldo-ini")?.addEventListener("change", (e) => {
    muralState.saldoInicial = Number(e.target.value || 0);
    reload();
  });
  sidebar.querySelector("#mural-previsoes")?.addEventListener("change", (e) => {
    muralState.incluirPrevisoes = e.target.checked;
    reload();
  });
  sidebar.querySelector("#mural-proventos")?.addEventListener("change", (e) => {
    muralState.incluirProventos = e.target.checked;
    reload();
  });
  sidebar.querySelector("#mural-meta-modo")?.addEventListener("change", (e) => {
    muralState.metaModo = e.target.value;
    reload();
  });
  sidebar.querySelector("#mural-meta-pct")?.addEventListener("change", (e) => {
    muralState.metaPoupancaPct = Number(e.target.value || 20);
    reload();
  });
  sidebar.querySelector("#mural-meta-teto")?.addEventListener("change", (e) => {
    muralState.tetoManual = Number(e.target.value || 0);
    reload();
  });

  if (data.empty) {
    root.innerHTML = `<div class="alert alert-info">Nenhum lançamento disponível para exibir no Mural Financeiro.</div>`;
    return;
  }

  const s = data.summary || {};
  const cmp = data.comparison || {};
  const prevLabel = cmp.mes_anterior_label || "";

  const dRec = buildDeltaText(cmp.delta_receitas_pct, prevLabel, true);
  const dDesp = buildDeltaText(cmp.delta_despesas_pct, prevLabel, false);
  const dRes = buildDeltaText(cmp.delta_resultado_pct, prevLabel, true);

  const rows = [...(data.rows || [])];
  rows.sort((a, b) => {
    const col = muralState.sortCol;
    const va = a[col];
    const vb = b[col];
    const cmpVal = typeof va === "number" && typeof vb === "number"
      ? va - vb
      : String(va ?? "").localeCompare(String(vb ?? ""), "pt-BR");
    return muralState.sortAsc ? cmpVal : -cmpVal;
  });

  const openingRow =
    Math.abs(Number(s.saldo_inicial || 0)) > 1e-9
      ? `<tr class="is-opening">
          <td class="cell-card-title"><div class="item-cell"><span class="type-dot dot-neutral"></span><span class="date-tag">Início</span><span class="muted">Saldo Inicial / Caixa Anterior</span></div></td>
          <td class="num-col muted" data-label="Valor">—</td>
          <td data-label="Categoria"><span class="cat-badge">Abertura</span></td>
          <td class="num-col ${s.saldo_inicial >= 0 ? "val-pos" : "val-neg"}" data-label="Saldo Acumulado">${escapeHtml(fmtSigned(s.saldo_inicial))}</td>
         </tr>`
      : "";

  const rowsHtml = rows
    .map((r) => {
      const isRec = r.tipo === "Receita";
      const val = Number(r.valor_assinado || 0);
      const saldo = Number(r.saldo || 0);
      const prevBadge = r.realizado === false ? `<span class="previsto-tag">Previsto</span>` : "";
      return `
        <tr>
          <td class="cell-card-title">
            <div class="item-cell">
              <span class="type-dot ${isRec ? "dot-pos" : "dot-neg"}"></span>
              <span class="date-tag">${escapeHtml(r.data_fmt || "")}</span>
              <span>${escapeHtml(r.descricao || "")}</span>
              ${prevBadge}
            </div>
          </td>
          <td class="num-col ${val >= 0 ? "val-pos" : "val-neg"}" data-label="Valor">${escapeHtml(fmtSigned(val, isRec))}</td>
          <td data-label="Categoria"><span class="cat-badge">${escapeHtml(r.categoria || "Outros")}</span></td>
          <td class="num-col ${saldo >= 0 ? "val-pos" : "val-neg"}" data-label="Saldo Acumulado">${escapeHtml(fmtSigned(saldo))}</td>
        </tr>
      `;
    })
    .join("");

  root.innerHTML = `
    <div class="grid-4" style="margin-bottom: 16px;">
      ${renderMetricCard({
        label: "Entradas do Mês",
        value: fmtMoney(s.total_receitas),
        delta: dRec.text,
        positive: dRec.positive,
      })}
      ${renderMetricCard({
        label: "Saídas do Mês",
        value: fmtMoney(s.total_despesas),
        delta: dDesp.text,
        positive: dDesp.positive,
      })}
      ${renderMetricCard({
        label: "Resultado do Mês",
        value: fmtSigned(s.saldo_mes ?? s.resultado_mes ?? 0),
        delta: dRes.text || (muralState.privacy ? "•••%" : `${formatPercent(s.taxa_poupanca ?? 0)} da renda`),
        positive: (s.saldo_mes ?? s.resultado_mes ?? 0) >= 0,
      })}
      ${renderMetricCard({
        label: "Saldo Final Acumulado",
        value: fmtSigned(s.saldo_final || 0),
        delta: `${s.qtd_total || rows.length} lançamentos`,
        positive: (s.saldo_final || 0) >= 0,
      })}
    </div>

    ${buildGoalHtml(s)}

    <div class="mobile-sort-bar" aria-label="Ordenar lançamentos">
      <span class="mobile-sort-label">Ordenar:</span>
      <select id="mural-mobile-sort" class="mobile-sort-select" aria-label="Campo de ordenação">
        <option value="data_iso" ${muralState.sortCol === "data_iso" ? "selected" : ""}>Data</option>
        <option value="valor_assinado" ${muralState.sortCol === "valor_assinado" ? "selected" : ""}>Valor</option>
        <option value="categoria" ${muralState.sortCol === "categoria" ? "selected" : ""}>Categoria</option>
        <option value="saldo" ${muralState.sortCol === "saldo" ? "selected" : ""}>Saldo Acumulado</option>
      </select>
      <button
        id="mural-mobile-sort-dir"
        type="button"
        class="icon-btn mobile-sort-dir"
        aria-label="Inverter direção da ordenação"
        title="${muralState.sortAsc ? "Crescente (clique para inverter)" : "Decrescente (clique para inverter)"}"
      >${muralState.sortAsc ? "↑" : "↓"}</button>
    </div>

    <div class="card mural-table-card">
      <div class="data-table-wrap has-cards">
        <table class="mural-table responsive-cards">
          <thead>
            <tr>
              <th data-sort="data_iso">Lançamento / Data ${muralState.sortCol === "data_iso" ? (muralState.sortAsc ? "▲" : "▼") : ""}</th>
              <th class="num-col" data-sort="valor_assinado">Valor ${muralState.sortCol === "valor_assinado" ? (muralState.sortAsc ? "▲" : "▼") : ""}</th>
              <th data-sort="categoria">Categoria ${muralState.sortCol === "categoria" ? (muralState.sortAsc ? "▲" : "▼") : ""}</th>
              <th class="num-col" data-sort="saldo">Saldo Acumulado ${muralState.sortCol === "saldo" ? (muralState.sortAsc ? "▲" : "▼") : ""}</th>
            </tr>
          </thead>
          <tbody>
            ${openingRow}
            ${rowsHtml || `<tr><td colspan="4" class="muted cell-empty">Nenhum lançamento encontrado para os filtros aplicados.</td></tr>`}
          </tbody>
          <tfoot>
            <tr>
              <td class="cell-card-title">Fechamento — ${escapeHtml(data.selected_month_label)} <span class="muted">(${s.qtd_total || 0} lançamentos: ${s.qtd_receitas || 0} entrada(s), ${s.qtd_despesas || 0} saída(s))</span></td>
              <td class="num-col muted" data-label="Lançamentos">${s.qtd_total || 0}</td>
              <td class="muted" data-label="Resumo">Saldo Final</td>
              <td class="num-col ${(s.saldo_final || 0) >= 0 ? "val-pos" : "val-neg"}" data-label="Saldo Final" style="font-size: 15px;">${escapeHtml(fmtSigned(s.saldo_final || 0))}</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  `;

  root.querySelectorAll(".mural-table th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const col = th.dataset.sort;
      if (muralState.sortCol === col) {
        muralState.sortAsc = !muralState.sortAsc;
      } else {
        muralState.sortCol = col;
        muralState.sortAsc = true;
      }
      reload();
    });
  });

  root.querySelector("#mural-mobile-sort")?.addEventListener("change", (e) => {
    muralState.sortCol = e.target.value;
    reload();
  });

  root.querySelector("#mural-mobile-sort-dir")?.addEventListener("click", () => {
    muralState.sortAsc = !muralState.sortAsc;
    reload();
  });
}
