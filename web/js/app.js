/**
 * Controlador Principal SPA / PWA — Paulo Finanças & Investimentos.
 * Gerencia autenticação Fail-Closed, roteamento ?tab=&subtab=, menu popover acessível,
 * sidebar contextual recolhível, SSE de tarefas assíncronas e Service Worker PWA.
 */

import {
  apiFetch,
  onOfflineSnapshot,
  onUnauthorized,
  openTasksStream,
  setCsrfToken,
} from "./api.js";
import { escapeHtml, formatDateTime } from "./format.js";
import { clearAllOfflineData } from "./offline-db.js";
import { renderCartaoCreditoView } from "./views/cartao_credito.js";
import { renderConfiguracoesView } from "./views/configuracoes.js";
import { renderConsultoriaIAView } from "./views/consultoria_ia.js";
import { renderDesempenhoView } from "./views/desempenho.js";
import { renderEditorPlanilhasView } from "./views/editor_planilhas.js";
import { renderExtratosView } from "./views/extratos.js";
import { renderFundamentalistaView } from "./views/fundamentalista.js";
import { renderImportarGastosView } from "./views/importar_gastos.js";
import { renderMuralFinanceiroView } from "./views/mural_financeiro.js";
import { renderVisaoGeralView } from "./views/visao_geral.js";

const PAGE_HEADER_INFO = {
  visao_geral: {
    title: "📊 Visão Geral do Patrimônio & Orçamento",
    subtitle:
      "Consolidação automática de investimentos, patrimônio líquido, distribuição de ativos e fluxo de caixa mensal.",
    phase: "Fase 2",
  },
  mural_financeiro: {
    title: "🏠 Mural Financeiro da Casa",
    subtitle:
      "Acompanhamento mensal objetivo de entradas, saídas, categorias e saldo acumulado linha a linha.",
    phase: "Fase 2",
  },
  desempenho: {
    title: "📈 Desempenho Histórico & Benchmarks",
    subtitle:
      "Evolução da rentabilidade ponderada no tempo (TWR) e comparação com CDI, IPCA, Ibovespa e S&P 500.",
    phase: "Fase 3",
  },
  extratos: {
    title: "📑 Extratos Detalhados & Histórico de Ordens",
    subtitle:
      "Consulta granular e filtragem avançada de receitas, despesas, dividendos e operações de compra e venda.",
    phase: "Fase 2",
  },
  cartao_credito: {
    title: "💳 Controle de Parcelas & Cartão de Crédito",
    subtitle:
      "Previsão de fluxo de caixa futuro, acompanhamento de compras parceladas e alívio de limite por quitação.",
    phase: "Fase 2",
  },
  fundamentalista: {
    title: "🔍 Análise Fundamentalista & Demonstrativos",
    subtitle:
      "Consulta histórica de Balanço Patrimonial, DRE e Fluxo de Caixa para ações e análise de proventos para FIIs.",
    phase: "Fase 3",
  },
  consultoria_ia: {
    title: "🤖 Consultoria Estratégica com Inteligência Artificial",
    subtitle:
      "Diagnóstico inteligente de risco, diversificação de carteira e sugestões de rebalanceamento por IA.",
    phase: "Fase 3",
  },
  importar_gastos: {
    title: "📥 Ingestão Inteligente & Conciliação de Gastos",
    subtitle:
      "Importação híbrida de comprovantes/faturas (OCR Gemini Vision), extratos (.OFX / .CSV) e Open Finance.",
    phase: "Fase 4",
  },
  editor_planilhas: {
    title: "📝 Editor de Dados das Planilhas & SQLite",
    subtitle:
      "Gestão direta, edição, inclusão e exclusão de registros com sincronização bidirecional em tempo real.",
    phase: "Fase 4",
  },
  configuracoes: {
    title: "⚙️ Configurações do Sistema & Conexões",
    subtitle:
      "Gerenciamento de credenciais, fontes de dados, sincronizações de planilhas e diagnósticos da aplicação.",
    phase: "Fase 1 (Ativa)",
  },
};

const state = {
  currentTab: "visao_geral",
  authRequired: true,
  sse: null,
};

