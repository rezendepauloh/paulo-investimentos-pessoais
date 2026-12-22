/**
 * Cliente HTTP da API FastAPI com suporte a:
 * - Cookie HttpOnly + Double-Submit CSRF (`X-CSRF-Token`) em mutações
 * - Persistência automática de snapshots GET em IndexedDB para uso offline
 * - Canal SSE (`/api/tasks/stream`) para tarefas assíncronas em tempo real
 */

import { readSnapshot, saveSnapshot } from "./offline-db.js";

let _csrfTokenMemory = "";
let _unauthorizedHandler = null;
let _offlineBannerHandler = null;

export function setCsrfToken(token) {
  if (token) _csrfTokenMemory = String(token);
}

export function onUnauthorized(callback) {
  _unauthorizedHandler = callback;
}

export function onOfflineSnapshot(callback) {
  _offlineBannerHandler = callback;
}

function readCookie(name) {
  const prefix = `${name}=`;
  const parts = document.cookie ? document.cookie.split(";") : [];
  for (const raw of parts) {
    const item = raw.trim();
    if (item.startsWith(prefix)) {
      return decodeURIComponent(item.slice(prefix.length));
    }
  }
  return "";
}

export function getCsrfToken() {
  return readCookie("paulo_inv_csrf") || _csrfTokenMemory || "";
}

export async function apiFetch(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const isGet = method === "GET";
  const cacheable = isGet && !path.startsWith("/api/auth/") && options.offlineCache !== false;

  const headers = new Headers(options.headers || {});
  if (!isGet) {
    const csrf = getCsrfToken();
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }

  let body = options.body;
  if (body && !(body instanceof FormData) && typeof body === "object") {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }

  try {
    const resp = await fetch(path, {
      ...options,
      method,
      headers,
      body,
      credentials: "same-origin",
    });

    if (resp.status === 401 && !path.startsWith("/api/auth/")) {
      if (typeof _unauthorizedHandler === "function") {
        _unauthorizedHandler();
      }
      throw new Error("Sessão expirada ou não autenticada.");
    }

    const contentType = resp.headers.get("content-type") || "";
    const payload = contentType.includes("application/json")
      ? await resp.json()
      : await resp.text();

    if (!resp.ok) {
      const detail =
        (payload && typeof payload === "object" && payload.detail) ||
        `Erro HTTP ${resp.status}`;
      const err = new Error(detail);
      err.status = resp.status;
      throw err;
    }

    if (cacheable && typeof payload === "object") {
      saveSnapshot(path, payload);
      if (typeof _offlineBannerHandler === "function") {
        _offlineBannerHandler(false, null);
      }
    }

    return payload;
  } catch (err) {
    if (cacheable) {
      const snap = await readSnapshot(path);
      if (snap && snap.data) {
        if (typeof _offlineBannerHandler === "function") {
          _offlineBannerHandler(true, snap.savedAt);
        }
        return snap.data;
      }
    }
    throw err;
  }
}

export function openTasksStream(onSnapshot, onError) {
  if (!("EventSource" in window)) return null;
  const es = new EventSource("/api/tasks/stream");
  es.addEventListener("tasks", (ev) => {
    try {
      const data = JSON.parse(ev.data);
      onSnapshot(data);
    } catch {
      // Ignora payload malformado
    }
  });
  es.onerror = (err) => {
    if (typeof onError === "function") onError(err);
  };
  return es;
}
