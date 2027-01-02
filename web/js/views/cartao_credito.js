/**
 * View: 💳 Controle de Parcelas & Cartão de Crédito
 * Paridade funcional e visual com `src/tabs/cartao_credito.py` (6 subabas + Plotly + Tabulator).
 */

import { apiFetch } from "../api.js";
import { renderChart } from "../charts.js";
import { escapeHtml, formatBRL, formatPercent, renderMetricCard } from "../format.js";
import { renderDataGrid } from "../grid.js";

const SUBTABS = [
  { id: "visao_geral", label: "📊 Projeção & Visão Geral" },
  { id: "analise_contabil", label: "📐 Análise Contábil & Solvência" },
  { id: "compras_ativas", label: "🛒 Compras Parceladas Ativas" },
  { id: "finalizacoes_mes", label: "🏁 Término de Parcelas & Alívio" },
  { id: "detalhes_mensais", label: "📅 Cronograma Mensal Futuro" },
  { id: "historico_quitadas", label: "🏁 Histórico de Compras Quitadas" },
  { id: "glossario", label: "📘 Glossário & Fórmulas" },
];

const GLOSSARY_GROUPS = [
  {
    title: "💳 Comprometimento de Renda & Fatura",
    subtitle: "Avalia o peso das parcelas do cartão sobre a sua capacidade mensal de pagamento.",
    items: [
      {
        name: "Comprometimento da Renda (CR)",
        desc: "Percentual da sua renda mensal líquida já reservado para pagar as parcelas do cartão no mês.",
        interp: "Idealmente abaixo de 30%. Acima de 40% reduz a margem de manobra para imprevistos.",
        lhs: "CR",
        num: "Fatura de Parcelas do Mês",
        den: "Renda Líquida Mensal",
        suffix: "× 100%",
      },
      {
        name: "Renda Livre após Parcelas (RL)",
        desc: "Quanto sobra da renda mensal depois de descontar todas as parcelas programadas para o mês.",
        interp: "É o valor disponível para despesas à vista, lazer, contas fixas e investimentos.",
        lhs: "RL",
        expr: "Renda Líquida Mensal − Fatura de Parcelas do Mês",
      },
    ],
  },
  {
    title: "📐 Dívida Residual & Alívio Futuro",
    subtitle: "Acompanha o estoque total de parcelas restantes e a velocidade com que o orçamento é liberado.",
    items: [
      {
        name: "Saldo Devedor Total (Dívida Residual)",
        desc: "Soma de todas as parcelas futuras de todas as compras parceladas ainda não quitadas.",
        interp: "Quanto menor em relação à sua reserva ou renda anual, menor a alavancagem pessoal.",
        lhs: "SD",
        expr: "∑ (Valor da Parcela × Parcelas Restantes)",
      },
      {
        name: "Alívio Mensal (Liberação de Fatura)",
        desc: "Soma das parcelas de compras que terminam em um determinado mês, reduzindo a fatura do mês seguinte.",
        interp: "Use o alívio para redirecionar dinheiro para reserva de emergência ou aportes.",
        lhs: "Alívio",
        expr: "∑ Valor das Parcelas das Compras Quitadas no Mês",
      },
      {
        name: "Prazo Médio de Quitação",
        desc: "Média ponderada de meses que ainda faltam para quitar o saldo devedor atual.",
        interp: "Prazos mais curtos dão flexibilidade mais rápida ao seu fluxo de caixa.",
        lhs: "PMQ",
        num: "∑ (Valor da Parcela × Meses Restantes)",
        den: "∑ Valor da Parcela",
      },
      {
        name: "Cobertura pela Reserva (Solvência)",
        desc: "Quantos meses de parcelas futuras a sua reserva de emergência atual consegue cobrir.",
        interp: "Idealmente acima de 1,0x em relação ao saldo devedor total.",
        lhs: "Cobertura",
        num: "Reserva de Emergência",
        den: "Saldo Devedor Total",
      },
    ],
  },
];

