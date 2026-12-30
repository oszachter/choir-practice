# Builds the website: python3 build.py OUT [--trial]
# Expects the player's app/ (with app/reader/) and site/ beside this file. --trial makes the private claude.ai page.
import sys,re,json,hashlib,shutil,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent)); from mk import PAGES
H=pathlib.Path(__file__).parent
APP=H/'app' if (H/'app').exists() else H.parents[1]/'sheet-music-player/source/app'
O=pathlib.Path(sys.argv[1]); trial='--trial' in sys.argv
shutil.rmtree(O,ignore_errors=True); (O/'player').mkdir(parents=True); (O/'scores').mkdir()
for n in 'style.css box.css folder.js site.js add.js warmup.js manifest.webmanifest icon-180.png icon-192.png icon-512.png guide-player.png guide-player-he.png'.split():
    if (H/'site'/n).exists(): shutil.copy(H/'site'/n,O/n)
    else: print('no',n)
shutil.copytree(H/'site/fonts',O/'fonts')
for n,t in PAGES.items(): (O/n).write_text(t)
for f in APP.glob('*.js'): shutil.copy(f,O/'player'/f.name)
shutil.copytree(APP/'reader',O/'player/reader')
# only a score that is free to share is built in
s=(O/'player/scores.js').read_text(); L=json.loads(s[s.index('['):s.rindex(']')+1]); L=[x for x in L if x['id']=='demo-lift']; assert len(L)==1
(O/'player/scores.js').write_text('window.SCORES='+json.dumps(L,ensure_ascii=False).replace('</','<\\/')+';\n')
h=(APP/'index.html').read_text()
h=re.sub(r'<meta name="claude:search"[^>]*>\n','',h)
h=h.replace('</style>','''#mineTitle{border-top:1px solid var(--line);padding-top:12px;margin:14px 0 6px}.mybtns{display:flex;gap:6px;flex-wrap:wrap}.mybtns button{flex:1 1 auto;font-size:14px}#unsaved{color:var(--soft);font-size:15px;margin:6px 0}
#home,#warm{color:#fff;text-decoration:none;min-height:44px;display:inline-flex;align-items:center;justify-content:center;white-space:nowrap;padding:0 12px;border:1px solid #fff;border-radius:8px;font-weight:600}
@media(max-width:820px){header{flex-wrap:wrap}header button{padding:0 11px;font-size:15px}#home,#warm{padding:0 10px;font-size:15px}header .lang{display:none}header button{flex:1 1 auto}header select{flex:1 1 165px;order:-1}#home,#warm{order:-2}}
</style>
<link rel="stylesheet" href="../box.css"><link rel="manifest" href="../manifest.webmanifest"><link rel="icon" href="../icon-192.png"><link rel="apple-touch-icon" href="../icon-180.png"><meta name="apple-mobile-web-app-title" content="Choir"><meta name="theme-color" content="#641234">
<script src="../version.js"></script><script src="../folder.js"></script><script src="../site.js"></script>''',1)
h=h.replace('</aside>','<p id="mineTitle"><strong>My scores</strong></p>\n <div class="mybtns"><button id="backup">Back up my scores</button><button id="restore">Restore a backup</button></div><p id="unsaved"></p><input id="restoreFile" type="file" hidden>\n</aside>',1)
h=h.replace('<!--site-->','<a id="home" href="../index.html">Home</a>\n <a id="warm" href="../warmup.html">Warm-up</a>').replace('<button id="openBtn">','<button id="choirBtn">Choir scores</button>\n <button id="openBtn">').replace('<input id="file"','<button class="lang" id="lang">עברית</button>\n <input id="file"')
(O/'player/index.html').write_text(h)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()[:16]
R={p.name:(sha(p),p.stat().st_size) for p in sorted((O/'player/reader').glob('*.js'))}
(O/'version.js').write_text('window.READER_FILES='+json.dumps([[n,*v] for n,v in R.items()])+';\n')
if trial:
    (O/'home.html').write_text((O/'index.html').read_text())
    for p in list(O.glob('*.html'))+[O/'player/index.html']: p.write_text(p.read_text().replace('index.html"','home.html"') if p.parent==O else p.read_text().replace('../index.html"','../home.html"'))
    for p in O.glob('*.html'): p.write_text(p.read_text().replace('player/home.html','player/index.html'))
    (O/'index.html').write_text('''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Choir practice site</title><meta name="claude:search" content="A trial copy of a choir's practice website. It holds a sheet music player with volume, key and tempo for each voice, a password folder of choir scores, and a guide in English and Hebrew. Claret pages with singing notes on a staff."><meta name="viewport" content="width=device-width,initial-scale=1"><style>html,body{height:100%;margin:0;background:#641234}iframe{border:0;width:100%;height:100%;display:block}</style></head><body><iframe src="home.html" title="Choir practice" allow="autoplay; screen-wake-lock"></iframe></body></html>''')
    t=H/'site/trial'; names=[p.name for p in t.glob('choir-scores-*.json')]
    for n in names: shutil.copy(t/n,O/'scores'/n)
    (O/'scores/list.json').write_text(json.dumps(names))
else:
    shutil.copy(H/'site/scores/list.json',O/'scores/list.json')
    F={str(p.relative_to(O)):sha(p) for p in sorted(O.rglob('*')) if p.is_file() and 'reader' not in p.parts and 'scores' not in p.parts and p.suffix!='.txt'}
    v=hashlib.sha256(json.dumps([F,R]).encode()).hexdigest()[:10]
    (O/'sw.js').write_text((H/'site/sw.tmpl.js').read_text().replace('@V',v).replace('@FILES',json.dumps(F,indent=1)).replace('@READER',json.dumps({'player/reader/'+n:x[0] for n,x in R.items()},indent=1)))
    print('version',v)
print(sum(1 for p in O.rglob('*') if p.is_file()),'files',sum(p.stat().st_size for p in O.rglob('*') if p.is_file())>>20,'MB')
