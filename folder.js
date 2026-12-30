// The choir's password folder. It is one locked file (AES-GCM, key from the password by PBKDF2), so the public site never holds a readable score.
// Scores that people add themselves are separate records on their own device. Nothing here changes or deletes those.
'use strict';
const FOLDER = (() => {
  const ROUNDS = 600000, base = new URL('.', document.currentScript.src).href;
  const b64 = u => { let t = ''; for (let i = 0; i < u.length; i += 8192) t += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(t); };
  const raw = t => Uint8Array.from(atob(t), c => c.charCodeAt(0));
  const pipe = async (x, s) => new Uint8Array(await new Response(new Blob([x]).stream().pipeThrough(s)).arrayBuffer());
  // Phones add capitals and spaces of their own, so those don't count
  const tidy = p => p.normalize('NFKC').toLowerCase().replace(/[\s\-–—]+/g, ' ').trim();
  const open = (name, v, up) => new Promise((ok, no) => { const r = indexedDB.open(name, v); r.onupgradeneeded = () => up(r.result); r.onsuccess = () => { r.result.onversionchange = () => r.result.close(); ok(r.result); }; r.onerror = () => no(r.error); });
  const use = async (d, table, fn) => { const db = await d; try { return await new Promise((ok, no) => { const t = db.transaction(table, 'readwrite'), q = fn(t.objectStore(table)); t.oncomplete = () => ok(q?.result); t.onerror = t.onabort = () => no(t.error); }); } finally { db.close(); } };
  const scores = fn => use(open('scores', 2, d => { for (const [n, o] of [['s', {keyPath: 'id'}], ['pages']]) if (!d.objectStoreNames.contains(n)) d.createObjectStore(n, o); }), 's', fn);
  const mem = fn => use(open('choir', 1, d => d.createObjectStore('k')), 'k', fn);

  async function key(password, salt) {
    const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(tidy(password)), 'PBKDF2', false, ['deriveKey']);
    return crypto.subtle.deriveKey({name: 'PBKDF2', hash: 'SHA-256', salt: raw(salt), iterations: ROUNDS}, k, {name: 'AES-GCM', length: 256}, false, ['encrypt', 'decrypt']);
  }
  const newSalt = () => b64(crypto.getRandomValues(new Uint8Array(16)));
  async function lock(list, k, salt) {
    const iv = crypto.getRandomValues(new Uint8Array(12)), data = await pipe(JSON.stringify(list), new CompressionStream('gzip'));
    return JSON.stringify({choir: 1, salt, iv: b64(iv), data: b64(new Uint8Array(await crypto.subtle.encrypt({name: 'AES-GCM', iv}, k, data)))});
  }
  async function unlock(file, k) { // fails with 'password' when the key does not fit
    let d; try { d = await crypto.subtle.decrypt({name: 'AES-GCM', iv: raw(file.iv)}, k, raw(file.data)); } catch { throw Error('password'); }
    return JSON.parse(new TextDecoder().decode(await pipe(d, new DecompressionStream('gzip'))));
  }
  // The newest file in scores/, or null when there is none yet
  async function newest() {
    const r = await fetch(base + 'scores/list.json?t=' + Date.now(), {cache: 'no-store'});
    if (!r.ok) throw Error('offline');
    return (await r.json()).filter(n => /^choir-scores-.*\.json$/.test(n)).sort().at(-1) || null;
  }
  async function get(name) { const r = await fetch(base + 'scores/' + encodeURIComponent(name)); if (!r.ok) throw Error('offline'); return r.json(); }

  const mine = async () => (await scores(o => o.getAll())).filter(s => !s.choir);
  const kept = async () => (await scores(o => o.getAll())).filter(s => s.choir);
  async function keep(list, state) { // swaps the choir's scores on this device, and only those
    list = list.map(s => ({...s, choir: true}));
    const old = await kept(), ids = new Set(list.map(s => s.id));
    await scores(o => { old.forEach(s => { if (!ids.has(s.id)) o.delete(s.id); }); let q; list.forEach(s => q = o.put(s)); return q; });
    await mem(o => o.put(state, 'state'));
    return list;
  }
  const state = () => mem(o => o.get('state')).catch(() => null);
  async function enter(password) { // resolves to the scores, or null when the folder is empty
    const name = await newest(); if (!name) return null;
    const file = await get(name), k = await key(password, file.salt);
    return keep(await unlock(file, k), {key: k, salt: file.salt, name});
  }
  async function refresh() { // the new list if the folder changed, otherwise null. Fails with 'password' if it has a new password
    const s = await state(); if (!s) return null;
    const name = await newest(); if (!name || name === s.name) return null;
    const file = await get(name); if (file.salt !== s.salt) throw Error('password');
    return keep(await unlock(file, s.key), {...s, name});
  }
  // One file with everything a person added: their own scores, and the volumes, names and other settings of every score
  async function backup() {
    const settings = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (/^score:|^(names|size|lang)$/.test(k)) settings[k] = localStorage.getItem(k); }
    const list = await mine(), data = await pipe(JSON.stringify({scores: list, settings}), new CompressionStream('gzip'));
    return {count: list.length, text: JSON.stringify({choirBackup: 1, data: b64(data)})};
  }
  async function restore(file) { // only adds: a score that is here already stays, unless the copy is newer
    let d; try { d = JSON.parse(await file.text()); if (d.choirBackup !== 1) throw 0; d = JSON.parse(new TextDecoder().decode(await pipe(raw(d.data), new DecompressionStream('gzip')))); } catch { throw Error('not-backup'); }
    const here = new Map((await scores(o => o.getAll())).map(s => [s.id, s])), add = d.scores.filter(s => !s.choir && (!here.has(s.id) || (s.at || 0) > (here.get(s.id).at || 0)));
    if (add.length) await scores(o => { let q; add.forEach(s => q = o.put(s)); return q; });
    const fresh = new Set(add.map(s => 'score:' + s.id));
    for (const [k, v] of Object.entries(d.settings)) if (/^score:|^(names|size|lang)$/.test(k) && (fresh.has(k) || localStorage.getItem(k) === null)) localStorage.setItem(k, v);
    return {added: add.length, total: d.scores.length};
  }
  return {backup, restore, tidy, key, newSalt, lock, unlock, newest, get, mine, state, enter, refresh, base};
})();
