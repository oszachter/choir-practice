// The page: library, mixer, controls, and following the score.
'use strict';
{
const $ = id => document.getElementById(id);
const player = new Player();
const store = {get: k => { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} }};
let tt, tk, cur, info, model, st, style = store.get('names') || (LANG === 'he' ? 'sol' : 'abc'), sizePct = store.get('size') || 42, sounding = new Set();

// ---------- library (scores opened before stay in this browser)
const idb = (fn, table = 's') => new Promise((ok, no) => { const r = indexedDB.open('scores', 2); r.onupgradeneeded = () => { for (const [n, o] of [['s', {keyPath: 'id'}], ['pages']]) if (!r.result.objectStoreNames.contains(n)) r.result.createObjectStore(n, o); }; r.onerror = no; r.onsuccess = () => { const d = r.result; d.onversionchange = () => d.close(); const q = fn(d.transaction(table, 'readwrite').objectStore(table)); q.onsuccess = () => { ok(q.result); d.close(); }; q.onerror = no; }; });
let library = [...SCORES];
function fillLibrary() { const opt = s => new Option(s.title, s.id), group = (label, l) => { if (!l.length) return []; const g = document.createElement('optgroup'); g.label = label; g.append(...l.map(opt)); return [g]; };
  const choir = library.filter(s => s.choir), rest = library.filter(s => !s.choir);
  $('library').replaceChildren(...choir.length ? [...group(L`Choir folder`, choir), ...group(L`On this device`, rest)] : rest.map(opt)); if (cur) $('library').value = cur.id; }