// Elementos do DOM
const els = {
  authGate: document.getElementById("auth-gate"),
  authConfigAlert: document.getElementById("auth-config-alert"),
  loginForm: document.getElementById("login-form"),
  loginPassword: document.getElementById("login-password"),
  loginError: document.getElementById("login-error"),
  loginSubmit: document.getElementById("login-submit"),
  appShell: document.getElementById("app-shell"),
  pageTitle: document.getElementById("page-title"),
  pageSubtitle: document.getElementById("page-subtitle"),
  titleRow: document.querySelector(".title-row"),
  appVersion: document.getElementById("app-version"),
  dataModeBadge: document.getElementById("data-mode-badge"),
  netStatus: document.getElementById("net-status"),
  clock: document.getElementById("clock"),
  offlineBanner: document.getElementById("offline-banner"),
  topbar: document.querySelector(".topbar"),
  topbarRight: document.querySelector(".topbar-right"),
  menuDropdownWrap: document.querySelector(".menu-dropdown-wrap"),
  menuBtn: document.getElementById("menu-dropdown-btn"),
  menuPanel: document.getElementById("menu-dropdown-panel"),
  menuBackdrop: document.getElementById("menu-backdrop"),
  mobileBottomNav: document.getElementById("mobile-bottom-nav"),
  mobileMoreBtn: document.getElementById("mobile-more-btn"),
  logoutBtn: document.getElementById("logout-btn"),
  sidebarToggle: document.getElementById("sidebar-toggle"),
  sidebarCloseBtn: document.getElementById("sidebar-close-btn"),
  sidebar: document.getElementById("sidebar"),
  sidebarBackdrop: document.getElementById("sidebar-backdrop"),
  sidebarContent: document.getElementById("sidebar-content"),
  viewRoot: document.getElementById("view-root"),
  tasksBanner: document.getElementById("async-tasks-banner"),
  tasksSummary: document.getElementById("async-tasks-summary"),
  tasksBody: document.getElementById("async-tasks-body"),
  toastContainer: document.getElementById("toast-container"),
  dialog: document.getElementById("app-dialog"),
  dialogClose: document.getElementById("app-dialog-close"),
};

export function showToast(message, type = "info") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.textContent = message;
  els.toastContainer.appendChild(toast);
  setTimeout(() => toast.remove(), 4200);
}

function updateModeBadge(isMock) {
  els.dataModeBadge.classList.toggle("hidden", !isMock);
}

function updateConnectivityUI() {
  const online = navigator.onLine;
  els.netStatus.textContent = online ? "● Online" : "● Offline";
  els.netStatus.classList.toggle("online", online);
  els.netStatus.classList.toggle("offline", !online);
  if (online) {
    els.offlineBanner.classList.add("hidden");
  } else {
    els.offlineBanner.classList.remove("hidden");
  }
}

const MOBILE_QUICK_TABS = new Set(["visao_geral", "mural_financeiro", "extratos", "cartao_credito"]);
const isPhoneViewport = () => window.matchMedia("(max-width: 640px)").matches;
const isTabletOrMobile = () => window.matchMedia("(max-width: 1024px)").matches;

function syncBodyScrollLock() {
  const sidebarOpenMobile = isTabletOrMobile() && !els.sidebar.classList.contains("collapsed");
  const menuOpenMobile = isPhoneViewport() && !els.menuPanel.classList.contains("hidden");
  document.body.classList.toggle("drawer-open", sidebarOpenMobile || menuOpenMobile);
}

function syncMenuPanelHost() {
  if (!els.menuPanel || !els.menuDropdownWrap || !els.appShell) return;
  // Evita que backdrop-filter da .topbar crie containing block para position: fixed no mobile
  if (isPhoneViewport()) {
    if (els.menuPanel.parentElement !== els.appShell) {
      els.appShell.appendChild(els.menuPanel);
    }
  } else if (els.menuPanel.parentElement !== els.menuDropdownWrap) {
    els.menuDropdownWrap.appendChild(els.menuPanel);
    els.menuBackdrop?.classList.add("hidden");
  }
}

function closeMenu(restoreFocus = false) {
  els.menuPanel.classList.add("hidden");
  els.menuBtn.setAttribute("aria-expanded", "false");
  els.mobileMoreBtn?.setAttribute("aria-expanded", "false");
  els.menuBackdrop?.classList.add("hidden");
  syncBodyScrollLock();
  if (restoreFocus) {
    if (isPhoneViewport() && els.mobileMoreBtn) {
      els.mobileMoreBtn.focus();
    } else {
      els.menuBtn.focus();
    }
  }
}

