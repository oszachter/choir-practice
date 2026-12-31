// Turns a MusicXML string into a playable model. No DOM drawing here.
'use strict';
const ACC = {s:1, f:-1, n:0, ss:2, x:2, ff:-2, ns:1, nf:-1};
const ACC_TXT = {'-2':'𝄫', '-1':'♭', 0:'', 1:'♯', 2:'𝄪'};
const SOL = {C:'Do', D:'Re', E:'Mi', F:'Fa', G:'Sol', A:'La', B:'Si'};
const FIFTHS = ['C♭','G♭','D♭','A♭','E♭','B♭','F','C','G','D','A','E','B','F♯','C♯','G♯','D♯','A♯'];
const VOCAL = /voi|sing|sopr|alt|ten|bar|bass|choir|chor|cant|mezzo|solo|vocal|tutti|men|women|שיר|קול|מקהל|סופרן|אלט|טנור|בס|בריטון/i;
const KEYS = /pian|pno|key|organ|harps|klav|accomp|rh|lh|פסנתר|ליווי/i;

function noteName(n, style, octave = 0) {
  if (!n) return '';
  return (style === 'sol' ? SOL[n.step] : n.step) + ACC_TXT[n.alter] + (n.oct + octave);
}

// Unpack .mxl (a zip) or read plain XML
async function readScoreFile(file) {
  const buf = await file.arrayBuffer(), dv = new DataView(buf), u8 = new Uint8Array(buf);
  if (u8[0] !== 0x50 || u8[1] !== 0x4b) {
    const enc = u8[0] === 0xff && u8[1] === 0xfe ? 'utf-16le' : u8[0] === 0xfe && u8[1] === 0xff ? 'utf-16be' : 'utf-8';
    return new TextDecoder(enc).decode(buf);
  }
  let e = buf.byteLength - 22;
  while (e >= 0 && dv.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw Error('damaged file');
  const files = {};
  for (let i = 0, p = dv.getUint32(e + 16, true); i < dv.getUint16(e + 10, true); i++) {
    const nl = dv.getUint16(p + 28, true);
    files[new TextDecoder().decode(u8.subarray(p + 46, p + 46 + nl))] = {m: dv.getUint16(p + 10, true), size: dv.getUint32(p + 20, true), at: dv.getUint32(p + 42, true)};
    p += 46 + nl + dv.getUint16(p + 30, true) + dv.getUint16(p + 32, true);
  }
  const get = async n => {
    const f = files[n], s = f.at + 30 + dv.getUint16(f.at + 26, true) + dv.getUint16(f.at + 28, true), raw = u8.subarray(s, s + f.size);
    return f.m === 0 ? new TextDecoder().decode(raw) : new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
  };
  let root = Object.keys(files).find(n => /\.(musicxml|xml)$/i.test(n) && !/^META-INF|^__MACOSX/.test(n));
  if (files['META-INF/container.xml']) root = (await get('META-INF/container.xml')).match(/full-path="([^"]+)"/)?.[1] || root;
  return get(root);
}

// Part names and staff counts, from the MusicXML itself
function readParts(xml) {
  const doc = new DOMParser().parseFromString(xml, 'text/xml');
  if (doc.querySelector('parsererror') || !doc.querySelector('score-partwise,score-timewise')) throw Error('not a MusicXML score');
  let staff = 1;
  const parts = [...doc.querySelectorAll('part-list > score-part')].map(sp => {
    const id = sp.getAttribute('id');
    const p = [...doc.querySelectorAll('part')].filter(x => x.getAttribute('id') === id);
    const staves = Math.max(1, ...p.flatMap(x => [...x.querySelectorAll('attributes > staves')].map(s => +s.textContent)));
    let name = (sp.querySelector('part-name')?.textContent || '').trim();
    if (/^musicxml part$/i.test(name)) name = '';
    const o = {name, first: staff, staves, lyrics: p.some(x => x.querySelector('lyric'))};
    staff += staves;
    return o;
  });
  const key = doc.querySelector('key > fifths'), mode = doc.querySelector('key > mode')?.textContent;
  const txt = s => doc.querySelector(s)?.textContent.trim();
  const title = txt('work > work-title') || txt('movement-title') || '';
  return {parts, fifths: key ? +key.textContent : 0, mode, title};
}