let reading = false, note = '';
let answer = null; // while a question stands in the message bar
function ask(t) { // resolves to 'saved', 'again' or null when it is closed or another message takes its place
  say(t); $('askSaved').textContent = L`Open the saved score`; $('askAgain').textContent = L`Convert again`;
  $('askSaved').hidden = $('askAgain').hidden = false;
  return new Promise(ok => { answer = ok; });
}
function say(t, progress) { // progress: 0 to 1 while a PDF is being read
  if (reading && progress === undefined) { note = t; return; }
  const was = answer; answer = null; was?.(null); $('askSaved').hidden = $('askAgain').hidden = true;
  $('msg').hidden = !t; $('msgTxt').textContent = t; $('prog').hidden = progress === undefined;
  if (progress !== undefined) $('prog').value = progress;
  $('msgBtn').textContent = reading && progress !== undefined ? L`Cancel` : L`Close`;
}
$('askSaved').onclick = $('askAgain').onclick = e => { const was = answer; answer = null; say(''); was?.(e.currentTarget.id === 'askAgain' ? 'again' : 'saved'); };
$('msgBtn').onclick = () => { if (reading) READER.cancel(); else say(''); };
// Pages that were read are kept, so a file never has to be read twice, even after a cancelled try or an improved player
const pageStore = {get: k => idb(o => o.get(k), 'pages').catch(() => null), put: (k, v) => idb(o => o.put(v, k), 'pages').catch(() => {})};
function addScore(s) {
  s.at = Date.now();
  library = library.filter(x => x.id !== s.id).concat(s);
  navigator.storage?.persist?.().catch(() => {});
  return Promise.all([idb(o => o.put(s)).then(() => true, () => false), cloud.put(s)]).then(r => { s.kept = r.some(Boolean); window.SITE?.added(); return s; });
}
// As a claude.ai page, scores are also kept with the page itself, so they show up on every device of the owner
const cloud = {
  db: null,
  key: id => { let h = 0xcbf29ce484222325n; for (const c of new TextEncoder().encode(id)) h = BigInt.asUintN(64, (h ^ BigInt(c)) * 0x100000001b3n); return h.toString(36); },
  pack: async s => { const b = new Uint8Array(await new Response(new Blob([JSON.stringify(s)]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer()); let t = ''; for (let i = 0; i < b.length; i += 8192) t += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(t); },
  unpack: async t => JSON.parse(await new Response(new Blob([Uint8Array.from(atob(t), c => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'))).text()),
  async put(s) {
    if (!this.db) return false;
    try {
      const t = await this.pack(s), k = this.key(s.id), parts = t.match(/.{1,200000}/g);
      for (let i = 0; i < parts.length; i++) await this.db.doc(`parts/${k}-${i}`).set({data: parts[i], at: s.at || 0});
      await this.db.doc('scores/' + k).set({id: s.id, title: s.title, at: s.at || 0, parts: parts.length});
      return true;
    } catch (e) { console.warn('not kept online: ' + (e?.code || e)); return false; }
  },
  async remove(id) {
    if (!this.db) return;
    const k = this.key(id);
    try { const d = (await this.db.doc('scores/' + k).get()).data(); await this.db.doc('scores/' + k).delete(); for (let i = 0; i < (d?.parts || 0); i++) await this.db.doc(`parts/${k}-${i}`).delete(); } catch {}
  },
  async sync() { // the newer copy of each score wins; scores removed on another device are kept here
    this.db = await window.claude?.use?.('db').catch(() => null);
    if (!this.db) return;
    let snap; try { snap = await this.db.collection('scores').get(); } catch { return; }
    const there = {};
    for (const x of snap.docs) {
      const d = x.data(); there[d.id] = d;
      if ((library.find(s => s.id === d.id)?.at || -1) >= d.at) continue;
      try {
        const parts = await Promise.all(Array.from({length: d.parts}, (_, i) => this.db.doc(`parts/${x.id}-${i}`).get()));
        const s = await this.unpack(parts.map(p => p.data().data).join(''));
        library = library.filter(y => y.id !== s.id).concat(s); idb(o => o.put(s)).catch(() => {});
      } catch {}
    }
    fillLibrary();
    if (!snap.metadata.fromCache) for (const s of library) if (!SCORES.some(b => b.id === s.id) && !s.choir && (there[s.id]?.at ?? -1) < (s.at || 0)) await this.put(s);
  },
};
const isPic = f => /^image\//.test(f.type) || /\.(jpe?g|png|heic|heif|webp)$/i.test(f.name), isPdf = f => /\.pdf$/i.test(f.name) || f.type === 'application/pdf';
async function openFiles(files) {
  const music = files.filter(f => !isPic(f) && !isPdf(f)), pics = files.filter(isPic).sort((a, b) => a.name.localeCompare(b.name, undefined, {numeric: true}));
  const jobs = [...files.filter(isPdf).map(f => [f]), ...pics.length ? [pics] : []];
  let last;
  for (const f of music) {
    try {
      const xml = await readScoreFile(f), i = readParts(xml);
      last = {id: 'file-' + f.name, title: i.title || f.name.replace(/\.[^.]+$/, ''), xml};
      addScore(last);
    } catch { say(L`${f.name} could not be read. The player opens PDFs, photos and MusicXML files (.musicxml, .xml, .mxl or .zip).`); }
  }
  if (last) { say(''); load(last); }
  if (reading && jobs.length) return $('msgTxt').textContent = L`One score is still being read. Open the next one when it is done.`;
  for (const j of jobs) if (!await readPages(j)) break;
}
async function readPages(list) {
  if (window.SITE && !await SITE.readerOk(say)) return false;
  const name = list[0].name, title = name.replace(/\.[^.]+$/, '').replace(/_/g, ' ');
  const hash = await READER.hash(list), had = library.find(s => s.hash === hash && s.reader === READER.version);
  let again = false;
  if (had) {
    const a = await ask(L`${had.title} was converted before. Open the saved score, or convert it again? The reader has not changed since then, so expect about the same notes.`);
    if (a === 'saved') load(had);
    if (a !== 'again') return true;
    if (reading) return $('msgTxt').textContent = L`One score is still being read. Open the next one when it is done.`, false;
    again = true; // the saved score stays until the new one is ready
  }
  const awake = await navigator.wakeLock?.request('screen').catch(() => {});
  let t0 = 0, base = 0, seen = 0, done = 0, pages = 0, page = 0, loading = true, end = '', ok = false;
  const line = () => {
    if (loading) return say(L`Starting the reader…`, done * .05);
    const now = performance.now();
    if (now - seen > 20000) { t0 = now; base = done; } // asleep or hidden for a while: that time says nothing about the rest
    seen = now;
    const s = (now - t0) / 1000, part = done - base, left = part > .1 ? s / part * (1 - done) : 0;
    const time = !left ? '' : left > 90 ? ' ' + L`About ${Math.round(left / 60)} minutes left.` : left > 8 ? ' ' + L`About ${Math.ceil(left / 10) * 10} seconds left.` : '';
    say(L`Reading ${title}: ${page} of ${pages} pages done.${time} You can keep practising meanwhile. Keep this window in view: behind other windows it reads much slower.`, .05 + .95 * done);
  };
  reading = true; note = ''; line();
  const back = () => { t0 = performance.now(); base = done; }; // the pace of a hidden window is not the pace of a visible one
  document.addEventListener('visibilitychange', back);
  const clock = setInterval(line, 5000);
  try {
    const r = await READER.read(list, title, hash, again ? {...pageStore, get: async () => null} : pageStore, p => {
      if (p.loading !== undefined) done = p.loading; else { if (loading) { loading = false; t0 = seen = performance.now(); } ({done, page, pages} = p); }
      line();
    });
    if (!r.xml) end = L`No music was found in ${name}.`;
    else {
      const known = library.some(s => s.hash === hash); // read before by an older reader: volumes and names stay
      const s = await addScore({id: again && !had.choir ? had.id : 'file-' + name, title: again && !had.choir ? had.title : title, xml: r.xml, read: true, hash, reader: READER.version, unsure: r.notes.unsure, shared: r.notes.shared});
      if (!known) try { localStorage.removeItem('score:' + s.id); } catch {}
      const idle = !player.playing;
      if (idle) load(s); else fillLibrary();
      end = (idle ? L`${title} is ready.` : L`${title} is ready in the list of scores.`) + (s.kept ? ' ' + L`It is saved, so it opens at once next time.` : ' ' + L`It could not be saved here, so use “Save notation file” under the parts to keep it.`) + (/<lyric/.test(r.xml) ? ' ' + L`Expect a few wrong notes and syllables.` : ' ' + L`Expect a few wrong notes.`) + (r.notes.left_out?.length ? ' ' + L`Page ${r.notes.left_out.join(', ')} holds a separate part for an instrument, so it was left out.` : '');
      ok = true;
    }
  } catch (e) {
    const m = String(e.message);
    if (m === 'cancelled') end = '';
    else if (m === 'reader-missing') end = window.SITE ? L`The PDF reading part could not be downloaded. Check the internet connection and try again.` : L`The part that reads PDFs is missing. Keep the “reader” folder next to this file, then try again.`;
    else if (m === 'picture-unreadable') end = L`This browser cannot open ${name}. Save it as a JPEG or PDF and try again.`;
    else if (/password/i.test(m + e.name)) end = L`${name} is locked with a password. Save a copy without one and try again.`;
    else if (/memory|allocat/i.test(m)) end = L`This device ran out of memory while reading. Try on a computer, or with fewer pages.`;
    else { end = L`${name} could not be read.`; console.warn(m); }
  }
  clearInterval(clock); document.removeEventListener('visibilitychange', back); reading = false; awake?.release().catch(() => {});
  say([end, note].filter(Boolean).join(' '));
  return ok;
}
function own() { // things that only apply to scores the person added
  const mineToo = !SCORES.some(s => s.id === cur.id) && !cur.choir, bars = cur.unsure || [];
  $('own').hidden = !mineToo; $('remove').textContent = L`Remove score`;
  $('check').hidden = !bars.length;
  $('check').replaceChildren(L`These bars do not add up, so check them against the page:` + ' ', ...bars.slice(0, 40).map(n => { const b = document.createElement('button'); b.textContent = n; b.onclick = () => { const m = model.measures.find(m => parseInt(m.n) === n); if (m) go(m.t); document.body.classList.remove('mix'); $('mixBtn').setAttribute('aria-pressed', false); }; return b; }));
}
const downloads = window.claude?.use?.('downloads').catch(() => null); // when the player runs as a claude.ai page
async function saveFile(name, data) { // resolves to what to tell the person, if anything
  name = name.replace(/[\\/:*?"<>|]+/g, ' ').trim();
  if (window.claude) {
    try { const d = await downloads; if (!d) return L`Files cannot be saved from this page here.`; await d.save({filename: name, data}); return ''; }
    catch (e) { return e?.code === 'declined' ? '' : e?.code === 'rate_limited' ? L`Wait a moment, then save again.` : e?.code === 'host_unavailable' ? L`This app cannot save files. Open the page in a browser to save it.` : L`The file could not be saved.`; }
  }
  const a = document.createElement('a'); a.href = URL.createObjectURL(data); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4);
  return '';
}
function zipped(name, text) { // claude.ai pages may not save .musicxml files, but a zip with one inside is fine
  const e = new TextEncoder(), n = e.encode(name), d = e.encode(text); let c = ~0;
  for (const b of d) { c ^= b; for (let k = 0; k < 8; k++) c = c >>> 1 ^ (c & 1 ? 0xedb88320 : 0); }
  c = ~c >>> 0;
  const rec = (sig, mid, end) => { const v = [sig, ...mid], b = new Uint8Array(v.reduce((a, [s]) => a + s, 0)), w = new DataView(b.buffer); let o = 0; for (const [s, x] of v) { s === 4 ? w.setUint32(o, x, true) : w.setUint16(o, x, true); o += s; } return [b, ...end]; };
  const info = [[2, 0x800], [2, 0], [2, 0], [2, 33], [4, c], [4, d.length], [4, d.length], [2, n.length], [2, 0]];
  const local = 30 + n.length + d.length, dir = 46 + n.length;
  return new Blob([...rec([4, 0x04034b50], [[2, 20], ...info], [n, d]), ...rec([4, 0x02014b50], [[2, 20], [2, 20], ...info, [2, 0], [2, 0], [2, 0], [4, 0], [4, 0]], [n]), ...rec([4, 0x06054b50], [[2, 0], [2, 0], [2, 1], [2, 1], [4, dir], [4, local], [2, 0]], [])], {type: 'application/zip'});
}
$('saveXml').onclick = async () => {
  const f = cur.title.replace(/[\\/:*?"<>|]+/g, ' ') + '.musicxml';
  say(window.claude ? await saveFile(cur.title + '.zip', zipped(f, cur.xml)) : await saveFile(f, new Blob([cur.xml], {type: 'application/vnd.recordare.musicxml+xml'})));
};
const keyOf = () => keyName(meiFifths(model.mei), info.mode, 'abc');
let making = false;
$('savePdf').onclick = async () => { // the notes as they are on screen: transposed, with the names given to the parts
  if (making) return;
  clearTimeout(tt); if (drawn !== st.semi) rebuild();
  making = true; $('savePdf').disabled = true; const {title} = cur, semi = st.semi;
  let end = L`The PDF could not be made on this device.`;
  try {
    say(L`Making the PDF…`, 0); await new Promise(r => setTimeout(r, 60));
    const names = info.parts.map((p, i) => { const c = model.channels.filter(c => c.part === i); return c.length === 1 && st.label?.[c[0].name] || ''; });
    const key = keyOf(), n = Math.abs(semi), under = semi ? `${key}, ${n} semitone${n > 1 ? 's' : ''} ${semi > 0 ? 'higher' : 'lower'} than written` : key;
    const svgs = PDF.pages(tieOrder(withRests(cur, st)), {semi, title, under, names, staves: info.parts.reduce((a, p) => a + p.staves, 0)});
    const file = await PDF.make(svgs, title, (i, k) => { if (!reading) say(L`Making the PDF: page ${i + 1} of ${k}`, i / k); });
    end = await saveFile(title + (semi ? ` in ${key.replace('♭', ' flat').replace('♯', ' sharp')}` : '') + '.pdf', file);
  } catch (e) { console.warn(e); }
  making = false; $('savePdf').disabled = false; say(end);
};
$('remove').onclick = e => {
  if (e.target.textContent !== L`Really remove?`) { e.target.textContent = L`Really remove?`; return; }
  const id = cur.id; library = library.filter(s => s.id !== id); idb(o => o.delete(id)).catch(() => {}); cloud.remove(id); load(library[0]);
};

// ---------- drawing
function load(s) {
  player.pause();
  try { info = readParts(s.xml); } catch { return say(L`This score could not be read.`); }
  clearTimeout(tt); cur = s;
  st = {semi: 0, tempo: 100, split: {...s.split}, join: {}, label: {...s.label}, ch: {}, mine: null, ...store.get('score:' + s.id)};
  $('title').textContent = s.title; document.title = s.title;
  player.pos = 0; player.loop = null; $('loop').setAttribute('aria-pressed', false);
  store.set('last', s.id);
  $('from').value = $('to').value = '';
  fillLibrary(); own(); rebuild(); $('scroll').scrollTop = 0;
}
function layoutOptions() {
  const w = Math.max(320, $('scroll').clientWidth - 12);
  return {scale: sizePct, pageWidth: Math.round(w * 100 / sizePct), pageHeight: 60000, adjustPageHeight: true, breaks: 'auto', footer: 'none', header: 'none', pageMarginTop: 60, pageMarginBottom: 40, pageMarginLeft: 40, pageMarginRight: 40, svgViewBox: true, lyricSize: 5};
}
let drawn = 0;
function rebuild() { // after a new score, key or split
  const playing = player.playing, pos = player.now();
  player.pause();
  tk.setOptions({...layoutOptions(), transpose: st.semi ? String(st.semi) : ''});
  drawn = st.semi;
  if (!tk.loadData(tieOrder(withRests(cur, st)))) return say(L`This score could not be drawn.`);
  model = buildModel(tk, info, st.split, joins(cur, st));
  player.events = model.events; player.end = model.end; player.pos = pos;
  model.channels.forEach(c => { c.set = {vol: 80, mute: false, octave: cur.octave?.[c.name] || 0, sound: c.keys ? 'piano' : 'voice', ...st.ch[c.name]}; });
  if (model.channels.some(c => c.set.solo)) model.channels.forEach(c => { c.set.mute ||= !c.set.solo; }); // from when Solo was a switch of its own
  model.channels.forEach(c => { delete c.set.solo; });
  if (!model.channels.some(c => c.name === st.mine)) st.mine = (model.channels.find(c => !c.keys && /bass|barit/i.test(c.name)) || model.channels.find(c => !c.keys) || model.channels[0])?.name;
  if (!$('from').value) { $('from').value = model.measures[0]?.n; $('to').value = model.measures[Math.min(3, model.measures.length - 1)]?.n; }
  draw(); mixer(); labels(); setTempo(st.tempo); applyLoop(); showAt(pos);
  if (playing) player.play();
}
function draw() {
  let h = '';
  for (let p = 1; p <= tk.getPageCount(); p++) h += tk.renderToSVG(p);
  $('pages').innerHTML = h;
}
function relayout() { if (!cur) return; tk.setOptions(layoutOptions()); tk.redoLayout(); draw(); const on = [...sounding]; sounding.clear(); on.forEach(p => mark(p, true)); placeBar(); }

// ---------- mixer
function mixer() {
  $('mixer').replaceChildren(...model.channels.map(c => {
    const d = document.createElement('div'); d.className = 'part';
    d.innerHTML = `<div class="top"><strong></strong><span class="live"></span></div><input type="range" min="0" max="100"><div class="row"><button class="m">${L`Mute`}</button><button class="s">${L`Solo`}</button><button class="me">${L`Mine`}</button><button class="snd"></button><button class="oct">${L`Octave lower`}</button><button class="x"></button><button class="j"></button></div>`;
    const q = s => d.querySelector(s);
    q('strong').textContent = shown(c); c.el = d;
    q('strong').title = L`Rename`; q('strong').tabIndex = 0; q('strong').setAttribute('role', 'button');
    q('strong').onclick = () => {
      const i = document.createElement('input'); i.className = 'name'; i.value = shown(c); i.setAttribute('aria-label', L`Name of this part`); i.maxLength = 40;
      let over; const end = keep => { if (over) return; over = true; if (keep) { if (i.value.trim() && i.value.trim() !== c.name) st.label[c.name] = i.value.trim(); else delete st.label[c.name]; } d.strong.textContent = shown(c); i.replaceWith(d.strong); r.setAttribute('aria-label', L`${shown(c)} volume`); labels(); save(); };
      d.strong = q('strong'); d.strong.replaceWith(i); i.focus(); i.select();
      i.onblur = () => end(true); i.onkeydown = e => { if (e.key === 'Enter') end(true); if (e.key === 'Escape') end(false); };
    };
    q('strong').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); q('strong').onclick(); } };
    const sh = (cur.shared || []).filter(x => x.part === c.part), joined = sh.length && joins(cur, st).some(x => x.part === c.part);
    q('.j').hidden = !sh.length;
    if (sh.length) {
      const p = model.channels.find(x => x.part === sh[0].with);
      q('.j').textContent = L`Joins ${p ? shown(p) : L`the other voice`}`; q('.j').setAttribute('aria-pressed', !!joined);
      q('.j').title = L`Where the page has one staff for both voices, this part sings it too. Turn off if it rests there.`;
      q('.j').onclick = () => { st.join[c.part] = !joined; rebuild(); };
    } c.live = q('.live');
    const r = q('input'); r.value = c.set.vol; r.setAttribute('aria-label', L`${shown(c)} volume`); r.id = 'vol' + c.i;
    r.oninput = () => { c.set.vol = +r.value; mix(); };
    q('.m').onclick = () => { c.set.mute = !c.set.mute; mix(); };
    q('.s').onclick = () => { const undo = alone(c); for (const x of model.channels) x.set.mute = !undo && others(c).includes(x); mix(); };
    q('.s').hidden = !others(c).length; q('.s').title = c.keys ? L`Mute all other parts` : L`Mute the other parts, but not the accompaniment`;
    q('.me').onclick = () => { st.mine = c.name; mix(); labels(); showAt(player.now()); };
    q('.me').hidden = model.channels.length < 2; q('.me').title = L`This is the part I sing`; q('.snd').title = L`Change the sound of this part`;
    q('.snd').onclick = () => { c.set.sound = c.set.sound === 'voice' ? 'piano' : 'voice'; mix(); };
    q('.oct').hidden = c.keys; q('.oct').title = L`Play and name this part an octave below the written notes`;
    q('.oct').onclick = () => { c.set.octave = c.set.octave ? 0 : -1; mix(); labels(); readout(player.now()); };
    q('.x').hidden = !c.canSplit; q('.x').textContent = c.split ? L`Join` : L`Split`;
    q('.x').title = c.split ? L`Control this part as one` : L`Control each voice or hand separately`;
    q('.x').onclick = () => { st.split[c.part] = !c.split; rebuild(); };
    return d;
  }));
  mix();
}
// Solo is a quick way to set the mutes: the other singers go quiet and the accompaniment stays. After that every part can be muted or not as usual
const others = c => model.channels.filter(x => x !== c && (c.keys || !x.keys));
const alone = c => others(c).length > 0 && model.channels.every(x => x.set.mute === others(c).includes(x));
$('unmute').onclick = () => { for (const c of model.channels) c.set.mute = false; mix(); };
function mix() {
  $('unmute').disabled = !model.channels.some(c => c.set.mute);
  player.setMix(model.channels.map(c => ({octave: c.set.octave, sound: c.set.sound, gain: c.set.mute ? 0 : (c.set.vol / 80) ** 2 * .7})));
  for (const c of model.channels) {
    c.el.classList.toggle('mine', c.name === st.mine);
    c.el.querySelector('.m').setAttribute('aria-pressed', c.set.mute);
    c.el.querySelector('.s').setAttribute('aria-pressed', alone(c));
    c.el.querySelector('.me').setAttribute('aria-pressed', c.name === st.mine);
    c.el.querySelector('.oct').setAttribute('aria-pressed', !!c.set.octave);
    c.el.querySelector('.snd').textContent = c.set.sound === 'voice' ? L`♪ Voice` : L`♪ Piano`;
    st.ch[c.name] = c.set;
  }
  save();
}
const save = () => store.set('score:' + cur.id, st);
const shown = c => st.label?.[c.name] || partName(c.name);
const mine = () => model.channels.find(c => c.name === st.mine);

// ---------- labels
function labels() {
  const to = keyText(keyName(meiFifths(model.mei), info.mode, style));
  $('keyTxt').textContent = st.semi ? `${to} (${st.semi > 0 ? '+' : '−'}${Math.abs(st.semi)})` : to;
  $('savePdf').textContent = st.semi ? L`Save as PDF in ${to}` : L`Save as PDF`;
  const c = mine(), ns = model.played.filter(p => p.n.ch.includes(c.i)).map(p => p.n).sort((a, b) => a.midi - b.midi);
  $('who').textContent = L`Your note, ${shown(c)}`;
  $('range').textContent = ns.length ? L`Range ${noteName(ns[0], style, c.set.octave)} to ${noteName(ns.at(-1), style, c.set.octave)}` : '';
  c.line = model.played.filter(p => !p.tied && p.n.ch.includes(c.i));
}
function baseBpm() { const t = player.now(); return (model.tempos.findLast(x => x.t <= t) || model.tempos[0]).bpm; }
function setTempo(p) {
  st.tempo = Math.min(200, Math.max(25, p)); player.setRate(st.tempo / 100);
  $('tempo').value = st.tempo; $('pct').textContent = Math.round(st.tempo) + '%';
  if (document.activeElement !== $('bpm')) $('bpm').value = Math.round(baseBpm() * st.tempo / 100);
  save();
}

// ---------- following the music
function mark(p, on) {
  if (on) sounding.add(p); else sounding.delete(p);
  const el = document.getElementById(p.n.id);
  if (el) { el.classList.toggle('on', on); el.classList.toggle('me', on && p.n.ch.includes(mine().i)); }
}
function readout(t) {
  for (const c of model.channels) {
    const ns = [...sounding].filter(p => p.n.ch.includes(c.i)).map(p => p.n).sort((a, b) => a.midi - b.midi);
    c.live.textContent = [...new Set(ns.map(n => noteName(n, style, c.set.octave)))].join(' ');
    if (c.name === st.mine) { $('big').textContent = $('live').textContent = noteName(ns.at(-1), style, c.set.octave); $('syl').textContent = ns.at(-1)?.syl || ''; }
  }
  const nx = mine().line?.find(p => p.t0 > t + 1);
  $('next').textContent = nx ? L`Next ${noteName(nx.n, style, mine().set.octave)}` + (nx.n.syl ? ', “' + nx.n.syl + '”' : '') : '';
}
let bar;
function placeBar(follow) {
  const el = bar && document.getElementById(bar.id), b = $('bar');
  if (!el) { b.style.display = 'none'; return; }
  const boxes = [...el.querySelectorAll(':scope > g.staff')].map(s => (s.querySelector('path') || s).getBoundingClientRect());
  const lines = [...el.querySelectorAll(':scope > g.staff > path')].map(s => s.getBoundingClientRect());
  const o = $('sheet').getBoundingClientRect(), all = lines.length ? lines : boxes;
  const l = Math.min(...all.map(r => r.left)), r = Math.max(...all.map(r => r.right)), t = Math.min(...all.map(r => r.top)), h = Math.max(...all.map(r => r.bottom)) - t;
  Object.assign(b.style, {display: 'block', left: l - o.left + 'px', width: r - l + 'px', top: t - o.top - 8 + 'px', height: h + 16 + 'px'});
  if (follow) {
    const v = $('scroll').getBoundingClientRect();
    if (t < v.top + 10 || t + h > v.bottom - 10) $('scroll').scrollBy({top: t - v.top - Math.max(24, Math.min(60, (v.height - h) / 2)), behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'});
  }
}
function setBar(m, follow) {
  bar = m; $('where').textContent = L`Bar ${m.n} of ${model.measures.at(-1).n}`; placeBar(follow);
  if (document.activeElement !== $('bpm')) $('bpm').value = Math.round(baseBpm() * st.tempo / 100);
}
function showAt(t) { // while paused, show what sounds at this point
  [...sounding].forEach(p => mark(p, false));
  model.played.filter(p => p.t0 <= t + 1 && p.t0 + p.len > t + 1).forEach(p => mark(p, true));
  const m = model.measures.findLast(m => m.t <= t + 1); if (m) setBar(m, true);
  readout(t);
}
function frame() {
  if (player.playing) {
    let hit = false, t = 0;
    while (player.visual.length && player.visual[0].w <= player.ctx.currentTime) {
      const {e, clear} = player.visual.shift(); hit = true;
      if (clear) { [...sounding].forEach(p => mark(p, false)); continue; }
      t = e.t;
      if (e.k === 3) setBar(e.m, true); else mark(e.p, e.k === 2);
    }
    if (hit) readout(t);
  }
  requestAnimationFrame(frame);
}

// ---------- controls
let lock;
async function toggle() {
  if (player.playing) player.pause();
  else {
    if (!player.bank.voice) $('play').textContent = L`Loading`;
    if (player.pos >= model.end - 5) player.pos = player.loop ? player.loop[0] : 0;
    if (player.loop && (player.pos < player.loop[0] || player.pos >= player.loop[1])) player.pos = player.loop[0];
    [...sounding].forEach(p => mark(p, false));
    if (!await player.play()) say(L`This device is holding the sound back. Tap Play once more.`);
    else if ($('msgTxt').textContent.startsWith(L`This device is holding the sound back. Tap Play once more.`)) say('');
  }
  try { if (player.playing) lock = await navigator.wakeLock.request('screen'); else lock?.release(); } catch {}
  playLabel();
}
const playLabel = () => { $('play').textContent = player.playing ? L`Pause` : L`Play`; };
player.onend = () => { player.pause(); player.pos = 0; showAt(0); playLabel(); };
function go(t) { player.seek(t); showAt(t); if (player.playing) [...sounding].forEach(p => mark(p, false)); }
function applyLoop() {
  if ($('loop').getAttribute('aria-pressed') !== 'true') { player.loop = null; return; }
  const ms = model.measures, a = ms.findIndex(m => parseInt(m.n) === +$('from').value);
  let b = ms.findIndex((m, i) => i >= a && parseInt(m.n) === +$('to').value);
  if (a < 0 || b < 0) { player.loop = null; $('loop').setAttribute('aria-pressed', false); return say(L`Those bars are not in this score.`); }
  say(''); player.loop = [ms[a].t, ms[b + 1]?.t ?? model.end];
  const p = player.now(); if (p < player.loop[0] || p >= player.loop[1]) go(player.loop[0]);
}

const transpose = d => { // quick presses are drawn once
  if (Math.abs(st.semi + d) > 12) return;
  st.semi += d; $('keyTxt').textContent = st.semi ? (st.semi > 0 ? '+' : '−') + Math.abs(st.semi) : L`Written key`;
  clearTimeout(tt); tt = setTimeout(rebuild, 300);
};
$('play').onclick = toggle;
$('start').onclick = () => go(player.loop ? player.loop[0] : 0);
$('up').onclick = () => transpose(1); $('down').onclick = () => transpose(-1);
$('tempo').oninput = e => setTempo(+e.target.value);
$('bpm').onchange = e => { const v = +e.target.value; e.target.blur(); if (v > 0) setTempo(v / baseBpm() * 100); };
$('loop').onclick = () => { $('loop').setAttribute('aria-pressed', $('loop').getAttribute('aria-pressed') !== 'true'); applyLoop(); };
$('from').onchange = $('to').onchange = applyLoop;
const size = f => { sizePct = Math.round(Math.min(90, Math.max(20, sizePct * f))); store.set('size', sizePct); relayout(); };
$('smaller').onclick = () => size(1 / 1.15); $('larger').onclick = () => size(1.15);
$('names').value = style; $('names').onchange = e => { style = e.target.value; store.set('names', style); labels(); showAt(player.now()); };
$('mixBtn').onclick = () => $('mixBtn').setAttribute('aria-pressed', document.body.classList.toggle('mix'));
$('library').onchange = e => load(library.find(s => s.id === e.target.value));
if (IPHONE) $('file').removeAttribute('accept'); // iOS greys out the file types it does not know, such as .musicxml
$('openBtn').onclick = () => $('file').click();
$('file').onchange = e => { openFiles([...e.target.files]); e.target.value = ''; };
addEventListener('visibilitychange', () => { if (document.hidden && IPHONE) { if (player.playing) toggle(); player.stale = true; } });
addEventListener('dragover', e => { e.preventDefault(); document.body.classList.add('drag'); });
addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('drag'); });
addEventListener('drop', e => { e.preventDefault(); document.body.classList.remove('drag'); openFiles([...e.dataTransfer.files]); });
addEventListener('keydown', e => { if (e.code === 'Space' && !/INPUT|SELECT|BUTTON/.test(document.activeElement.tagName)) { e.preventDefault(); toggle(); } });
const closest = ts => { const now = player.now(); return ts.reduce((a, b) => Math.abs(b - now) < Math.abs(a - now) ? b : a); }; // a repeated bar has several times
function jump(t) {
  if (player.loop && (t < player.loop[0] - 1 || t >= player.loop[1])) { $('loop').setAttribute('aria-pressed', false); player.loop = null; } // or playing would go back to the loop
  go(t);
}
function timeAt(x, y) { // the beat nearest to a point on the page
  let best, least = Infinity;
  const out = (v, a, b) => Math.max(a - v, 0, v - b);
  for (const id of new Set(model.measures.map(m => m.id))) {
    const lines = [...document.getElementById(id)?.querySelectorAll(':scope > g.staff > path') || []].map(l => l.getBoundingClientRect());
    if (!lines.length) continue;
    const left = Math.min(...lines.map(r => r.left)), right = Math.max(...lines.map(r => r.right));
    const d = 1e4 * out(y, Math.min(...lines.map(r => r.top)), Math.max(...lines.map(r => r.bottom))) + out(x, left, right);
    if (d < least) { least = d; best = {id, left}; }
  }
  if (!best) return null;
  const spots = [{x: best.left, ts: model.measures.filter(m => m.id === best.id).map(m => m.t)}];
  for (const p of model.played) if (p.n.measure === best.id && !p.tied) {
    const r = (document.getElementById(p.n.id)?.querySelector('.notehead') || document.getElementById(p.n.id))?.getBoundingClientRect();
    if (r) spots.push({x: r.left + r.width / 2, ts: [p.t0]});
  }
  const near = Math.min(...spots.map(s => Math.abs(s.x - x)));
  return closest(spots.filter(s => Math.abs(s.x - x) < near + 2).flatMap(s => s.ts));
}
let tap = {t: -1e9};
$('pages').onclick = async e => { // tap a note: hear it and continue from there; tap twice anywhere: jump there
  const twice = e.timeStamp - tap.t < 450 && Math.hypot(e.clientX - tap.x, e.clientY - tap.y) < 30;
  if (twice) { const {to} = tap; tap = {t: -1e9}; if (to !== null) jump(to); return; }
  tap = {t: e.timeStamp, x: e.clientX, y: e.clientY, to: timeAt(e.clientX, e.clientY)}; // found now, as the first tap may scroll the page
  const id = e.target.closest?.('g.note')?.id; if (!id) return;
  const ps = model.played.filter(p => p.n.id === id); if (!ps.length) return;
  const t0 = closest(ps.map(p => p.t0)), p = ps.find(p => p.t0 === t0);
  jump(t0);
  if (!player.playing) { await player.init(); const t = player.ctx.currentTime + .02; player.tone(p.n.midi, p.n.ch[0], t).stop(t + .8); }
};
let rw = 0, timer;
const ro = new ResizeObserver(() => { const w = $('scroll').clientWidth; if (Math.abs(w - rw) < 20) return; rw = w; clearTimeout(timer); timer = setTimeout(relayout, 200); });

const boot = async () => {
  tk = new verovio.toolkit();
  try { library = library.concat((await idb(o => o.getAll())).filter(s => !library.some(x => x.id === s.id))); } catch {}
  rw = $('scroll').clientWidth;
  load(store.get('score:' + library[0].id) && library.find(s => s.id === store.get('last')) || library[0]);
  ro.observe($('scroll')); frame();
  cloud.sync();
  window.SITE?.start({idb, say, get busy() { return player.playing || reading; },
    folder(scores) { // what is in the choir folder now; scores people added themselves are never touched
      library = library.filter(s => !s.choir).concat(scores); fillLibrary();
      const now = cur.choir && scores.find(s => s.id === cur.id);
      if (cur.choir && !now) load(library[0]); else if (now && now.xml !== cur.xml && !player.playing) load(now); else if (now) cur = now;
    }, async reload() { const own = (await idb(o => o.getAll())).filter(s => !s.choir); library = library.filter(s => s.choir || SCORES.includes(s)).concat(own); fillLibrary(); if (!SCORES.includes(cur) && !cur.choir) load(library.find(s => s.id === cur.id) || library[0]); },
    open(id) { const s = library.find(s => s.id === id); if (s) load(s); }});
  window.practice = {player, cloud, get model() { return model; }, get state() { return st; }};
};
if (verovio.module.calledRun) boot(); else verovio.module.onRuntimeInitialized = boot;
}
