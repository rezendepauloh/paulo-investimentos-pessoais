/**
 * Utilitários de formatação PT-BR, sanitização HTML e helpers de componentes visuais.
 */

const BRL_FORMATTER = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const USD_FORMATTER = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const PCT_FORMATTER = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatBRL(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) return "R$ 0,00";
  return BRL_FORMATTER.format(num);
}

export function formatUSD(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) return "US$ 0,00";
  const sign = num < 0 ? "-" : "";
  return `${sign}US$ ${USD_FORMATTER.format(Math.abs(num))}`;
}

export function formatPercent(value, showSign = false) {
  const num = Number(value);
  if (!Number.isFinite(num)) return "0,00%";
  const sign = showSign && num > 0 ? "+" : "";
  return `${sign}${PCT_FORMATTER.format(num)}%`;
}

export function formatDateTime(ts) {
  if (!ts) return "—";
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Insere HTML sanitizado usando a Sanitizer API nativa (`Element.setHTML`)
 * quando disponível, com fallback automático para DOMPurify offline (`/vendor/dompurify/purify.min.js`).
 */
export function safeSetHTML(element, rawHtml) {
  if (!element) return;
  const html = String(rawHtml || "");
  if ("setHTML" in Element.prototype && typeof element.setHTML === "function") {
    element.setHTML(html);
    return;
  }
  if (window.DOMPurify && typeof window.DOMPurify.sanitize === "function") {
    element.innerHTML = window.DOMPurify.sanitize(html, {
      USE_PROFILES: { html: true },
    });
    return;
  }
  element.textContent = html;
}

/**
 * Renderiza Markdown (ex: relatórios Gemini AI) de forma 100% segura usando Marked + safeSetHTML.
 */
export function renderSafeMarkdown(element, markdownText) {
  if (!element) return;
  const md = String(markdownText || "");
  if (window.marked && typeof window.marked.parse === "function") {
    const parsedHtml = window.marked.parse(md);
    safeSetHTML(element, parsedHtml);
  } else {
    element.textContent = md;
  }
}

export function renderMetricCard({ label, value, delta = "", positive = true }) {
  const deltaClass = positive ? "metric-delta-positive" : "metric-delta-negative";
  const deltaHtml = delta ? `<div class="${deltaClass}">${escapeHtml(delta)}</div>` : "";
  return `
    <div class="metric-card">
      <div class="metric-label">${escapeHtml(label)}</div>
      <div class="metric-value">${escapeHtml(value)}</div>
      ${deltaHtml}
    </div>
  `;
}