function renderFormulaHtml(item) {
  if (item.expr) {
    return `<div class="math-formula"><span class="math-lhs">${escapeHtml(item.lhs)}</span> = <span class="math-expr">${escapeHtml(item.expr)}</span></div>`;
  }
  const suffix = item.suffix ? ` <span class="math-suffix">${escapeHtml(item.suffix)}</span>` : "";
  return `
    <div class="math-formula">
      <span class="math-lhs">${escapeHtml(item.lhs)}</span> =
      <span class="math-frac">
        <span class="math-num">${escapeHtml(item.num)}</span>
        <span class="math-den">${escapeHtml(item.den)}</span>
      </span>${suffix}
    </div>
  `;
}

const ccState = {
  subtab: "visao_geral",
  privacy: false,
  categoria: "Todas as Categorias",
  busca: "",
  mesTermino: "",
  mesCronograma: "",
};

function fmtMoney(val) {
  return ccState.privacy ? "R$ ••••••" : formatBRL(val);
}

function moneyFormatter(cell) {
  return fmtMoney(cell.getValue());
}

export async function renderCartaoCreditoView({ root, sidebar, showToast, updateModeBadge, subtab, onSubtabChange }) {
  if (subtab && SUBTABS.some((s) => s.id === subtab)) {
    ccState.subtab = subtab;
  }

  root.innerHTML = `<div class="card"><p class="muted">⏳ Calculando projeções de parcelas e indicadores de solvência...</p></div>`;

  const qs = new URLSearchParams({
    categoria: ccState.categoria,
    busca: ccState.busca,
  });

  let data;
  try {
    data = await apiFetch(`/api/cartao/overview?${qs.toString()}`);
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar Cartão &amp; Parcelas: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(data.effective_use_mock));
  const filters = data.filters || {};
  const catOpts = [
    `<option value="Todas as Categorias" ${ccState.categoria === "Todas as Categorias" ? "selected" : ""}>Todas as Categorias</option>`,
    ...(filters.categorias || []).map(
      (c) => `<option value="${escapeHtml(c)}" ${ccState.categoria === c ? "selected" : ""}>${escapeHtml(c)}</option>`
    ),
  ].join("");

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>💳 Cartão &amp; Parcelas</h3>
      <label class="checkbox-item" style="margin-top: 8px;">
        <input id="cc-privacy" type="checkbox" ${ccState.privacy ? "checked" : ""} />
        <span>👁️ Modo Privacidade</span>
      </label>
    </div>
    <div class="sidebar-section">
      <h3>🎛️ Filtros</h3>
      <div class="form-group">
        <label for="cc-cat">🏷️ Categoria</label>
        <select id="cc-cat">${catOpts}</select>
      </div>
      <div class="form-group">
        <label for="cc-busca">🔍 Buscar Compra</label>
        <input id="cc-busca" type="text" value="${escapeHtml(ccState.busca)}" placeholder="Ex: Notebook, Viagem..." />
      </div>
    </div>
  `;

  const reload = () =>
    renderCartaoCreditoView({ root, sidebar, showToast, updateModeBadge, subtab: ccState.subtab, onSubtabChange });

  sidebar.querySelector("#cc-privacy")?.addEventListener("change", (e) => {
    ccState.privacy = e.target.checked;
    reload();
  });
  sidebar.querySelector("#cc-cat")?.addEventListener("change", (e) => {
    ccState.categoria = e.target.value;
    reload();
  });
  sidebar.querySelector("#cc-busca")?.addEventListener("change", (e) => {
    ccState.busca = e.target.value.trim();
    reload();
  });

  if (data.empty) {
    root.innerHTML = `
      <div class="alert alert-info">
        ℹ️ Nenhuma compra parcelada foi identificada na base de despesas. Ao importar faturas ou registrar compras com formato '1/X', as projeções serão geradas automaticamente aqui.
      </div>
    `;
    return;
  }

  const k = data.kpis || {};
  const subtabsHtml = SUBTABS.map(
    (s) =>
      `<button type="button" class="subtab-btn ${ccState.subtab === s.id ? "active" : ""}" data-subtab="${s.id}" role="tab" aria-selected="${ccState.subtab === s.id}">${s.label}</button>`
  ).join("");

  root.innerHTML = `
    <div class="subtabs" role="tablist">${subtabsHtml}</div>

    <div class="grid-4" style="margin-bottom: 18px;">
      ${renderMetricCard({
        label: "💳 Total Comprometido Futuro",
        value: fmtMoney(k.total_comprometido),
        delta: "Parcelas vincendas",
        positive: false,
      })}
      ${renderMetricCard({
        label: "⏳ Média Mensal Estimada",
        value: fmtMoney(k.media_mensal),
        delta: "Média nos próximos meses",
        positive: true,
      })}
      ${renderMetricCard({
        label: "🛒 Compras Parceladas Ativas",
        value: String(k.qtd_ativas ?? 0),
        delta: "Em andamento",
        positive: true,
      })}
      ${renderMetricCard({
        label: k.mes_destaque ? `🏁 Finalizam em ${k.mes_destaque}` : "🏁 Finalizam em Breve",
        value: `${k.qtd_encerrando_destaque ?? 0} compras`,
        delta: "Alívio na fatura seguinte",
        positive: true,
      })}
    </div>

    <div id="cc-subtab-content"></div>
  `;

  root.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      ccState.subtab = btn.dataset.subtab;
      if (typeof onSubtabChange === "function") onSubtabChange(ccState.subtab);
      reload();
    });
  });

  const subRoot = root.querySelector("#cc-subtab-content");

  if (ccState.subtab === "visao_geral") {
    const diagHtml = (data.diagnostics || [])
      .map((d) => {
        const val = ccState.privacy && String(d.valor || "").includes("R$") ? "••••••" : d.valor;
        return `
          <div class="diag-card">
            <div class="diag-card-title">${escapeHtml(d.icone || "")} ${escapeHtml(d.titulo || "")}</div>
            <div class="diag-card-value">${escapeHtml(val)}</div>
            <div class="diag-card-msg">${escapeHtml(d.mensagem || "")}</div>
          </div>
        `;
      })
      .join("");

    subRoot.innerHTML = `
      ${
        diagHtml
          ? `<div class="card">
              <h3>🎯 Diagnóstico de Solvência &amp; Tomada de Decisão</h3>
              <div class="grid-3">${diagHtml}</div>
             </div>`
          : ""
      }
      <div class="card">
        <h3>📈 Curva de Decaimento da Fatura &amp; Alívio Orçamentário</h3>
        <div id="cc-chart-decay" class="chart-box-tall"></div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>🏷️ Comprometimento por Categoria</h3>
          <div id="cc-chart-cat" class="chart-box"></div>
        </div>
        <div class="card">
          <h3>🏁 Compras que Terminam nos Próximos Meses</h3>
          <div id="cc-ending-soon-grid"></div>
        </div>
      </div>
    `;

    const proj = data.projecao_mensal || [];
    if (proj.length) {
      renderChart(
        subRoot.querySelector("#cc-chart-decay"),
        [
          {
            type: "bar",
            name: "Fatura Estimada (R$)",
            x: proj.map((p) => p.mes_ano),
            y: proj.map((p) => p.total_mes),
            marker: { color: "#3b82f6" },
            text: proj.map((p) => (ccState.privacy ? "••••" : formatBRL(p.total_mes))),
            textposition: "auto",
          },
          {
            type: "scatter",
            name: "Qtd. Parcelas Ativas",
            x: proj.map((p) => p.mes_ano),
            y: proj.map((p) => p.qtd_parcelas),
            yaxis: "y2",
            mode: "lines+markers",
            line: { color: "#00e676", width: 3 },
            marker: { size: 7 },
          },
        ],
        {
          legend: { orientation: "h", y: 1.12 },
          yaxis: { title: ccState.privacy ? "" : "Valor Estimado (R$)" },
          yaxis2: { title: "Qtd. Parcelas", overlaying: "y", side: "right", showgrid: false },
        }
      );
    }

    const cats = data.by_category || [];
    if (cats.length) {
      renderChart(
        subRoot.querySelector("#cc-chart-cat"),
        [
          {
            type: "pie",
            labels: cats.map((c) => c.label),
            values: cats.map((c) => c.value),
            hole: 0.45,
            textinfo: "percent",
          },
        ],
        { margin: { t: 20, b: 20, l: 10, r: 10 }, legend: { orientation: "h", y: -0.15 } }
      );
    }

    const soon = (data.compras_ativas || []).filter((c) => Number(c.parcelas_restantes || 99) <= 2);
    renderDataGrid(
      subRoot.querySelector("#cc-ending-soon-grid"),
      [
        { title: "Compra", field: "nome_base", minWidth: 160 },
        { title: "Parcela", field: "progresso", width: 95 },
        { title: "Término", field: "mes_termino", width: 100 },
        { title: "Valor/Mês", field: "valor_parcela", hozAlign: "right", formatter: moneyFormatter },
      ],
      soon,
      {
        paginationSize: 8,
        mobileCard: {
          titleField: "nome_base",
          subtitleField: "mes_termino",
          badgeField: "progresso",
          highlightField: "valor_parcela",
          highlightClass: () => "val-neg",
        },
      }
    );
  } else if (ccState.subtab === "analise_contabil") {
    const ind = data.indicators || {};
    const diagHtml = (data.diagnostics || [])
      .map(
        (d) => `
        <div class="diag-card">
          <div class="diag-card-title">${escapeHtml(d.icone || "")} ${escapeHtml(d.titulo || "")}</div>
          <div class="diag-card-value">${escapeHtml(ccState.privacy && String(d.valor || "").includes("R$") ? "••••••" : d.valor)}</div>
          <div class="diag-card-msg">${escapeHtml(d.mensagem || "")}</div>
        </div>
      `
      )
      .join("");

    subRoot.innerHTML = `
      <div class="card">
        <h3>📐 Diagnóstico Contábil de Passivos &amp; Tomada de Decisão</h3>
        <div class="grid-3">${diagHtml || `<p class="muted">Sem pareceres disponíveis.</p>`}</div>
      </div>
      <div class="grid-3" style="margin-bottom: 18px;">
        ${renderMetricCard({
          label: "Comprometimento de Renda (ICR)",
          value: ccState.privacy ? "•••%" : formatPercent(ind.icr_pct || 0),
          delta: "Fatura próxima / Renda mensal",
          positive: (ind.icr_pct || 0) <= 30,
        })}
        ${renderMetricCard({
          label: "Alavancagem em Meses (IAM)",
          value: `${Number(ind.alavancagem_meses || 0).toFixed(1)} meses`,
          delta: "Passivo total / Renda mensal",
          positive: (ind.alavancagem_meses || 0) <= 2,
        })}
        ${renderMetricCard({
          label: "Passivo Curto Prazo (≤ 3m)",
          value: fmtMoney(ind.passivo_curto_prazo || 0),
          delta: `Longo prazo: ${fmtMoney(ind.passivo_longo_prazo || 0)}`,
          positive: true,
        })}
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>⚖️ Estrutura Temporal dos Passivos</h3>
          <div id="cc-chart-term" class="chart-box"></div>
        </div>
        <div class="card">
          <h3>📊 Concentração por Categoria (Análise Vertical)</h3>
          <div id="cc-chart-av" class="chart-box"></div>
        </div>
      </div>
    `;

    renderChart(
      subRoot.querySelector("#cc-chart-term"),
      [
        {
          type: "pie",
          labels: ["Curto Prazo (1-3m)", "Longo Prazo (>3m)"],
          values: [Number(ind.passivo_curto_prazo || 0), Number(ind.passivo_longo_prazo || 0)],
          hole: 0.5,
          marker: { colors: ["#ff5252", "#38bdf8"] },
        },
      ],
      { margin: { t: 20, b: 20, l: 10, r: 10 } }
    );

    const cats = (data.by_category || []).slice(0, 10);
    renderChart(
      subRoot.querySelector("#cc-chart-av"),
      [
        {
          type: "bar",
          orientation: "h",
          y: cats.map((c) => c.label).reverse(),
          x: cats.map((c) => c.value).reverse(),
          marker: { color: "#00e676" },
        },
      ],
      { margin: { t: 20, b: 36, l: 130, r: 20 } }
    );
  } else if (ccState.subtab === "compras_ativas") {
    subRoot.innerHTML = `<div class="card"><h3>🛒 Compras Parceladas Ativas</h3><div id="cc-ativas-grid"></div></div>`;
    renderDataGrid(
      subRoot.querySelector("#cc-ativas-grid"),
      [
        { title: "Compra", field: "nome_base", minWidth: 200 },
        { title: "Categoria", field: "categoria", width: 140 },
        { title: "Conta", field: "conta", width: 130 },
        { title: "Progresso", field: "progresso", width: 100 },
        { title: "Restam", field: "parcelas_restantes", width: 90, hozAlign: "center" },
        { title: "Valor Parcela", field: "valor_parcela", hozAlign: "right", formatter: moneyFormatter },
        { title: "Saldo Devedor", field: "valor_restante", hozAlign: "right", formatter: moneyFormatter },
        { title: "Término", field: "mes_termino", width: 105 },
      ],
      data.compras_ativas || [],
      {
        mobileCard: {
          titleField: "nome_base",
          subtitleField: "mes_termino",
          badgeField: "categoria",
          highlightField: "valor_parcela",
          highlightClass: () => "val-neg",
        },
      }
    );
  } else if (ccState.subtab === "finalizacoes_mes") {
    const mesesTerm = filters.meses_termino || [];
    if (!ccState.mesTermino || !mesesTerm.includes(ccState.mesTermino)) {
      ccState.mesTermino = mesesTerm[0] || "";
    }
    const selOpts = mesesTerm
      .map((m) => `<option value="${escapeHtml(m)}" ${m === ccState.mesTermino ? "selected" : ""}>${escapeHtml(m)}</option>`)
      .join("");
    const finRows = (data.compras_ativas || []).filter((c) => c.mes_termino === ccState.mesTermino);
    const alivioTotal = finRows.reduce((acc, r) => acc + Number(r.valor_parcela || 0), 0);

    subRoot.innerHTML = `
      <div class="card">
        <div class="section-header-row">
          <h3>🏁 Compras Parceladas que Finalizam no Mês</h3>
          <div class="header-control-select">
            <select id="cc-mes-termino">${selOpts}</select>
          </div>
        </div>
        <div class="alert alert-success">
          💡 <strong>Alívio mensal a partir do mês seguinte a ${escapeHtml(ccState.mesTermino)}:</strong>
          ${escapeHtml(fmtMoney(alivioTotal))} (${finRows.length} compra(s) quitada(s)).
        </div>
        <div id="cc-fin-grid"></div>
      </div>
    `;
    subRoot.querySelector("#cc-mes-termino")?.addEventListener("change", (e) => {
      ccState.mesTermino = e.target.value;
      reload();
    });
    renderDataGrid(
      subRoot.querySelector("#cc-fin-grid"),
      [
        { title: "Compra", field: "nome_base", minWidth: 200 },
        { title: "Categoria", field: "categoria", width: 150 },
        { title: "Conta", field: "conta", width: 130 },
        { title: "Última Parcela", field: "progresso", width: 120 },
        { title: "Alívio Mensal", field: "valor_parcela", hozAlign: "right", formatter: moneyFormatter },
      ],
      finRows,
      {
        mobileCard: {
          titleField: "nome_base",
          subtitleField: "progresso",
          badgeField: "categoria",
          highlightField: "valor_parcela",
          highlightClass: () => "val-pos",
        },
      }
    );
  } else if (ccState.subtab === "detalhes_mensais") {
    const mesesCron = filters.meses_cronograma || [];
    if (!ccState.mesCronograma || !mesesCron.includes(ccState.mesCronograma)) {
      ccState.mesCronograma = mesesCron[0] || "";
    }
    const selOpts = mesesCron
      .map((m) => `<option value="${escapeHtml(m)}" ${m === ccState.mesCronograma ? "selected" : ""}>${escapeHtml(m)}</option>`)
      .join("");
    const detRows = (data.detalhes_futuros || []).filter((d) => d.mes_ano === ccState.mesCronograma);
    const totalMes = detRows.reduce((acc, r) => acc + Number(r.valor || 0), 0);

    subRoot.innerHTML = `
      <div class="card">
        <div class="section-header-row">
          <h3>📅 Cronograma Mensal de Parcelas Vincendas</h3>
          <div class="header-control-select">
            <select id="cc-mes-cron">${selOpts}</select>
          </div>
        </div>
        <div id="cc-cron-grid"></div>
        <div class="total-bar">
          <span class="total-bar-label">Total Previsto em ${escapeHtml(ccState.mesCronograma)} (${detRows.length} parcelas)</span>
          <span class="total-bar-value val-neg">${escapeHtml(fmtMoney(totalMes))}</span>
        </div>
      </div>
    `;
    subRoot.querySelector("#cc-mes-cron")?.addEventListener("change", (e) => {
      ccState.mesCronograma = e.target.value;
      reload();
    });
    renderDataGrid(
      subRoot.querySelector("#cc-cron-grid"),
      [
        { title: "Compra", field: "nome_base", minWidth: 200 },
        { title: "Parcela", field: "parcela_formatada", width: 100 },
        { title: "Categoria", field: "categoria", width: 140 },
        { title: "Conta", field: "conta", width: 130 },
        { title: "Valor", field: "valor", hozAlign: "right", formatter: moneyFormatter },
      ],
      detRows,
      {
        mobileCard: {
          titleField: "nome_base",
          subtitleField: "parcela_formatada",
          badgeField: "categoria",
          highlightField: "valor",
          highlightClass: () => "val-neg",
        },
      }
    );
  } else if (ccState.subtab === "historico_quitadas") {
    subRoot.innerHTML = `<div class="card"><h3>🏁 Histórico de Compras Quitadas</h3><div id="cc-quit-grid"></div></div>`;
    renderDataGrid(
      subRoot.querySelector("#cc-quit-grid"),
      [
        { title: "Compra", field: "nome_base", minWidth: 200 },
        { title: "Categoria", field: "categoria", width: 150 },
        { title: "Conta", field: "conta", width: 130 },
        { title: "Parcelas", field: "progresso", width: 110 },
        { title: "Valor Parcela", field: "valor_parcela", hozAlign: "right", formatter: moneyFormatter },
        { title: "Quitado em", field: "mes_termino", width: 110 },
      ],
      data.compras_quitadas || [],
      {
        mobileCard: {
          titleField: "nome_base",
          subtitleField: "mes_termino",
          badgeField: "categoria",
          highlightField: "valor_parcela",
        },
      }
    );
  } else if (ccState.subtab === "glossario") {
    subRoot.innerHTML = GLOSSARY_GROUPS.map(
      (g) => `
      <div class="card">
        <h3>${escapeHtml(g.title)}</h3>
        <p class="status-caption" style="margin-bottom: 14px;">${escapeHtml(g.subtitle)}</p>
        <div class="grid-2">
          ${g.items
            .map(
              (item) => `
            <div class="glossary-item">
              <div class="glossary-item-title">${escapeHtml(item.name)}</div>
              <p class="glossary-item-desc">${escapeHtml(item.desc)}</p>
              ${renderFormulaHtml(item)}
              <p class="glossary-item-interp">💡 <strong>Interpretação:</strong> ${escapeHtml(item.interp)}</p>
            </div>
          `
            )
            .join("")}
        </div>
      </div>
    `
    ).join("");
  }
}