function openMenu(focusFirst = false) {
  syncMenuPanelHost();
  if (isPhoneViewport() && !els.sidebar.classList.contains("collapsed")) {
    els.sidebar.classList.add("collapsed");
    els.sidebarToggle.setAttribute("aria-expanded", "false");
    els.sidebarBackdrop.classList.add("hidden");
  }
  els.menuPanel.classList.remove("hidden");
  els.menuBtn.setAttribute("aria-expanded", "true");
  els.mobileMoreBtn?.setAttribute("aria-expanded", "true");
  if (isPhoneViewport()) {
    els.menuBackdrop?.classList.remove("hidden");
  }
  syncBodyScrollLock();
  if (focusFirst) {
    const first = els.menuPanel.querySelector(".menu-item");
    first?.focus();
  }
}

function updateClock() {
  if (!els.clock) return;
  els.clock.textContent = new Date().toLocaleTimeString("pt-BR", {
    timeZone: "America/Campo_Grande",
    hour12: false,
  });
}

function syncClockHost() {
  if (!els.clock) return;
  if (isPhoneViewport()) {
    if (els.titleRow && els.appVersion) {
      const targetAfter = els.appVersion.nextSibling;
      if (els.clock.parentElement !== els.titleRow || els.clock !== targetAfter) {
        els.titleRow.insertBefore(els.clock, targetAfter);
      }
    }
  } else if (els.topbarRight && els.netStatus) {
    const targetAfter = els.netStatus.nextSibling;
    if (els.clock.parentElement !== els.topbarRight || els.clock !== targetAfter) {
      els.topbarRight.insertBefore(els.clock, targetAfter);
    }
  }
}

function setupMenuPopover() {
  syncMenuPanelHost();
  syncClockHost();
  window.matchMedia("(max-width: 640px)").addEventListener("change", () => {
    syncMenuPanelHost();
    syncClockHost();
    if (!isPhoneViewport()) {
      els.menuBackdrop?.classList.add("hidden");
    }
    syncBodyScrollLock();
  });

  const toggleMenu = (ev) => {
    ev.stopPropagation();
    const isHidden = els.menuPanel.classList.contains("hidden");
    if (isHidden) openMenu(false);
    else closeMenu(false);
  };

  els.menuBtn.addEventListener("click", toggleMenu);
  els.mobileMoreBtn?.addEventListener("click", toggleMenu);
  els.menuBackdrop?.addEventListener("click", () => closeMenu(false));

  els.menuBtn.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      openMenu(true);
    }
  });

  els.menuPanel.addEventListener("keydown", (ev) => {
    const items = Array.from(els.menuPanel.querySelectorAll(".menu-item"));
    const idx = items.indexOf(document.activeElement);
    if (ev.key === "Escape") {
      ev.preventDefault();
      closeMenu(true);
    } else if (ev.key === "ArrowDown") {
      ev.preventDefault();
      items[(idx + 1 + items.length) % items.length]?.focus();
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      items[(idx - 1 + items.length) % items.length]?.focus();
    } else if (ev.key === "Home") {
      ev.preventDefault();
      items[0]?.focus();
    } else if (ev.key === "End") {
      ev.preventDefault();
      items[items.length - 1]?.focus();
    } else if (ev.key === "Tab") {
      closeMenu(false);
    }
  });

  document.addEventListener("click", (ev) => {
    if (
      !els.menuPanel.contains(ev.target) &&
      ev.target !== els.menuBtn &&
      !els.mobileMoreBtn?.contains(ev.target)
    ) {
      closeMenu(false);
    }
  });

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.tab;
      closeMenu(false);
      if (tab) navigateTo(tab);
    });
  });
}

function setupTopbarObserver() {
  if (!els.topbar || typeof ResizeObserver === "undefined") return;
  const applyHeight = () => {
    const h = Math.ceil(els.topbar.getBoundingClientRect().height);
    if (h > 0) {
      document.documentElement.style.setProperty("--topbar-actual-height", `${h}px`);
    }
  };
  applyHeight();
  const observer = new ResizeObserver(applyHeight);
  observer.observe(els.topbar);
}

