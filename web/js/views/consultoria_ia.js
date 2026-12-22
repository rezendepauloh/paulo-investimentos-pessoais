/**
 * View: 🤖 Consultoria Estratégica com Inteligência Artificial (Google Gemini)
 * Paridade funcional com `src/tabs/consultoria_ia.py` usando Marked.js + Sanitizer/DOMPurify offline.
 */

import { apiFetch } from "../api.js";
import { escapeHtml, renderSafeMarkdown } from "../format.js";

let lastReportMarkdown = "";
let lastGeneratedAt = "";

export async function renderConsultoriaIAView({ root, sidebar, showToast, updateModeBadge }) {
  root.innerHTML = `<div class="card"><p class="muted">⏳ Verificando status do Google Gemini...</p></div>`;

  let status;
  try {
    status = await apiFetch("/api/consultoria-ia/status");
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao verificar Consultoria IA: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(status.effective_use_mock));

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>🤖 Consultoria IA</h3>
      <p class="status-caption">
        Google Gemini: <strong>${status.gemini_configured ? "🟢 Configurado" : "🟡 Não configurado"}</strong>
      </p>
      <p class="status-caption">Ativos em custódia: <strong>${escapeHtml(status.holdings_count ?? 0)}</strong></p>
      <p class="status-caption">Ordens no histórico: <strong>${escapeHtml(status.orders_count ?? 0)}</strong></p>
    </div>
    <div class="sidebar-section">
      <h3>💡 Dica</h3>
      <p class="status-caption">
        Você pode atualizar a chave <code>GEMINI_API_KEY</code> na aba <strong>⚙️ Configurações do Sistema</strong> sem reiniciar o container.
      </p>
    </div>
  `;

  root.innerHTML = `
    <div class="card">
      <h3>🤖 Consultoria Estratégica com Inteligência Artificial</h3>
      <p class="muted">
        O assistente analisa os ativos da sua carteira, o histórico de ordens e o fluxo de caixa do seu orçamento
        para gerar um diagnóstico completo e recomendações didáticas de rebalanceamento.
      </p>
      <div class="alert alert-info" style="margin-top: 12px;">
        🧠 A IA do Gemini avalia receitas vs despesas, taxa de poupança, dividendos passivos e distribuição de ativos.
      </div>
      <div class="btn-row">
        <button id="ia-run-btn" type="button" class="btn btn-primary">
          🚀 Solicitar Diagnóstico da Inteligência Artificial
        </button>
        <button id="ia-copy-btn" type="button" class="btn ${lastReportMarkdown ? "" : "hidden"}">
          📋 Copiar Parecer (Markdown)
        </button>
      </div>
    </div>

    <div id="ia-report-card" class="card ${lastReportMarkdown ? "" : "hidden"}">
      <div class="section-header-row">
        <h3>📋 Diagnóstico Personalizado do Gemini</h3>
        <span id="ia-generated-at" class="muted" style="font-size: 12.5px;">${
          lastGeneratedAt ? `Gerado em ${escapeHtml(lastGeneratedAt)}` : ""
        }</span>
      </div>
      <div id="ia-report-body" class="markdown-body"></div>
    </div>
  `;

  const reportBody = root.querySelector("#ia-report-body");
  if (lastReportMarkdown && reportBody) {
    renderSafeMarkdown(reportBody, lastReportMarkdown);
  }

  const runBtn = root.querySelector("#ia-run-btn");
  const copyBtn = root.querySelector("#ia-copy-btn");
  const reportCard = root.querySelector("#ia-report-card");
  const genAtEl = root.querySelector("#ia-generated-at");

  runBtn?.addEventListener("click", async () => {
    runBtn.disabled = true;
    const origText = runBtn.textContent;
    runBtn.textContent = "⏳ Analisando sua carteira com Google Gemini...";
    try {
      const res = await apiFetch("/api/consultoria-ia/analyze", { method: "POST" });
      lastReportMarkdown = res.markdown || "";
      lastGeneratedAt = res.generated_at || "";
      reportCard.classList.remove("hidden");
      copyBtn.classList.remove("hidden");
      if (genAtEl) genAtEl.textContent = lastGeneratedAt ? `Gerado em ${lastGeneratedAt}` : "";
      renderSafeMarkdown(reportBody, lastReportMarkdown);
      showToast("Diagnóstico da IA concluído!", "success");
    } catch (err) {
      showToast(`Erro ao solicitar diagnóstico da IA: ${err.message}`, "error");
    } finally {
      runBtn.disabled = false;
      runBtn.textContent = origText;
    }
  });

  copyBtn?.addEventListener("click", async () => {
    if (!lastReportMarkdown) return;
    try {
      await navigator.clipboard.writeText(lastReportMarkdown);
      showToast("Parecer copiado para a área de transferência!", "success");
    } catch {
      showToast("Não foi possível copiar automaticamente.", "warning");
    }
  });
}