function meiNote(el, staff, layer, measure) {
  const a = el.querySelector(':scope > accid');
  const acc = el.getAttribute('accid.ges') || el.getAttribute('accid') || a?.getAttribute('accid.ges') || a?.getAttribute('accid') || 'n';
  const syl = el.querySelector('verse > syl') || el.closest('chord')?.querySelector('verse > syl');
  return {id: el.getAttribute('xml:id'), staff, layer, measure, step: el.getAttribute('pname').toUpperCase(), oct: +el.getAttribute('oct'), alter: ACC[acc] ?? 0, syl: syl?.textContent.trim() || '', chord: el.closest('chord')};
}

// Where two voices share one staff in some lines of the page, the reader writes the shared line into both parts.
// shared: [{part, with, on, bars}]; a part that does not join in gets rests in those bars instead
const joins = (s, st) => (s.shared || []).filter(x => st.join?.[x.part] ?? x.on);
function withRests(s, st) {
  const on = joins(s, st), off = (s.shared || []).filter(x => !on.includes(x));
  if (!off.length) return s.xml;
  const doc = new DOMParser().parseFromString(s.xml, 'text/xml'), parts = [...doc.documentElement.children].filter(e => e.tagName === 'part');
  for (const x of off) {
    const ms = [...parts[x.part].children];
    for (const b of x.bars) {
      let t = 0, len = 0;
      for (const e of [...ms[b].children]) {
        const d = +(e.querySelector(':scope > duration')?.textContent || 0);
        if (e.tagName === 'backup') t -= d; else if (e.tagName === 'forward' || e.tagName === 'note' && !e.querySelector(':scope > chord')) t += d;
        len = Math.max(len, t);
        if (/^(note|backup|forward|direction)$/.test(e.tagName)) e.remove();
      }
      const r = new DOMParser().parseFromString(`<note><rest measure="yes"/><duration>${len}</duration><voice>1</voice></note>`, 'text/xml').documentElement;
      const end = [...ms[b].children].find(e => e.tagName === 'barline' && e.getAttribute('location') !== 'left');
      ms[b].insertBefore(doc.importNode(r, true), end || null);
    }
  }
  return new XMLSerializer().serializeToString(doc);
}

// In the middle of a long tie, Verovio needs the end of one tie before the start of the next, or it joins the wrong notes
const tieOrder = xml => xml.replace(/(<tied\b[^>]*type="start"[^>]*\/>)(\s*)(<tied\b[^>]*type="stop"[^>]*\/>)/g, '$3$2$1');

