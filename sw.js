// Keeps the app on the device so it opens without internet. build.py fills in the file lists.
// Only the app's own files are kept and replaced here. People's scores and settings are stored elsewhere and are never touched.
'use strict';
const VERSION = 'dd48f8252b', FILES = {
 "add.html": "bfd4ea9e1180ef77",
 "add.js": "554b66d3c6ea86d5",
 "box.css": "0c5937b2319e275b",
 "folder.js": "f0ed642681f64dcb",
 "fonts/frank-ruhl-libre-hebrew-wght-normal.woff2": "e84ea0982974b596",
 "fonts/frank-ruhl-libre-latin-wght-normal.woff2": "ea9b8f1ada8bbc01",
 "guide-player-he.png": "4b6b2da4f0d943da",
 "guide-player.png": "f56ffe76b5a39f5a",
 "guide.html": "aafe4ed1b7c9cc5f",
 "icon-180.png": "8d7bb3dfee414bf3",
 "icon-192.png": "fb7600ddb2190388",
 "icon-512.png": "fe029d3aac2137e2",
 "index.html": "6264c3ef52aa111e",
 "licences.html": "f13120d129b09bf2",
 "manifest.webmanifest": "ca4b49e8289104cc",
 "player/app.js": "2fb6e1b886f48c5c",
 "player/audio.js": "3793afd217061113",
 "player/index.html": "3c6317b271e743c9",
 "player/lang.js": "18c69537df9561a0",
 "player/pdf.js": "7ad3937e81f5de91",
 "player/reader.js": "edae4dde7f27a863",
 "player/samples.js": "232441b4043ce7ad",
 "player/score.js": "e2ec72a2ff00a602",
 "player/scores.js": "96cc6ddec3b57415",
 "player/verovio.js": "379bc9cddd4eec7b",
 "site.js": "c83ab7f73c4e3871",
 "style.css": "d79188dd7b141f97",
 "version.js": "19c7fae103d8e901",
 "warmup.html": "343a4097766c8aa0",
 "warmup.js": "7810c8fdb5b81e70"
}, READER = {
 "player/reader/part-00.js": "0f2667e219085a6e",
 "player/reader/part-01.js": "8327fb19f00ce8ce",
 "player/reader/part-02.js": "a6a680ceb67851d7",
 "player/reader/part-03.js": "d7c993891f782620",
 "player/reader/part-04.js": "727676b6556fff1a",
 "player/reader/part-05.js": "02e29a56c894f281",
 "player/reader/part-06.js": "b806d43cfcce823c",
 "player/reader/part-07.js": "90870015af106cbc",
 "player/reader/part-08.js": "6f60d1780d14a880",
 "player/reader/part-09.js": "ebb44507e5725ff0",
 "player/reader/part-10.js": "9d2f6110ca8519ba",
 "player/reader/part-11.js": "f3f8409fa321fcf1",
 "player/reader/part-12.js": "a18310c41d65f507",
 "player/reader/part-13.js": "cc90c119ab3ddf27",
 "player/reader/parts.js": "b4f7a85894a96c67"
};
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
