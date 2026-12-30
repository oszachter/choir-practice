# Bakes scores (add @Part=-1 after the path to sound a part an octave lower)
# Bakes scores into app/scores.js: python3 scores.py id=Title=path ...
import sys,re,json,zipfile,pathlib
out=[]
for a in sys.argv[1:]:
    i,t,p=a.split('=',2)
    p,_,o=p.partition('@')
    if p.endswith('.mxl'):
        z=zipfile.ZipFile(p); r=re.search(r'full-path="([^"]+)"',z.read('META-INF/container.xml').decode())[1]; x=z.read(r).decode()
    else: x=open(p,encoding='utf-8').read()
    out.append({'id':i,'title':t,**({'octave':{o.split('=')[0]:int(o.split('=')[1])}} if o else {}),'xml':re.sub(r'>\s+<','><',x)})
(pathlib.Path(__file__).parent/'app/scores.js').write_text('window.SCORES='+json.dumps(out,ensure_ascii=False).replace('</','<\\/')+';\n')
