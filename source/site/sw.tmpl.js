// Keeps the app on the device so it opens without internet. build.py fills in the file lists.
// Only the app's own files are kept and replaced here. People's scores and settings are stored elsewhere and are never touched.
'use strict';
const VERSION = '@V', FILES = @FILES, READER = @READER;
const ROOT = new URL('.', self.location).href, NAME = 'app-' + VERSION;
const at = (p, h) => `${ROOT}${p}?h=${h}`;
const digest = async b => [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].slice(0, 8).map(x => x.toString(16).padStart(2, '0')).join('');
addEventListener('install', e => e.waitUntil((async () => {
  const c = await caches.open(NAME);
  await Promise.all(Object.entries(FILES).map(async ([p, h]) => {
    const k = at(p, h); let r = await caches.match(k); // files that did not change are not fetched again
    if (!r) {
      r = await fetch(k, {cache: 'reload'}); if (!r.ok) throw Error(p);
      const b = await r.arrayBuffer(); if (await digest(b) !== h) throw Error('not published yet: ' + p); // tried again at the next visit
      r = new Response(b, {headers: {'Content-Type': r.headers.get('Content-Type') || ''}});
    }
    await c.put(k, r);
  }));
  await skipWaiting();
})()));
addEventListener('activate', e => e.waitUntil((async () => {
  for (const n of await caches.keys()) if (n.startsWith('app-') && n !== NAME) await caches.delete(n);
  if (await caches.has('reader')) { const c = await caches.open('reader'), ok = new Set(Object.entries(READER).map(x => at(...x))); for (const r of await c.keys()) if (!ok.has(r.url)) await c.delete(r); }
  await clients.claim();
})()));
addEventListener('fetch', e => {
  const u = new URL(e.request.url); if (e.request.method !== 'GET' || !u.href.startsWith(ROOT) || u.searchParams.has('h')) return;
  let p = decodeURIComponent((u.origin + u.pathname).slice(ROOT.length)); if (!p || p.endsWith('/')) p += 'index.html';
  const h = FILES[p] || READER[p]; if (!h) return;
  e.respondWith(caches.match(at(p, h)).then(r => r || fetch(e.request)));
});
