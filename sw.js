/* NESS Link Service Worker — strict shell allowlist cache, never caches /api/* */
const CACHE_NAME = 'ness-link-shell-v2';
const SHELL_ASSETS = new Set(['/', '/index.html', '/manifest.json', '/favicon.svg', '/icon-192.png', '/icon-512.png']);

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll([...SHELL_ASSETS])).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const path = url.pathname.toLowerCase();
  if (path.startsWith('/api/') || path === '/health') return;

  if (req.mode === 'navigate') {
    event.respondWith(fetch(req).catch(() => caches.match('/')));
    return;
  }

  if (!SHELL_ASSETS.has(path)) return;

  event.respondWith(
    fetch(req)
      .then((res) => {
        const cc = (res.headers.get('Cache-Control') || '').toLowerCase();
        if (res && res.status === 200 && res.type === 'basic' && !cc.includes('no-store')) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