function setupSidebar() {
  if (isTabletOrMobile()) {
    els.sidebar.classList.add("collapsed");
    els.sidebarToggle.setAttribute("aria-expanded", "false");
  }

  const toggle = (forceCollapse = null) => {
    const collapsed =
      forceCollapse !== null
        ? els.sidebar.classList.toggle("collapsed", forceCollapse)
        : els.sidebar.classList.toggle("collapsed");
    els.sidebarToggle.setAttribute("aria-expanded", String(!collapsed));
    if (isTabletOrMobile()) {
      if (!collapsed) closeMenu(false);
      els.sidebarBackdrop.classList.toggle("hidden", collapsed);
    } else {
      els.sidebarBackdrop.classList.add("hidden");
    }
    syncBodyScrollLock();
  };

  els.sidebarToggle.addEventListener("click", () => toggle());
  els.sidebarCloseBtn?.addEventListener("click", () => {
    toggle(true);
    els.sidebarToggle.focus();
  });
  els.sidebarBackdrop.addEventListener("click", () => toggle(true));

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (!els.menuPanel.classList.contains("hidden")) {
        closeMenu(true);
      } else if (isTabletOrMobile() && !els.sidebar.classList.contains("collapsed")) {
        toggle(true);
        els.sidebarToggle.focus();
      }
    }
  });

  window.matchMedia("(max-width: 1024px)").addEventListener("change", (mq) => {
    if (mq.matches) {
      els.sidebar.classList.add("collapsed");
      els.sidebarToggle.setAttribute("aria-expanded", "false");
      els.sidebarBackdrop.classList.add("hidden");
    } else {
      els.sidebar.classList.remove("collapsed");
      els.sidebarToggle.setAttribute("aria-expanded", "true");
      els.sidebarBackdrop.classList.add("hidden");
    }
    syncBodyScrollLock();
  });
}

function renderTasksBanner(snapshot, forceOpen = false) {
  const tasks = snapshot?.tasks || [];
  const activeOrRecent = tasks.filter((t) => t.running || t.status === "error");

  if (!activeOrRecent.length) {
    els.tasksBanner.classList.add("hidden");
    return;
  }

  els.tasksBanner.classList.remove("hidden");
  if (forceOpen) {
    els.tasksBanner.open = true;
  }
  const runningCount = tasks.filter((t) => t.running).length;
  els.tasksSummary.textContent =
    runningCount > 0
      ? `⏳ ${runningCount} tarefa(s) em segundo plano em andamento (tempo real via SSE)`
      : "⚠️ Última tarefa em segundo plano reportou erro";

  els.tasksBody.innerHTML = activeOrRecent
    .map(
      (task) => `
      <div style="margin-top: 10px;">
        <strong>${escapeHtml(task.title)}</strong>
        <span class="muted"> (${escapeHtml(task.status)} • ${escapeHtml(task.elapsed_seconds)}s)</span>
        <p class="status-caption">${escapeHtml(task.info)}</p>
        <pre class="task-log-box mono">${escapeHtml((task.logs || []).join("\n"))}</pre>
      </div>
    `
    )
    .join("");
}

function startTasksStream() {
  window.__updateTasksBanner = (snapshot) => renderTasksBanner(snapshot, true);
  if (state.sse) {
    state.sse.close();
    state.sse = null;
  }
  state.sse = openTasksStream(
    (snapshot) => renderTasksBanner(snapshot),
    () => {
      // EventSource reconecta automaticamente quando a rede voltar
    }
  );
}

