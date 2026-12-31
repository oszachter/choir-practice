// Reads pages of sheet music: homr (Python, in Pyodide) with its models run by ONNX Runtime, all inside this worker.
// Files arrive from the page as bytes, so nothing is fetched. reader.js puts Pyodide and ONNX Runtime in front of this script.
'use strict';
const files = {};
let ort, py, reader, done = 0;
const tell = (kind, more) => postMessage({kind, ...more});
const fail = what => {
  const s = ort.stackAlloc(8); ort._OrtGetLastError(s, s + 4);
  const m = ort.getValue(s + 4, '*');
  throw Error(what + ': ' + (m ? ort.UTF8ToString(m) : ''));
};
const str = s => { const n = ort.lengthBytesUTF8(s) + 1, p = ort._malloc(n); ort.stringToUTF8(s, p, n); return p; };
const known = {}, cstr = s => known[s] ||= str(s);
const sessions = {};

self.ortSession = name => {
  const s = sessions[name] ||= (() => {
    const m = files[name], p = ort._malloc(m.length);
    if (!p) throw Error('out of memory');
    ort.HEAPU8.set(m, p);
    const o = ort._OrtCreateSessionOptions(99, true, true, 0, false, 0, 0, 3, 0, 0);
    const h = ort._OrtCreateSession(p, m.length, o);
    ort._free(p); ort._OrtReleaseSessionOptions(o);
    if (!h) fail(name);
    const st = ort.stackSave(), c = ort.stackAlloc(8), out = [];
    ort._OrtGetInputOutputCount(h, c, c + 4);
    const a = ort.getValue(c, 'i32'), b = ort.getValue(c + 4, 'i32');
    for (let i = a; i < a + b; i++) { ort._OrtGetInputOutputMetadata(h, i, c, c + 4); out.push(ort.UTF8ToString(ort.getValue(c, '*'))); }
    ort.stackRestore(st);
    delete files[name];
    return [h, out];
  })();
  return s;
};
const owned = new Map(); // tensors we made keep their data until released
self.ortTensor = (type, bytes, dims) => {
  const b = bytes.getBuffer('u8'), p = ort._malloc(Math.max(8, b.data.length));
  if (!p) throw Error('out of memory');
  ort.HEAPU8.set(b.data, p); const n = b.data.length; b.release();
  const st = ort.stackSave(), d = ort.stackAlloc(4 * dims.length + 4);
  dims.forEach((v, i) => ort.setValue(d + 4 * i, v, 'i32'));
  const t = ort._OrtCreateTensor(type, p, n, d, dims.length, 1);
  ort.stackRestore(st);
  if (!t) fail('tensor');
  owned.set(t, p);
  return t;
};
self.ortRead = t => {
  const st = ort.stackSave(), o = ort.stackAlloc(16);
  if (ort._OrtGetTensorData(t, o, o + 4, o + 8, o + 12)) fail('read');
  const type = ort.getValue(o, 'i32'), p = ort.getValue(o + 4, '*') >>> 0, dp = ort.getValue(o + 8, '*'), dims = [];
  for (let i = 0; i < ort.getValue(o + 12, 'i32'); i++) dims.push(ort.getValue(dp + 4 * i, 'i32'));
  ort._OrtFree(dp); ort.stackRestore(st);
  const size = {1: 4, 2: 1, 3: 1, 6: 4, 7: 8, 9: 1, 11: 8}[type] * dims.reduce((a, b) => a * b, 1);
  return [type, dims, ort.HEAPU8.slice(p, p + size)];
};
self.ortRelease = t => { ort._OrtReleaseTensor(t); if (owned.has(t)) { ort._free(owned.get(t)); owned.delete(t); } };
self.ortRun = (h, ins, outs, handles) => {
  ins = ins.split('\n'); outs = outs.split('\n');
  const st = ort.stackSave(), a = ort.stackAlloc(4 * (2 * ins.length + 2 * outs.length));
  const iv = a + 4 * ins.length, on = iv + 4 * ins.length, ov = on + 4 * outs.length;
  ins.forEach((n, i) => { ort.setValue(a + 4 * i, cstr(n), '*'); ort.setValue(iv + 4 * i, handles[i], '*'); });
  outs.forEach((n, i) => { ort.setValue(on + 4 * i, cstr(n), '*'); ort.setValue(ov + 4 * i, 0, '*'); });
  const o = ort._OrtCreateRunOptions(3, 0, false, 0), e = ort._OrtRun(h, a, iv, ins.length, on, outs.length, ov, o);
  ort._OrtReleaseRunOptions(o);
  if (e) fail('run');
  tell('tick');
  const r = outs.map((_, i) => ort.getValue(ov + 4 * i, '*'));
  ort.stackRestore(st);
  return r;
};

