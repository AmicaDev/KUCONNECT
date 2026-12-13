// Shell-only service worker. Never caches /api/ responses or private user content.
const VERSION = "ku-shell-v6";
const SHELL = [
  "/manifest.json",
  "/images/ku-app-icon-192.png",
  "/images/ku-app-icon-512.png",
  "/images/ku-app-logo.png",
  "/images/ku-official-logo.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(VERSION)
      .then(async (cache) => {
        await cache.addAll(SHELL).catch(() => {});
        try {
          const homeResp = await fetch("/", { cache: "no-store" });
          if (homeResp && homeResp.ok) {
            await cache.put("/", homeResp.clone());
          }
        } catch {
          // ignore network error during install
        }
      })
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // never cache API traffic

  if (request.mode === "navigate") {
    event.respondWith(
      (async () => {
        const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
        const timer = controller ? setTimeout(() => controller.abort(), 2500) : null;
        try {
          const netResp = await fetch(request, {
            cache: "no-store",
            ...(controller ? { signal: controller.signal } : {}),
          });
          if (timer) clearTimeout(timer);
          if (netResp && netResp.ok) {
            const copy = netResp.clone();
            caches.open(VERSION).then((c) => c.put("/", copy)).catch(() => {});
          }
          return netResp;
        } catch {
          if (timer) clearTimeout(timer);
          return (await caches.match("/")) || fetch(request);
        }
      })()
    );
    return;
  }

  if (
    url.pathname.startsWith("/assets/") ||
    url.pathname.startsWith("/images/") ||
    SHELL.includes(url.pathname)
  ) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(VERSION).then((cache) => cache.put(request, copy)).catch(() => {});
          }
          return response;
        });
      })
    );
  }
});
