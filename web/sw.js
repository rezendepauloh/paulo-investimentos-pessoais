/**
 * Service Worker PWA Offline — Paulo Investimentos Pessoais
 * - Cache-first para App Shell e bibliotecas vendored em /vendor/ (Zero CDN)
 * - Network-first com fallback offline para leituras GET da API (/api/*)
 * - Nunca faz cache de /api/auth/* ou /api/tasks/stream (SSE)
 * - Suporta limpeza de CACHE_API sob comando de logout via postMessage
 */

const CACHE_STATIC = "pinv-static-v12";
const CACHE_VENDOR = "pinv-vendor-v1";
const CACHE_API = "pinv-api-v1";

const APP_SHELL = [
  "/",
  "/manifest.webmanifest",
  "/icon.svg",
  "/css/app.css",
  "/js/app.js",
  "/js/api.js",
  "/js/offline-db.js",
  "/js/format.js",
  "/js/charts.js",
  "/js/grid.js",
  "/js/views/visao_geral.js",
  "/js/views/mural_financeiro.js",
  "/js/views/desempenho.js",
  "/js/views/cartao_credito.js",
  "/js/views/extratos.js",
  "/js/views/fundamentalista.js",
  "/js/views/consultoria_ia.js",
  "/js/views/importar_gastos.js",
  "/js/views/editor_planilhas.js",
  "/js/views/configuracoes.js",
];

const VENDOR_ASSETS_LIGHT = [
  "/vendor/fonts/fonts.css",
  "/vendor/tabulator/tabulator_midnight.min.css",
  "/vendor/plotly/plotly-locale-pt-br.js",
  "/vendor/marked/marked.min.js",
  "/vendor/dompurify/purify.min.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    Promise.all([
      caches.open(CACHE_STATIC).then((cache) => cache.addAll(APP_SHELL)),
      // Evita duplicar o download de 4.4MB do plotly.min.js durante o install (fica em CACHE_VENDOR sob demanda)
      caches
        .open(CACHE_VENDOR)
        .then((cache) => Promise.allSettled(VENDOR_ASSETS_LIGHT.map((url) => cache.add(url)))),
    ]).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  const keep = new Set([CACHE_STATIC, CACHE_VENDOR, CACHE_API]);
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => !keep.has(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "CLEAR_API_CACHE") {
    event.waitUntil(caches.delete(CACHE_API));
  }
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Nunca intercepta autenticação, health nem canal SSE
  if (
    url.pathname.startsWith("/api/auth/") ||
    url.pathname === "/api/health" ||
    url.pathname === "/api/tasks/stream"
  ) {
    return;
  }

  // 1. Assets vendored (/vendor/, incluindo fontes .woff2 e plotly.min.js) -> Cache-First em bucket dedicado
  if (url.pathname.startsWith("/vendor/")) {
    event.respondWith(
      caches.open(CACHE_VENDOR).then(async (cache) => {
        const cached = await cache.match(req);
        if (cached && cached.ok) return cached;
        const fresh = await fetch(req);
        const contentLen = fresh.headers.get("content-length");
        if (fresh.ok && fresh.status === 200 && (contentLen === null || Number(contentLen) > 0)) {
          cache.put(req, fresh.clone());
        }
        return fresh;
      })
    );
    return;
  }

  // 2. Leituras GET da API -> Network-First com fallback para cache offline
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(
      caches.open(CACHE_API).then(async (cache) => {
        try {
          const fresh = await fetch(req);
          if (fresh.ok) cache.put(req, fresh.clone());
          return fresh;
        } catch {
          const cached = await cache.match(req);
          if (cached) return cached;
          return new Response(
            JSON.stringify({ detail: "Sem conexão e sem snapshot em cache para esta rota." }),
            { status: 503, headers: { "Content-Type": "application/json" } }
          );
        }
      })
    );
    return;
  }

  // 3. Shell estático (HTML/CSS/JS/SVG) -> Stale-While-Revalidate / Cache-First com fallback /
  event.respondWith(
    caches.open(CACHE_STATIC).then(async (cache) => {
      const cached = await cache.match(req);
      const networkPromise = fetch(req)
        .then((fresh) => {
          if (fresh.ok) cache.put(req, fresh.clone());
          return fresh;
        })
        .catch(() => null);

      if (cached) {
        return cached;
      }
      const fresh = await networkPromise;
      if (fresh) return fresh;
      if (req.mode === "navigate") {
        const rootCached = await cache.match("/");
        if (rootCached) return rootCached;
      }
      return new Response("Offline", { status: 503 });
    })
  );
});
