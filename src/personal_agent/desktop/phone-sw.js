const CACHE = 'a01-phone-v1';
const SHELL = ['/pair', '/pair.css', '/pair.js', '/phone.webmanifest', '/phone-icon.png', '/phone-icon-512.png'];
const ASSETS = new Set([...SHELL, '/phone-geist.ttf']);

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)));
});

self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(
    keys.filter(key => (key.startsWith('a01-phone-') || key.startsWith('agentos-phone-')) && key !== CACHE).map(key => caches.delete(key))
  )).then(() => self.clients.claim()));
});

self.addEventListener('fetch', event => {
  const {request} = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin || url.search || !ASSETS.has(url.pathname)) return;
  if (request.headers.has('Authorization')) return;
  event.respondWith(refresh(request));
});

async function refresh(request) {
  const cache = await caches.open(CACHE);
  try {
    const response = await fetch(request);
    if (response.ok && !response.redirected) await cache.put(request, response.clone());
    return response;
  } catch (error) {
    const previous = await cache.match(request);
    if (previous) return previous;
    throw error;
  }
}