function renderPhasePlaceholder(tabId) {
  const info = PAGE_HEADER_INFO[tabId] || PAGE_HEADER_INFO.visao_geral;
  els.sidebarContent.innerHTML = `
    <div class="sidebar-section">
      <h3>🗺️ Migração Incremental</h3>
      <p class="status-caption">
        Esta aba será migrada na <strong>${escapeHtml(info.phase)}</strong> mantendo paridade total com o painel Streamlit.
      </p>
      <button id="btn-go-config" type="button" class="btn btn-primary full-width" style="margin-top: 12px;">
        ⚙️ Abrir Configurações (Ativa)
      </button>
    </div>
  `;
  els.sidebarContent.querySelector("#btn-go-config")?.addEventListener("click", () => {
    navigateTo("configuracoes");
  });

  els.viewRoot.innerHTML = `
    <div class="card">
      <h2>${escapeHtml(info.title)}</h2>
      <p class="muted">${escapeHtml(info.subtitle)}</p>
      <div class="alert alert-info" style="margin-top: 16px;">
        🚧 <strong>Em construção (${escapeHtml(info.phase)}):</strong> o shell FastAPI + PWA Offline,
        autenticação Fail-Closed, bibliotecas 100% locais (Plotly, Tabulator, Marked, DOMPurify, fontes WOFF2),
        SSE de tarefas e a aba <strong>⚙️ Configurações do Sistema</strong> já estão operacionais!
      </div>
      <div class="btn-row">
        <button id="btn-placeholder-config" type="button" class="btn btn-primary">
          ⚙️ Ir para Configurações do Sistema
        </button>
      </div>
    </div>
  `;
  els.viewRoot.querySelector("#btn-placeholder-config")?.addEventListener("click", () => {
    navigateTo("configuracoes");
  });
}

async function navigateTo(tabId, replaceUrl = false, subtabOverride = null) {
  const resolvedTab = PAGE_HEADER_INFO[tabId] ? tabId : "visao_geral";
  const tabChanged = resolvedTab !== state.currentTab;
  state.currentTab = resolvedTab;

  const info = PAGE_HEADER_INFO[resolvedTab];
  els.pageTitle.textContent = info.title;
  els.pageSubtitle.textContent = info.subtitle;
  document.title = `${info.title} — Paulo Finanças`;

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === resolvedTab);
  });
  els.mobileMoreBtn?.classList.toggle("active", !MOBILE_QUICK_TABS.has(resolvedTab));
  if (isTabletOrMobile() && !els.sidebar.classList.contains("collapsed") && tabChanged) {
    els.sidebar.classList.add("collapsed");
    els.sidebarToggle.setAttribute("aria-expanded", "false");
    els.sidebarBackdrop.classList.add("hidden");
    syncBodyScrollLock();
  }

  const url = new URL(window.location.href);
  const currentSubtab =
    subtabOverride !== null
      ? subtabOverride
      : tabChanged && !replaceUrl
      ? ""
      : url.searchParams.get("subtab") ?? "";
  url.searchParams.set("tab", resolvedTab);
  if (subtabOverride !== null || (tabChanged && !replaceUrl)) {
    if (currentSubtab) url.searchParams.set("subtab", currentSubtab);
    else url.searchParams.delete("subtab");
  }
  if (replaceUrl) {
    history.replaceState({ tab: resolvedTab }, "", url);
  } else {
    history.pushState({ tab: resolvedTab }, "", url);
  }

  const onSubtabChange = (newSub) => {
    const u = new URL(window.location.href);
    if (newSub) u.searchParams.set("subtab", newSub);
    else u.searchParams.delete("subtab");
    history.replaceState({ tab: resolvedTab, subtab: newSub }, "", u);
  };

  const viewCtx = {
    root: els.viewRoot,
    sidebar: els.sidebarContent,
    showToast,
    updateModeBadge,
    subtab: currentSubtab,
    onSubtabChange,
  };

  if (resolvedTab === "visao_geral") {
    await renderVisaoGeralView(viewCtx);
  } else if (resolvedTab === "mural_financeiro") {
    await renderMuralFinanceiroView(viewCtx);
  } else if (resolvedTab === "desempenho") {
    await renderDesempenhoView(viewCtx);
  } else if (resolvedTab === "cartao_credito") {
    await renderCartaoCreditoView(viewCtx);
  } else if (resolvedTab === "extratos") {
    await renderExtratosView(viewCtx);
  } else if (resolvedTab === "fundamentalista") {
    await renderFundamentalistaView(viewCtx);
  } else if (resolvedTab === "consultoria_ia") {
    await renderConsultoriaIAView(viewCtx);
  } else if (resolvedTab === "importar_gastos") {
    await renderImportarGastosView(viewCtx);
  } else if (resolvedTab === "editor_planilhas") {
    await renderEditorPlanilhasView(viewCtx);
  } else if (resolvedTab === "configuracoes") {
    await renderConfiguracoesView(viewCtx);
  } else {
    renderPhasePlaceholder(resolvedTab);
  }
}