// split: {partIndex: bool} overrides the automatic choice; shared: the joins in force
function buildModel(tk, info, split, shared = []) {
  const mei = new DOMParser().parseFromString(tk.getMEI(), 'text/xml');
  const notes = {}, bars = {}, byStaff = {}, span = {};
  const timemap = tk.renderToTimemap({includeMeasures: true, includeRests: true}), base = id => id.replace(/-rend\d+$/, '');
  for (const e of timemap) {
    for (const id of [...e.on || [], ...e.restsOn || []]) span[base(id)] ||= [e.tstamp, Infinity];
    for (const id of [...e.off || [], ...e.restsOff || []]) { const s = span[base(id)]; if (s && s[1] === Infinity) s[1] = e.tstamp; }
  }
  for (const m of mei.querySelectorAll('measure')) {
    const mid = m.getAttribute('xml:id');
    bars[mid] = m.getAttribute('n') || '';
    for (const st of m.querySelectorAll(':scope > staff')) {
      const n = +st.getAttribute('n'), layers = [...st.querySelectorAll(':scope > layer')].filter(l => l.querySelector('note,rest,mRest'));
      const group = {layers: [], id: mid, busy: []};
      layers.forEach((l, i) => {
        const ns = [...l.querySelectorAll('note')].filter(x => x.getAttribute('pname')).map(x => meiNote(x, n, i, mid));
        ns.forEach(x => { x.midi = tk.getMIDIValuesForElement(x.id).pitch; notes[x.id] = x; });
        group.layers.push(ns);
        group.busy.push(l.querySelector('mRest') ? [[-1, Infinity]] : [...l.querySelectorAll('note,rest')].map(x => span[x.getAttribute('xml:id')]).filter(Boolean));
      });
      const words = {}, all = group.layers.flat(), at = x => span[x.id]?.[0]; // words printed once for two voices on a staff
      for (const x of all) if (x.syl) words[at(x)] ||= x.syl;
      for (const x of all) x.syl ||= words[at(x)] || '';
      (byStaff[n] ||= []).push(group);
    }
  }
  // What voice i of m sings in a bar of a staff they share. Where only one line is written, all sing it
  const voice = (g, i, m) => {
    const pick = ns => {
      const seen = new Map();
      for (const n of ns) { const k = n.chord || n; if (!seen.has(k)) seen.set(k, []); seen.get(k).push(n); }
      return [...seen.values()].flatMap(c => { c.sort((a, b) => b.midi - a.midi); return i < m - 1 ? [c[Math.min(i, c.length - 1)]] : c.length < m ? [c.at(-1)] : c.slice(m - 1); });
    };
    const L = g.layers;
    if (L.length < 2) return pick(L[0] || []);
    const own = Math.min(i, L.length - 1), free = n => { const t = span[n.id]?.[0]; return !g.busy[own].some(([a, b]) => a <= t && t < b); };
    return [...L[own], ...pick(L[own ? own - 1 : 1].filter(free))];
  };
  // Decide what each part is, and which voices it holds
  const channels = [];
  const isKeys = p => KEYS.test(p.name) && !p.lyrics || p.staves > 1 && !p.lyrics && !VOCAL.test(p.name);
  const singers = info.parts.filter(p => !isKeys(p));
  info.parts.forEach((p, pi) => {
    const keys = isKeys(p), staves = Array.from({length: p.staves}, (_, i) => p.first + i);
    const two = s => {
      const g = byStaff[s] || [], used = g.filter(x => x.layers.some(l => l.length));
      return doubled(used) > used.length * .25;
    };
    const doubled = gs => gs.filter(x => x.layers.filter(l => l.length).length > 1 || x.layers.flat().some(n => n.chord)).length;
    // Voices that sing together most of the time and only split in a few bars count too
    const together = new Set(shared.filter(x => x.part === pi || x.with === pi).flatMap(x => x.bars));
    const few = keys || p.staves > 1 ? 0 : doubled((byStaff[p.first] || []).filter((_, b) => !together.has(b)));
    const canSplit = p.staves > 1 || few > 0 || keys && two(staves[0]);
    const doSplit = canSplit && (split[pi] ?? (!keys && (p.staves > 1 || few > 2 || two(staves[0]) && !together.size)));
    const same = singers.length === 4 && singers.every(q => q.name === singers[0].name && q.staves === 1);
    let name = !(same && !keys) && p.name || (keys ? 'Piano' : singers.length === 1 ? 'Voice' : singers.length === 4 ? ['Soprano','Alto','Tenor','Bass'][singers.indexOf(p)] : 'Voice ' + (singers.indexOf(p) + 1));
    const add = (label, list) => { const c = {i: channels.length, part: pi, name: label, keys, canSplit, split: doSplit}; channels.push(c); list.forEach(n => (n.ch ||= []).push(c.i)); };
    const all = s => (byStaff[s] || []).flatMap((g, b) => {
      const on = shared.find(x => x.bars.includes(b) && (x.part === pi || x.with === pi));
      if (!on) return g.layers.flat();
      const who = [on.with, ...shared.filter(x => x.with === on.with && x.bars.includes(b)).map(x => x.part)].sort((a, c) => a - c);
      return voice(g, who.indexOf(pi), who.length);
    });
    if (!doSplit) return add(name, staves.flatMap(all));
    const satb = !keys && staves.length === 2 && staves.every(two);
    staves.forEach((s, si) => {
      const base = staves.length > 1 ? name + (si ? ' lower staff' : ' upper staff') : name;
      if (staves.length > 1 && !two(s)) return add(keys ? name + (si ? ' left hand' : ' right hand') : base, all(s));
      if (keys) return add(name + (si ? ' left hand' : ' right hand'), all(s));
      const up = byStaff[s].flatMap(g => voice(g, 0, 2)), low = byStaff[s].flatMap(g => voice(g, 1, 2));
      const pair = satb ? [['Soprano','Alto'],['Tenor','Bass']][si] : [base + ' 1', base + ' 2'];
      add(pair[0], up); add(pair[1], low);
    });
  });
  const labels = channels.map(c => c.name);
  channels.forEach((c, i) => { if (labels.filter(l => l === c.name).length > 1) c.name += ' ' + (labels.slice(0, i + 1).filter(l => l === labels[i]).length); });

  // Timeline: notes with start and end in ms at the written tempo, repeats played out
  const ties = {};
  for (const t of mei.querySelectorAll('tie')) ties[(t.getAttribute('startid') || '').slice(1)] = (t.getAttribute('endid') || '').slice(1);
  const plain = id => id.replace(/-rend\d+$/, '');
  const open = {}, played = [], measures = [], tempos = [];
  let end = 0;
  for (const e of timemap) {
    const t = e.tstamp;
    end = Math.max(end, t);
    if (e.tempo) tempos.push({t, bpm: e.tempo});
    if (e.measureOn) { const id = plain(e.measureOn); measures.push({t, id, n: bars[id] || String(measures.length + 1)}); }
    for (const id of e.off || []) if (open[id]) { open[id].t1 = t; delete open[id]; }
    for (const id of e.on || []) { const n = notes[plain(id)]; if (n?.ch) played.push(open[id] = {n, t0: t, t1: t}); }
  }
  // A tied note keeps sounding: only its first notehead starts a tone
  const at = new Map(played.map(p => [p.n.id + '@' + p.t0, p]));
  for (const p of played) { p.len = Math.max(p.t1 - p.t0, 60); const q = ties[p.n.id] && at.get(ties[p.n.id] + '@' + p.t1); if (q) { p.tiedTo = q; q.tied = true; } }
  for (const p of played) if (!p.tied) { let q = p; while (q.tiedTo) q = q.tiedTo; p.soundEnd = Math.max(q.t1, p.t0 + 60); }
  const ends = {}; // sung notes that follow each other without a rest are joined
  for (const p of played) if (!p.tied) for (const c of p.n.ch) (ends[c + '@' + Math.round(p.soundEnd)] ||= []).push(p.n.midi);
  for (const p of played) if (!p.tied) { const q = ends[p.n.ch[0] + '@' + Math.round(p.t0)]; p.joined = !!q; p.again = !!q?.includes(p.n.midi); }
  const starts = new Set(played.filter(p => !p.tied).flatMap(p => p.n.ch.map(c => c + '@' + Math.round(p.t0))));
  for (const p of played) if (!p.tied) p.leads = starts.has(p.n.ch[0] + '@' + Math.round(p.soundEnd)); // another note follows at once
  const events = [];
  for (const p of played) {
    events.push({t: p.t0, k: 2, p, sound: !p.tied});
    events.push({t: Math.max(p.t1, p.t0 + 60), k: 1, p});
    if (!p.tied) events.push({t: p.soundEnd, k: 0, p});
  }
  measures.forEach(m => events.push({t: m.t, k: 3, m}));
  events.sort((a, b) => a.t - b.t || a.k - b.k);
  if (!tempos.length) tempos.push({t: 0, bpm: 120});
  return {notes, channels, events, played, measures, tempos, end, mei};
}

function keyName(fifths, mode, style) {
  const n = FIFTHS[fifths + 7 + (mode === 'minor' ? 3 : 0)] || 'C';
  return (style === 'sol' ? SOL[n[0]] + n.slice(1) : n) + (mode === 'minor' ? ' minor' : ' major');
}
function meiFifths(mei) {
  const k = mei.querySelector('keySig[sig],[keysig],[key\\.sig]');
  const v = k?.getAttribute('sig') || k?.getAttribute('keysig') || k?.getAttribute('key.sig') || '0';
  return v === '0' ? 0 : parseInt(v) * (v.endsWith('f') ? -1 : 1);
}
