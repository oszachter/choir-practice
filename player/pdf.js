// The score as a PDF for printing, in the key that is on screen: Verovio lays it out on A4, and each page goes in as a sharp grey picture, so words in any alphabet come out right
'use strict';
const PDF = (() => {
  const W = 2480, H = 3508; // A4 at 300 dots an inch
  const enc = s => new TextEncoder().encode(s);
  async function picture(svg) { // {data, filter} of one page
    const u = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'})), im = new Image();
    try { im.src = u; await im.decode(); } catch { throw Error('page'); }
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const g = c.getContext('2d', {willReadFrequently: true});
    g.fillStyle = '#fff'; g.fillRect(0, 0, W, H); g.drawImage(im, 0, 0, W, H);
    URL.revokeObjectURL(u);
    const done = r => { c.width = c.height = 0; return r; };
    if (!window.CompressionStream) {
      const b = await new Promise(r => c.toBlob(r, 'image/jpeg', .85));
      return done({data: new Uint8Array(await b.arrayBuffer()), filter: '/DCTDecode', colour: '/DeviceRGB'});
    }
    const px = g.getImageData(0, 0, W, H).data, grey = new Uint8Array(W * H);
    for (let i = 0; i < grey.length; i++) grey[i] = px[4 * i + 1];
    const s = new Blob([grey]).stream().pipeThrough(new CompressionStream('deflate'));
    return done({data: new Uint8Array(await new Response(s).arrayBuffer()), filter: '/FlateDecode', colour: '/DeviceGray'});
  }
  const hex = s => '<FEFF' + [...Array(s.length).keys()].map(i => s.charCodeAt(i).toString(16).padStart(4, '0')).join('') + '>';
  // svgs: one per page. Resolves to a Blob
  async function make(svgs, title, tell = () => {}) {
    const out = [], at = []; let size = 0;
    const put = x => { const b = typeof x === 'string' ? enc(x) : x; out.push(b); size += b.length; };
    const obj = (n, ...x) => { at[n] = size; put(n + ' 0 obj\n'); x.forEach(put); put('\nendobj\n'); };
    put('%PDF-1.5\n'); put(new Uint8Array([37, 226, 227, 207, 211, 10]));
    obj(1, '<</Type/Catalog/Pages 2 0 R>>');
    obj(2, `<</Type/Pages/Count ${svgs.length}/Kids[${svgs.map((_, i) => 4 + 3 * i + ' 0 R').join(' ')}]>>`);
    obj(3, `<</Title ${hex(title)}>>`);
    const draw = 'q 595.28 0 0 841.89 0 0 cm /P Do Q';
    for (let i = 0; i < svgs.length; i++) {
      tell(i, svgs.length);
      const n = 4 + 3 * i, p = await picture(svgs[i]);
      obj(n, `<</Type/Page/Parent 2 0 R/MediaBox[0 0 595.28 841.89]/Resources<</XObject<</P ${n + 2} 0 R>>>>/Contents ${n + 1} 0 R>>`);
      obj(n + 1, `<</Length ${draw.length}>>stream\n${draw}\nendstream`);
      obj(n + 2, `<</Type/XObject/Subtype/Image/Width ${W}/Height ${H}/BitsPerComponent 8/ColorSpace${p.colour}/Filter${p.filter}/Length ${p.data.length}>>stream\n`, p.data, '\nendstream');
    }
    const x = size;
    put(`xref\n0 ${at.length}\n0000000000 65535 f \n` + at.slice(1).map(o => String(o).padStart(10, '0') + ' 00000 n \n').join('') + `trailer<</Size ${at.length}/Root 1 0 R/Info 3 0 R>>\nstartxref\n${x}\n%%EOF`);
    return new Blob(out, {type: 'application/pdf'});
  }

  // Pages from Verovio, with a heading on the first and the page number on the others
  function pages(xml, {semi, title, under, names, staves}) {
    const doc = new DOMParser().parseFromString(xml, 'text/xml');
    doc.querySelectorAll('part-list > score-part').forEach((p, i) => { if (names[i]) { const n = p.querySelector('part-name'); if (n) n.textContent = names[i]; p.querySelector('part-abbreviation')?.remove(); } });
    const tk = new verovio.toolkit(), head = 210;
    try {
      tk.setOptions({scale: 100, pageWidth: 2100, pageHeight: 2970, pageMarginTop: 130, pageMarginBottom: 130, pageMarginLeft: 130, pageMarginRight: 120, unit: staves <= 3 ? 8 : staves <= 5 ? 7 : 6,
        breaks: 'auto', header: 'none', footer: 'none', svgViewBox: true, lyricSize: 4.8, justifyVertically: true, transpose: semi ? String(semi) : ''});
      if (!tk.loadData(new XMLSerializer().serializeToString(doc))) throw Error('score');
      const n = tk.getPageCount(), out = [];
      for (let i = 1; i <= n; i++) out.push(tk.renderToSVG(i));
      return out.map((svg, i) => {
        const d = new DOMParser().parseFromString(svg, 'image/svg+xml').documentElement;
        const add = (txt, x, y, px, anchor, weight = 'normal') => { const t = document.createElementNS('http://www.w3.org/2000/svg', 'text'); Object.entries({x, y, 'font-size': px, 'text-anchor': anchor, 'font-weight': weight, 'font-family': 'Times, "Times New Roman", serif', fill: '#000'}).forEach(([k, v]) => t.setAttribute(k, v)); t.textContent = txt; wrap.append(t); };
        const wrap = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        Object.entries({width: W, height: H, viewBox: '0 0 2100 2970'}).forEach(([k, v]) => wrap.setAttribute(k, v));
        d.setAttribute('width', 2100); d.setAttribute('height', 2970);
        if (!i) { // the first page makes room by shrinking a little
          const k = (2970 - head) / 2970; d.setAttribute('width', 2100 * k); d.setAttribute('height', 2970 * k); d.setAttribute('x', 2100 * (1 - k) / 2); d.setAttribute('y', head - 20);
          const px = Math.min(76, 1750 / (title.length * .5)); add(title, 1050, 170, px, 'middle', 'bold'); add(under, 1050, 236, 38, 'middle');
        } else add(String(i + 1), 1050, 80, 36, 'middle');
        wrap.prepend(d);
        return new XMLSerializer().serializeToString(wrap);
      });
    } finally { tk.destroy?.(); }
  }
  return {make, pages};
})();