self.tellStaff = (done, total) => tell('staff', {done, total});

// Words: Tesseract, one reader per language
let tess; const tongues = {};
self.languageFile = lang => tongues[lang] ? null : files[lang + '.gz'];
self.addLanguage = (lang, data) => {
  tess.FS.writeFile(`./${lang}.traineddata`, data);
  const a = tongues[lang] = new tess.TessBaseAPI();
  a.Init(null, lang, 1); a.SetVariable('tessedit_pageseg_mode', '7'); a.SetVariable('user_defined_dpi', '300');
  tess.FS.unlink(`./${lang}.traineddata`);
};
self.readLine = (picture, lang) => { // [[word, sureness, [[left, right] of each letter]]]
  const a = tongues[lang];
  tess.FS.writeFile('/input', picture); a.SetImageFile(1, 0); a.Recognize(null);
  const box = a.GetBoxText(0).split('\n').filter(l => l).map(l => { const p = l.split(' '), n = p.length; return [p.slice(0, n - 5).join(' '), +p[n - 5], +p[n - 3]]; });
  let i = 0;
  return a.GetTSVText(0).split('\n').map(l => l.split('\t')).filter(l => l[0] === '5' && l[11].trim()).map(l => {
    const at = []; let t = '';
    while (t.length < l[11].length && i < box.length) { for (const _ of box[i][0]) at.push([box[i][1], box[i][2]]); t += box[i++][0]; }
    return [t, +l[10], at];
  });
};

async function start() {
  self.fetch = async u => { // Pyodide asks for its own files by name
    const n = String(u.url || u).split('/').pop().split('?')[0];
    return files[n] ? new Response(files[n], {headers: {'Content-Type': n.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream'}}) : new Response('', {status: 404});
  };
  ort = await ortWasmThreaded({wasmBinary: files['ort.wasm'], numThreads: 1});
  if (ort._OrtInit(1, 3)) fail('start');
  delete files['ort.wasm'];
  tess = await TesseractCore({wasmBinary: files['tess.wasm'], print() {}, printErr() {}});
  delete files['tess.wasm'];
  py = await loadPyodide({indexURL: 'https://local.invalid/', createPyodideModule: _createPyodideModule, lockFileContents: JSON.parse(new TextDecoder().decode(files['lock.json'])), stdout: () => {}, stderr: s => tell('log', {text: s})});
  const site = py.runPython('import site; site.getsitepackages()[0]');
  for (const w of ['numpy.whl', 'opencv.whl', 'typing.whl', 'pillow.whl']) py.unpackArchive(files[w], 'wheel', {extractDir: site});
  py.unpackArchive(files['homr.zip'], 'zip', {extractDir: '/lib/homr_pkg'});
  py.runPython('import importlib; importlib.invalidate_caches()');
  py.FS.writeFile(site + '/onnxruntime.py', files['onnxruntime.py']);
  for (const n of ['pages.py', 'lyrics.py', 'systems.py', 'voices.py', 'mend.py', 'fit.py']) py.FS.writeFile(`${site}/${n}`, files[n]);
  // homr only reads the numbers of time signatures and long rests if it finds this file; the model itself comes from `files`
  py.runPython("import os; d = '/lib/homr_pkg/homr/number_recognition'; os.makedirs(d, exist_ok=True); open(d + '/numbers_v1.onnx', 'w').close()");
  reader = py.pyimport('pages');
}
let ready;
onmessage = async ({data: d}) => {
  try {
    if (d.files) { Object.assign(files, d.files); ready = start(); await ready; tell('ready'); }
    if (d.page) { await ready; const t = performance.now(); const symbols = reader.read(d.page.rgba, d.page.width, d.page.height, d.page.pdf); tell('page', {symbols, ms: Math.round(performance.now() - t)}); }
    if (d.finish) { const r = reader.finish(d.finish, d.title); tell('score', {xml: r.get(0), notes: r.get(1)}); }
  } catch (e) { tell('error', {text: String(e.message || e)}); }
};
