/**
 * View: ⚙️ Configurações do Sistema & Conexões
 * Paridade funcional e visual 1:1 com `src/tabs/configuracoes.py`.
 */

import { apiFetch } from "../api.js";
import { escapeHtml } from "../format.js";
import { clearAllOfflineData, getOfflineSnapshotCount } from "../offline-db.js";

const cfgState = {
  subtab: "fonte",
  logCategory: "all",
  logLevel: "ALL",
  logSearch: "",
  logLimit: 200,
};

const CFG_SUBTABS = [
  { id: "fonte", label: "🗄️ Fonte de Dados" },
  { id: "sync", label: "🔄 Sincronização & Persistência" },
  { id: "offline", label: "📡 Dados Offline (PWA)" },
  { id: "logs", label: "📋 Logs do Sistema" },
];

export async function renderConfiguracoesView({ root, sidebar, showToast, updateModeBadge, subtab }) {
  if (subtab && CFG_SUBTABS.some((s) => s.id === subtab)) {
    cfgState.subtab = subtab;
  }
  root.innerHTML = `
    <div class="card">
      <p class="muted">⏳ Carregando configurações e diagnósticos do sistema...</p>
    </div>
  `;

  let status;
  try {
    status = await apiFetch("/api/config/status");
  } catch (err) {
    root.innerHTML = `
      <div class="alert alert-danger">
        ❌ Não foi possível carregar as configurações: ${escapeHtml(err.message)}
      </div>
    `;
    return;
  }

  updateModeBadge(Boolean(status.use_mock));
  const offlineCount = await getOfflineSnapshotCount();

  // Sidebar contextual da aba Configurações
  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>🗄️ Modo de Dados Ativo</h3>
      <p class="status-caption">
        ${status.use_mock ? "🟡 Modo Demonstração (Dados Simulados)" : "🟢 Dados Reais (Google Sheets / SQLite)"}
      </p>
    </div>
    <div class="sidebar-section">
      <h3>🏦 API Banco Central (BCB)</h3>
      <p class="status-caption">CDI: <strong>${escapeHtml(status.bcb_status?.cdi || "OK")}</strong></p>
      <p class="status-caption">IPCA: <strong>${escapeHtml(status.bcb_status?.ipca || "OK")}</strong></p>
    </div>
    <div class="sidebar-section">
      <h3>📡 PWA Offline</h3>
      <p class="status-caption">
        Snapshots salvos no dispositivo: <strong id="sidebar-offline-count">${offlineCount}</strong>
      </p>
      <p class="status-caption">
        Bibliotecas locais: <strong>${status.vendor_ready ? "✅ Zero CDN" : "⚠️ Pendente"}</strong>
      </p>
      <button id="btn-clear-offline-cache" type="button" class="btn full-width" style="margin-top: 10px;">
        🧹 Limpar Cache Offline do Navegador
      </button>
    </div>
  `;

  const diagRowsHtml = (status.diagnostics || [])
    .map(
      (row) => `
      <tr>
        <td class="cell-card-title"><strong>${escapeHtml(row.item)}</strong></td>
        <td class="mono" data-label="Status / Valor">${escapeHtml(row.value)}</td>
      </tr>
    `
    )
    .join("");

  const subtabsHtml = CFG_SUBTABS.map(
    (s) =>
      `<button type="button" class="subtab-btn ${cfgState.subtab === s.id ? "active" : ""}" data-subtab="${s.id}" role="tab">${s.label}</button>`
  ).join("");

  root.innerHTML = `
    <div class="subtabs" role="tablist">${subtabsHtml}</div>
    <div id="cfg-subroot"></div>
  `;

  root.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      cfgState.subtab = btn.dataset.subtab;
      renderConfiguracoesView({ root, sidebar, showToast, updateModeBadge });
    });
  });

  const subRoot = root.querySelector("#cfg-subroot");
  if (cfgState.subtab === "logs") {
    subRoot.innerHTML = `
      <div class="card">
        <div class="section-header-row">
          <div>
            <h3>📋 Logs do Sistema (com Redação de Segredos)</h3>
            <p class="status-caption">Filtre por categoria, nível ou texto para diagnosticar erros e copiar para análise.</p>
          </div>
          <div class="btn-row btn-row-auto">
            <button id="log-copy-btn" type="button" class="btn">📋 Copiar Logs</button>
            <button id="log-refresh-btn" type="button" class="btn btn-primary">🔄 Atualizar</button>
          </div>
        </div>
        <div class="grid-4" style="margin-bottom: 12px;">
          <div class="form-group" style="margin: 0;">
            <label for="log-cat">Categoria</label>
            <select id="log-cat"><option value="all">Todas</option></select>
          </div>
          <div class="form-group" style="margin: 0;">
            <label for="log-lvl">Nível</label>
            <select id="log-lvl">
              <option value="ALL" ${cfgState.logLevel === "ALL" ? "selected" : ""}>Todos</option>
              <option value="ERROR" ${cfgState.logLevel === "ERROR" ? "selected" : ""}>ERROR</option>
              <option value="WARNING" ${cfgState.logLevel === "WARNING" ? "selected" : ""}>WARNING</option>
              <option value="INFO" ${cfgState.logLevel === "INFO" ? "selected" : ""}>INFO</option>
              <option value="DEBUG" ${cfgState.logLevel === "DEBUG" ? "selected" : ""}>DEBUG</option>
            </select>
          </div>
          <div class="form-group" style="margin: 0;">
            <label for="log-limit">Linhas</label>
            <select id="log-limit">
              <option value="100" ${cfgState.logLimit === 100 ? "selected" : ""}>100</option>
              <option value="200" ${cfgState.logLimit === 200 ? "selected" : ""}>200</option>
              <option value="500" ${cfgState.logLimit === 500 ? "selected" : ""}>500</option>
            </select>
          </div>
          <div class="form-group" style="margin: 0;">
            <label for="log-search">Buscar</label>
            <input id="log-search" type="text" value="${escapeHtml(cfgState.logSearch)}" placeholder="Filtrar texto..." />
          </div>
        </div>
        <div id="log-stats" class="status-caption" style="margin-bottom: 10px;">⏳ Carregando logs...</div>
        <div id="log-viewer" class="log-viewer mono"></div>
      </div>
    `;

    let lastLogLines = [];
    const loadLogs = async () => {
      const qs = new URLSearchParams({
        category: cfgState.logCategory,
        level: cfgState.logLevel,
        search: cfgState.logSearch,
        limit: String(cfgState.logLimit),
      });
      try {
        const res = await apiFetch(`/api/config/logs?${qs.toString()}`, { offlineCache: false });
        const catSel = subRoot.querySelector("#log-cat");
        if (catSel && res.categories?.length) {
          catSel.innerHTML = [
            `<option value="all" ${cfgState.logCategory === "all" ? "selected" : ""}>Todas</option>`,
            ...res.categories.map(
              (c) => `<option value="${escapeHtml(c)}" ${cfgState.logCategory === c ? "selected" : ""}>${escapeHtml(c)}</option>`
            ),
          ].join("");
        }
        const c = res.counts || {};
        subRoot.querySelector("#log-stats").innerHTML = `
          Exibindo <strong>${res.total ?? 0}</strong> linha(s) &nbsp;|&nbsp;
          <span class="log-badge-error">ERROR: ${c.ERROR ?? 0}</span> &nbsp;
          <span class="log-badge-warning">WARNING: ${c.WARNING ?? 0}</span> &nbsp;
          <span class="log-badge-info">INFO: ${c.INFO ?? 0}</span> &nbsp;
          <span class="log-badge-debug">DEBUG: ${c.DEBUG ?? 0}</span>
        `;
        const entries = res.entries || [];
        lastLogLines = entries.map((e) => e.message);
        const viewer = subRoot.querySelector("#log-viewer");
        if (!entries.length) {
          viewer.innerHTML = `<div class="muted" style="padding: 12px;">Nenhum log encontrado para os filtros selecionados.</div>`;
        } else {
          viewer.innerHTML = entries
            .map((e) => {
              const lvl = (e.level || "INFO").toLowerCase();
              const isSuccess = /sucesso|conclu[ií]d|200 ok/i.test(e.message);
              const cls = lvl === "error" ? "log-error" : lvl === "warning" ? "log-warning" : isSuccess ? "log-success" : lvl === "debug" ? "log-debug" : "log-info";
              return `<div class="log-line ${cls}" title="${escapeHtml(e.file)}">${escapeHtml(e.message)}</div>`;
            })
            .join("");
          viewer.scrollTop = viewer.scrollHeight;
        }
      } catch (err) {
        subRoot.querySelector("#log-viewer").innerHTML = `<div class="log-line log-error">Erro ao carregar logs: ${escapeHtml(err.message)}</div>`;
      }
    };

    subRoot.querySelector("#log-cat")?.addEventListener("change", (e) => { cfgState.logCategory = e.target.value; loadLogs(); });
    subRoot.querySelector("#log-lvl")?.addEventListener("change", (e) => { cfgState.logLevel = e.target.value; loadLogs(); });
    subRoot.querySelector("#log-limit")?.addEventListener("change", (e) => { cfgState.logLimit = Number(e.target.value); loadLogs(); });
    subRoot.querySelector("#log-search")?.addEventListener("input", (e) => { cfgState.logSearch = e.target.value; loadLogs(); });
    subRoot.querySelector("#log-refresh-btn")?.addEventListener("click", loadLogs);
    subRoot.querySelector("#log-copy-btn")?.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(lastLogLines.join("\n"));
        showToast("Logs copiados para a área de transferência!", "success");
      } catch (_) {
        showToast("Não foi possível copiar automaticamente.", "warning");
      }
    });
    await loadLogs();
    return;
  }

  if (cfgState.subtab === "offline") {
    subRoot.innerHTML = `
      <div class="card">
        <h3>📡 Dados Offline &amp; Armazenamento Local (PWA)</h3>
        <p class="status-caption" style="margin-bottom: 14px;">
          Esta aplicação funciona 100% offline com Service Worker, IndexedDB e bibliotecas locais (zero CDNs).
        </p>
        <div class="grid-2" style="margin-bottom: 16px;">
          <div class="diag-card">
            <div class="diag-card-title">Snapshots Salvos no Dispositivo</div>
            <div class="diag-card-value" id="cfg-offline-count">${offlineCount}</div>
            <div class="diag-card-msg">Respostas de API armazenadas no IndexedDB para consulta sem internet.</div>
          </div>
          <div class="diag-card">
            <div class="diag-card-title">Bibliotecas Frontend Locais</div>
            <div class="diag-card-value">${status.vendor_ready ? "✅ Zero CDN" : "⚠️ Pendente"}</div>
            <div class="diag-card-msg">Plotly, Tabulator, Marked, DOMPurify e fontes WOFF2 em <code>web/vendor/</code>.</div>
          </div>
        </div>
        <button id="btn-clear-offline-cache-tab" type="button" class="btn btn-primary">
          🧹 Limpar Cache Offline do Navegador
        </button>
      </div>
    `;
    subRoot.querySelector("#btn-clear-offline-cache-tab")?.addEventListener("click", async () => {
      await clearAllOfflineData();
      const elTab = subRoot.querySelector("#cfg-offline-count");
      if (elTab) elTab.textContent = "0";
      const elSide = sidebar.querySelector("#sidebar-offline-count");
      if (elSide) elSide.textContent = "0";
      showToast("Cache offline local (IndexedDB + Cache API) limpo com sucesso!", "success");
    });
    return;
  }

  if (cfgState.subtab === "sync") {
    subRoot.innerHTML = `
      <div class="card">
        <h3>🔄 Sincronização &amp; Persistência Local</h3>
        <div id="last-sync-box" class="alert alert-info">
          🕒 <strong>Última sincronização completa:</strong>
          ${escapeHtml(status.last_sync || "Nunca sincronizado")}
        </div>
        <div class="btn-row" style="margin-bottom: 10px;">
          <button id="btn-sync-sheets" type="button" class="btn btn-primary">
            🔄 Sincronizar Google Sheets
          </button>
          <button id="btn-sync-fundamentalista" type="button" class="btn">
            📊 Sincronizar Fundamentalista
          </button>
        </div>
        <button id="btn-clear-cache" type="button" class="btn full-width">
          🧹 Limpar Cache em Memória da API
        </button>
        <div class="card-divider"></div>
        <h3>🖥️ Diagnóstico do Sistema</h3>
        <div class="data-table-wrap has-cards">
          <table class="data-table responsive-cards">
            <thead>
              <tr><th>Item</th><th>Status / Valor</th></tr>
            </thead>
            <tbody>${diagRowsHtml}</tbody>
          </table>
        </div>
      </div>
    `;
  } else {
    subRoot.innerHTML = `
      <div class="card">
        <h3>🗄️ Fonte de Dados</h3>
        <p class="status-caption" style="margin-bottom: 12px;">
          Alterne entre visualização de demonstração e dados reais sincronizados das suas planilhas.
        </p>
        <div class="radio-stack" role="radiogroup" aria-label="Modo de Operação">
          <label class="radio-option">
            <input type="radio" name="data-mode" value="mock" ${status.use_mock ? "checked" : ""} />
            <span>Modo Demonstração (Dados Simulados)</span>
          </label>
          <label class="radio-option">
            <input type="radio" name="data-mode" value="real" ${!status.use_mock ? "checked" : ""} />
            <span>Dados Reais (Google Sheets / SQLite)</span>
          </label>
        </div>
        <div class="card-divider"></div>
        <h3>🤖 Inteligência Artificial (Google Gemini)</h3>
        <form id="gemini-key-form">
          <div class="form-group">
            <label for="gemini-key-input">Sobrescrever Chave de API do Gemini (sessão atual):</label>
            <input
              id="gemini-key-input"
              type="password"
              autocomplete="off"
              placeholder="•••••••• (preencha apenas para substituir a chave ativa)"
            />
          </div>
          <button type="submit" class="btn">💾 Atualizar Chave na Sessão</button>
        </form>
        <p id="gemini-status-caption" class="status-caption">
          ${
            status.gemini_configured
              ? "🟢 Chave de API configurada."
              : "🟡 Nenhuma chave configurada. As abas de IA utilizarão respostas de aviso."
          }
        </p>
        <div class="card-divider"></div>
        <h3>🏦 Conexão Open Finance (Pluggy)</h3>
        <p class="status-caption">
          ${
            status.pluggy_configured
              ? "🟢 Credenciais Pluggy detectadas no ambiente <code>.env</code>."
              : "⚪ Credenciais Pluggy não configuradas no <code>.env</code>. Configure <code>PLUGGY_CLIENT_ID</code> e <code>PLUGGY_CLIENT_SECRET</code> para ativar."
          }
        </p>
      </div>
    `;
  }

  // 1. Alternância Modo Demonstração vs Real
  root.querySelectorAll('input[name="data-mode"]').forEach((radio) => {
    radio.addEventListener("change", async (ev) => {
      const useMock = ev.target.value === "mock";
      try {
        await apiFetch("/api/config/mode", {
          method: "POST",
          body: { use_mock: useMock },
        });
        updateModeBadge(useMock);
        showToast(
          `Fonte de dados alterada para ${useMock ? "Modo Demonstração" : "Dados Reais (Google Sheets / SQLite)"}.`,
          "success"
        );
        await renderConfiguracoesView({ root, sidebar, showToast, updateModeBadge });
      } catch (err) {
        showToast(`Erro ao alterar modo de dados: ${err.message}`, "error");
      }
    });
  });

  // 2. Atualização da chave Gemini na sessão
  const geminiForm = root.querySelector("#gemini-key-form");
  geminiForm?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const input = root.querySelector("#gemini-key-input");
    const apiKey = (input?.value || "").trim();
    if (!apiKey) {
      showToast("Informe uma chave válida do Google Gemini.", "warning");
      return;
    }
    try {
      const res = await apiFetch("/api/config/gemini-key", {
        method: "POST",
        body: { api_key: apiKey },
      });
      if (input) input.value = "";
      const caption = root.querySelector("#gemini-status-caption");
      if (caption) caption.textContent = "🟢 Chave de API configurada.";
      showToast(res.message || "Chave Gemini atualizada!", "success");
    } catch (err) {
      showToast(`Erro ao atualizar chave Gemini: ${err.message}`, "error");
    }
  });

  // 3. Sincronizar Google Sheets (em segundo plano via SSE)
  const btnSyncSheets = root.querySelector("#btn-sync-sheets");
  btnSyncSheets?.addEventListener("click", async () => {
    btnSyncSheets.disabled = true;
    try {
      const res = await apiFetch("/api/tasks/sync-sheets", { method: "POST" });
      showToast(
        res.started
          ? "Sincronização do Google Sheets iniciada em segundo plano (acompanhe no banner superior)."
          : "Sincronização do Google Sheets já está em andamento.",
        "success"
      );
    } catch (err) {
      showToast(`Erro ao iniciar sincronização: ${err.message}`, "error");
    } finally {
      btnSyncSheets.disabled = false;
    }
  });

  // 4. Sincronizar Fundamentalista (em segundo plano via SSE)
  const btnSyncFund = root.querySelector("#btn-sync-fundamentalista");
  btnSyncFund?.addEventListener("click", async () => {
    btnSyncFund.disabled = true;
    try {
      const res = await apiFetch("/api/tasks/sync-fundamentalista", { method: "POST" });
      showToast(
        res.started
          ? "Atualização fundamentalista iniciada em segundo plano."
          : "Atualização fundamentalista já está em andamento.",
        "success"
      );
    } catch (err) {
      showToast(`Erro ao iniciar atualização fundamentalista: ${err.message}`, "error");
    } finally {
      btnSyncFund.disabled = false;
    }
  });

  // 5. Limpar Cache em Memória da API
  const btnClearCache = root.querySelector("#btn-clear-cache");
  btnClearCache?.addEventListener("click", async () => {
    btnClearCache.disabled = true;
    try {
      const res = await apiFetch("/api/config/clear-cache", { method: "POST" });
      showToast(res.message || "Cache limpo com sucesso!", "success");
    } catch (err) {
      showToast(`Erro ao limpar cache: ${err.message}`, "error");
    } finally {
      btnClearCache.disabled = false;
    }
  });

  // 6. Limpar Cache Offline do Navegador
  const btnClearOffline = sidebar.querySelector("#btn-clear-offline-cache");
  btnClearOffline?.addEventListener("click", async () => {
    await clearAllOfflineData();
    const elCount = sidebar.querySelector("#sidebar-offline-count");
    if (elCount) elCount.textContent = "0";
    showToast("Cache offline local (IndexedDB + Cache API) limpo com sucesso!", "success");
  });
}
