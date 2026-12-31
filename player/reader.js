// Turns PDFs and photos of sheet music into MusicXML on this device (homr in reader/ does the reading). The reader's own files are only loaded when needed.
'use strict';
const READER = (() => {
  const files = {};
  let got = {};
  let loading;
  const add = (name, at, size, b64) => {
    const s = atob(b64), a = files[name] ||= new Uint8Array(size);
    for (let i = 0; i < s.length; i++) a[at + i] = s.charCodeAt(i);
    got[name] = (got[name] || 0) + s.length;
  };
  const script = src => new Promise((ok, no) => {
    const s = document.createElement('script');
    s.src = src; s.onload = () => { s.remove(); ok(); }; s.onerror = () => { s.remove(); no(Error('reader-missing')); };
    document.head.append(s);
  });
  const load = tell => loading ||= (async () => {
    got = {};
    await script('reader/parts.js');
    const n = window.READER_PARTS;
    for (let i = 0; i < n; i++) { tell({loading: i / n}); await script(`reader/part-${String(i).padStart(2, '0')}.js`); }
    for (const k in files) if (got[k] !== files[k].length) throw Error('reader-missing');
  })().catch(e => { loading = null; throw e; });
  // The libraries ship as modules. A page opened from a folder can only run plain scripts, so they are turned into those
  const text = n => new TextDecoder().decode(files[n]).replaceAll('import.meta.url', '"https://local.invalid/x.js"');
  const plain = name => { const s = document.createElement('script'); s.textContent = `(()=>{${text(name).replace(/export\s*\{[^{}]*\};?\s*$/, '')}\n})()`; document.head.append(s); s.remove(); };
  const wrap = (name, id) => `(()=>{${text(name).replace(new RegExp('export default ' + id + ';[\\s\\S]*$'), '')}\n;self.${id}||=${id}})();\n`;
  const workerCode = () => ["self.importScripts = () => { throw Error('off'); }; // Pyodide refuses plain workers, but only needs modules for loading files\n",
    wrap('ort.mjs', 'ortWasmThreaded'), wrap('pyodide.asm.mjs', '_createPyodideModule'), wrap('pyodide.js', 'loadPyodide'), wrap('tess.js', 'TesseractCore'), text('worker.js')];
  class Data { async fetch({filename}) { const f = files['pdfwasm/' + filename]; if (!f) throw Error(filename); return f.slice(); } }

  // Pages are drawn when their turn comes, so a long PDF does not fill the memory
  async function pagesOf(file) {
    if (/\.pdf$/i.test(file.name) || file.type === 'application/pdf') {
      if (!window.pdfjsLib) { plain('pdf.worker.mjs'); plain('pdf.mjs'); }
      const doc = await pdfjsLib.getDocument({data: new Uint8Array(await file.arrayBuffer()), wasmUrl: 'x/', useWorkerFetch: false, BinaryDataFactory: Data, isEvalSupported: false}).promise;
      return Array.from({length: doc.numPages}, (_, i) => async () => {
        const p = await doc.getPage(i + 1), v1 = p.getViewport({scale: 1});
        const v = p.getViewport({scale: Math.min(300 / 72, 3600 / Math.max(v1.width, v1.height))});
        const c = document.createElement('canvas'); c.width = Math.round(v.width); c.height = Math.round(v.height);
        const g = c.getContext('2d', {willReadFrequently: true});
        await p.render({canvas: c, canvasContext: g, viewport: v, background: '#fff', intent: 'print'}).promise;
        p.cleanup();
        return {...pixels(c, g), pdf: true};
      });
    }
    return [async () => {
      const u = URL.createObjectURL(file), im = new Image();
      im.src = u;
      try { await im.decode(); } catch { throw Error('picture-unreadable'); } finally { setTimeout(() => URL.revokeObjectURL(u), 9e3); }
      const k = Math.min(1, 3600 / Math.max(im.naturalWidth, im.naturalHeight));
      const c = document.createElement('canvas'); c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k);
      const g = c.getContext('2d', {willReadFrequently: true});
      g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height);
      return {...pixels(c, g), pdf: false};
    }];
  }
  const pixels = (c, g) => { const r = {rgba: g.getImageData(0, 0, c.width, c.height).data, width: c.width, height: c.height}; c.width = c.height = 0; return r; };

  let current = null;
  const cancel = () => current?.stop();
  // list: one PDF, or photos that are the pages of one piece. tell({loading: 0..1}), then tell({done: 0..1, page, pages}).
  // Resolves to {xml, pages, notes: {unsure: [bar numbers that don't add up], hidden}}
  // hash names the file, and store keeps what was read of each page, so only new pages are read
  const PAGES = 5, version = 8; // raise PAGES when pages must be read afresh, version when only putting them together changed
  async function hash(list) {
    let a = 0x9dc5, b = 0x811c9dc5, size = 0;
    for (const f of list) { const d = new Uint8Array(await f.arrayBuffer()); size += d.length; for (let i = 0; i < d.length; i++) { a = Math.imul(a ^ d[i], 0x01000193); b = Math.imul(b ^ d[i], 0x5bd1e995) ^ b >>> 15; } }
    return [a >>> 0, b >>> 0, size].map(x => x.toString(36)).join('-');
  }
  async function read(list, title, id, store, tell = () => {}) {
    const workers = [];
    let stop; const stopped = new Promise((_, no) => { stop = () => no(Error('cancelled')); });
    stopped.catch(() => {});
    current = {stop};
    const work = async () => {
      await load(tell);
      tell({loading: 1});
      const pages = (await Promise.all(list.map(pagesOf))).flat(), out = [], ms = [], part = [];
      const key = i => `${PAGES}:${id}:${i}`;
      await Promise.all(pages.map(async (_, i) => { const s = await store.get(key(i)); if (s) { out[i] = s; part[i] = 1; } }));
      const todo = pages.map((_, i) => i).filter(i => !out[i]);
      const mobile = /iPhone|iPad|Android/.test(navigator.userAgent) || navigator.maxTouchPoints > 1;
      const n = mobile ? 1 : Math.min(todo.length || 1, 3, Math.max(1, (navigator.hardwareConcurrency || 2) >> 1), Math.max(1, (navigator.deviceMemory || 8) >> 2));
      let next = 0, last;
      const show = () => tell({done: pages.reduce((a, _, i) => a + (part[i] || 0), 0) / pages.length, page: part.filter(x => x === 1).length, pages: pages.length});
      show();
      await Promise.all(Array.from({length: n}, async (_, nth) => {
        const u = URL.createObjectURL(new Blob(workerCode(), {type: 'text/javascript'})), w = new Worker(u);
        workers.push(w);
        let ok, no, i;
        const wait = () => new Promise((a, b) => { ok = a; no = b; });
        w.onerror = e => no(Error(e.message || 'worker'));
        w.onmessage = ({data: d}) => {
          if (d.kind === 'staff') { part[i] = .5 + .49 * d.done / d.total; show(); }
          else if (d.kind === 'tick') { if (part[i] < .49) { part[i] += (.5 - part[i]) * .016; show(); } }
          else if (d.kind === 'log') (READER.log ||= []).push(d.text);
          else if (d.kind === 'error') no(Error(d.text)); else ok(d);
        };
        let p = wait();
        const send = {}; for (const k in files) if (!/^pdf|^worker|js$/.test(k)) send[k] = files[k];
        if (nth < n - 1) w.postMessage({files: send});
        else { // the last worker takes the files over instead of copying them, which saves memory; the next score loads them again
          w.postMessage({files: send}, Object.values(send).map(f => f.buffer));
          for (const k in send) delete files[k];
          loading = null;
        }
        await p;
        while (next < todo.length) {
          i = todo[next++]; part[i] = .02; show();
          const page = await pages[i]();
          p = wait(); w.postMessage({page}, [page.rgba.buffer]);
          const d = await p;
          out[i] = d.symbols; store.put(key(i), d.symbols); ms[i] = d.ms; part[i] = 1; show();
        }
        if (last) w.terminate(); else last = {w, wait}; // the first to be free puts the score together
      }));
      READER.ms = ms;
      const p = last.wait();
      last.w.postMessage({finish: out, title});
      const r = await p;
      return {xml: r.xml, notes: r.notes, pages: pages.length};
    };
    try { return await Promise.race([work(), stopped]); }
    finally { workers.forEach(w => w.terminate()); current = null; }
  }
  return {add, read, cancel, hash, version};
})();
