# Packs the PDF reader into plain script files (app/reader/*.js), so that it also works from a local folder
import base64,io,os,pathlib,zipfile,json,re
H=pathlib.Path.home(); W=H/'web'; S=pathlib.Path(__file__).parent; OUT=S.parent/'app/reader'
SITE=H/'omr/v/lib/python3.13/site-packages/homr'
z=io.BytesIO()
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
    for p in sorted(SITE.rglob('*')):
        if p.is_file() and p.suffix not in('.onnx','.pyc','.zip'): f.write(p,'homr/'+str(p.relative_to(SITE)))
    lic=next(SITE.parent.glob('homr-*.dist-info')); [f.write(p,'homr/licenses/'+p.name) for p in lic.rglob('*LICENSE*')]
one=lambda g:next((W/'full').glob(g)).read_bytes()
D=W/'node_modules'
F={'worker.js':(S/'worker.js').read_bytes(),'onnxruntime.py':(S/'onnxruntime.py').read_bytes(),'pages.py':(S/'pages.py').read_bytes(),'lyrics.py':(S/'lyrics.py').read_bytes(),'systems.py':(S/'systems.py').read_bytes(),'voices.py':(S/'voices.py').read_bytes(),'mend.py':(S/'mend.py').read_bytes(),'fit.py':(S/'fit.py').read_bytes(),'homr.zip':z.getvalue(),
 'pyodide.js':one('pyodide.js'),'pyodide.asm.mjs':one('pyodide.asm.mjs'),'pyodide.asm.wasm':one('pyodide.asm.wasm'),'python_stdlib.zip':one('python_stdlib.zip'),
 'lock.json':json.dumps({'info':json.loads(one('pyodide-lock.json'))['info'],'packages':{}}).encode(),
 'numpy.whl':one('numpy-2*.whl'),'opencv.whl':one('opencv*.whl'),'typing.whl':one('typing*.whl'),'pillow.whl':one('pillow-*.whl'),
 'ort.mjs':(D/'onnxruntime-web/dist/ort-wasm-simd-threaded.mjs').read_bytes(),'ort.wasm':(D/'onnxruntime-web/dist/ort-wasm-simd-threaded.wasm').read_bytes(),
 'pdf.mjs':(D/'pdfjs-dist/legacy/build/pdf.min.mjs').read_bytes(),'pdf.worker.mjs':(D/'pdfjs-dist/legacy/build/pdf.worker.min.mjs').read_bytes()}
for p in (D/'pdfjs-dist/wasm').glob('*.wasm'): F['pdfwasm/'+p.name]=p.read_bytes()
for p in (W/'models').glob('*.onnx'): F[p.name]=p.read_bytes()
T=H/'lyr/node_modules'
F['tess.js']=(T/'tesseract.js-core/tesseract-core-simd-lstm.js').read_bytes(); F['tess.wasm']=(T/'tesseract.js-core/tesseract-core-simd-lstm.wasm').read_bytes()
for l in 'eng deu lat ita fra rus heb'.split(): F[l+'.gz']=(T/f'@tesseract.js-data/{l}/4.0.0_best_int/{l}.traineddata.gz').read_bytes()
OUT.mkdir(exist_ok=True); [p.unlink() for p in OUT.glob('part-*.js')]
LIM=15_000_000; buf=[]; size=0; n=0; total=sum(map(len,F.values()))
def flush():
    global buf,size,n
    if buf: (OUT/f'part-{n:02d}.js').write_text(''.join(buf)); n+=1; buf=[]; size=0
for k,b in F.items():
    for i in range(0,len(b),LIM):
        c=b[i:i+LIM]
        if size+len(c)>LIM: flush()
        buf.append(f'READER.add({json.dumps(k)},{i},{len(b)},"{base64.b64encode(c).decode()}");\n'); size+=len(c)
flush()
(OUT/'parts.js').write_text(f'window.READER_PARTS={n};\n')
print(n,'parts',total>>20,'MB raw',sum(p.stat().st_size for p in OUT.glob('*'))>>20,'MB packed'); print({k:len(v)>>10 for k,v in F.items()})
