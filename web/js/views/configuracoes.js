/**
 * View: ⚙️ Configurações do Sistema & Conexões
 * Paridade funcional e visual 1:1 com `src/tabs/configuracoes.py`.
 */

import { apiFetch } from "../api.js";
import { escapeHtml } from "../format.js";
import { clearAllOfflineData, getOfflineSnapshotCount } from "../offline-db.js";

export async function renderConfiguracoesView({ root, sidebar, showToast, updateModeBadge }) {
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
        <td><strong>${escapeHtml(row.item)}</strong></td>
        <td class="mono">${escapeHtml(row.value)}</td>
      </tr>
    `
    )
    .join("");

  root.innerHTML = `
    <div class="grid-2">
      <!-- Coluna Esquerda: Fonte de Dados, Gemini, Pluggy -->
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

      <!-- Coluna Direita: Sincronização & Diagnóstico -->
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
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Item</th>
                <th>Status / Valor</th>
              </tr>
            </thead>
            <tbody>${diagRowsHtml}</tbody>
          </table>
        </div>
      </div>
    </div>
  `;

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
