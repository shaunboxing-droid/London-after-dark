// Cache only the tour itself. Recordings and maps have their own storage rules.
const scope = new URL(self.registration.scope);
const home = new URL('index.html', scope).href;
const cacheName = 'london-after-dark-v2:' + scope.pathname;
const pagePaths = new Set([scope.pathname, new URL(home).pathname]);

async function fetchTour() {
  const response = await fetch(home, {cache: 'no-cache'});
  if (!response.ok || !response.headers.get('content-type')?.includes('text/html')) {
    throw new Error('Tour unavailable');
  }
  return response;
}
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const response = await fetchTour();
    try {
      const cache = await caches.open(cacheName);
      await cache.put(home, response);
    } catch {} // Online use still works when storage is full.
    await self.skipWaiting();
  })());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    try {
      // Remove only this project's entries from the old prototype cache.
      if (await caches.has('london-v1')) {
        const old = await caches.open('london-v1');
        for (const path of ['./', 'index.html', 'tour.js', 'manifest.json']) {
          await old.delete(new URL(path, scope).href);
        }
      }
    } catch {}
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const r = event.request, url = new URL(r.url);
  if (r.method !== 'GET' || r.mode !== 'navigate' ||
      url.origin !== scope.origin || !pagePaths.has(url.pathname)) return;
  const fresh = fetchTour();
  event.waitUntil(fresh.then(async response => {
    const copy = response.clone();
    const cache = await caches.open(cacheName);
    await cache.put(home, copy);
  }).catch(() => {}));
  event.respondWith(fresh.catch(async () => {
    const saved = await caches.match(home, {cacheName});
    return saved || Response.error();
  }));
});