function showAuthGate(configError = "") {
  if (state.sse) {
    state.sse.close();
    state.sse = null;
  }
  els.appShell.classList.add("hidden");
  els.authGate.classList.remove("hidden");

  if (configError) {
    els.authConfigAlert.textContent = `🔒 ${configError}`;
    els.authConfigAlert.classList.remove("hidden");
    els.loginSubmit.disabled = true;
  } else {
    els.authConfigAlert.classList.add("hidden");
    els.loginSubmit.disabled = false;
    els.loginPassword.focus();
  }
}

async function showAppShell() {
  els.authGate.classList.add("hidden");
  els.appShell.classList.remove("hidden");
  els.logoutBtn.classList.toggle("hidden", !state.authRequired);

  startTasksStream();

  const urlTab = new URLSearchParams(window.location.search).get("tab");
  const initialTab = urlTab && PAGE_HEADER_INFO[urlTab] ? urlTab : "visao_geral";
  await navigateTo(initialTab, true);
}

function setupAuthForm() {
  els.loginForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    els.loginError.classList.add("hidden");
    els.loginSubmit.disabled = true;

    try {
      const res = await apiFetch("/api/auth/login", {
        method: "POST",
        body: { password: els.loginPassword.value },
      });
      if (res.csrf_token) setCsrfToken(res.csrf_token);
      els.loginPassword.value = "";
      showToast("Autenticação realizada com sucesso!", "success");
      await showAppShell();
    } catch (err) {
      els.loginError.textContent = err.message || "Falha na autenticação.";
      els.loginError.classList.remove("hidden");
    } finally {
      els.loginSubmit.disabled = false;
    }
  });

  els.logoutBtn.addEventListener("click", async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // Mesmo offline, garante limpeza local
    }
    await clearAllOfflineData();
    showToast("Sessão encerrada e cache offline financeiro limpo.", "info");
    showAuthGate();
  });
}

function registerServiceWorker() {
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {
        // Falha silenciosa em ambientes sem suporte a SW
      });
    });
  }
}

async function bootstrap() {
  registerServiceWorker();
  setupMenuPopover();
  setupSidebar();
  setupTopbarObserver();
  setupAuthForm();

  els.dialogClose?.addEventListener("click", () => els.dialog?.close());
  els.dialog?.addEventListener("click", (ev) => {
    if (ev.target === els.dialog) {
      els.dialog.close();
    }
  });

  window.addEventListener("online", updateConnectivityUI);
  window.addEventListener("offline", updateConnectivityUI);
  updateConnectivityUI();

  onUnauthorized(() => {
    showToast("Sessão expirada. Faça login novamente.", "warning");
    showAuthGate();
  });

  onOfflineSnapshot((isOfflineSnap, savedAt) => {
    if (isOfflineSnap) {
      els.offlineBanner.innerHTML = `📡 <strong>Modo Offline:</strong> exibindo snapshot local salvo em <strong>${escapeHtml(
        formatDateTime(savedAt)
      )}</strong>.`;
      els.offlineBanner.classList.remove("hidden");
    } else if (navigator.onLine) {
      els.offlineBanner.classList.add("hidden");
    }
  });

  window.addEventListener("popstate", () => {
    const tab = new URLSearchParams(window.location.search).get("tab") || "visao_geral";
    navigateTo(tab, true);
  });

  try {
    const authStatus = await apiFetch("/api/auth/status", { offlineCache: false });
    state.authRequired = Boolean(authStatus.auth_required);
    els.appVersion.textContent = `v${authStatus.version || "dev"}`;
    if (authStatus.csrf_token) setCsrfToken(authStatus.csrf_token);

    if (!authStatus.config_ok) {
      showAuthGate(authStatus.config_error);
      return;
    }

    if (authStatus.auth_required && !authStatus.authenticated) {
      showAuthGate();
      return;
    }

    await showAppShell();
  } catch (err) {
    // Se abrir offline após já autenticado/instalado, exibe shell com aviso offline
    if (!navigator.onLine) {
      state.authRequired = false;
      els.appVersion.textContent = "offline";
      await showAppShell();
    } else {
      showAuthGate(`Não foi possível conectar à API FastAPI: ${err.message}`);
    }
  }
}

updateClock();
setInterval(updateClock, 1000);
bootstrap();
