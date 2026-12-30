// whole-site test: node t.cjs  (serves out/ like GitHub Pages, with scores/list.json filled in the way Jekyll does)
const {chromium}=require('playwright-core'),http=require('http'),fs=require('fs'),path=require('path');
const O=__dirname+'/out',types={html:'text/html',js:'text/javascript',css:'text/css',json:'application/json',png:'image/png',woff2:'font/woff2',webmanifest:'application/json'};let down=false;
http.createServer((q,r)=>{let p=decodeURIComponent(q.url.split('?')[0]).replace('/choir','');if(p.endsWith('/'))p+='index.html';if(down)return r.destroy();
 if(p==='/scores/list.json'){r.writeHead(200,{'Content-Type':types.json});return r.end(JSON.stringify([...fs.readdirSync(O+'/scores').filter(n=>/^choir-scores-/.test(n)),'']))}
 try{const b=fs.readFileSync(O+p);r.writeHead(200,{'Content-Type':types[p.split('.').pop()]||'text/plain'});r.end(b)}catch{r.writeHead(404);r.end()}}).listen(8123);
const U='http://localhost:8123/choir/',log=(...a)=>console.log(...a);
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--autoplay-policy=no-user-gesture-required']});
fs.readdirSync(O+'/scores').filter(n=>/^choir-/.test(n)).forEach(n=>fs.unlinkSync(O+'/scores/'+n));
const mk=async o=>{const c=await b.newContext({acceptDownloads:true,...o}),p=await c.newPage();p.on('pageerror',e=>log('PAGE ERROR',e.message));p.on('console',m=>m.type()==='error'&&log('console',m.text().slice(0,200)));return p};
const ready=p=>p.waitForFunction('window.practice?.model',null,{timeout:20000}),lib=p=>p.$$eval('#library option',o=>o.map(x=>x.text)),save=async(p,sel)=>{const [d]=await Promise.all([p.waitForEvent('download'),p.click(sel)]);const f='/tmp/'+d.suggestedFilename();await d.saveAs(f);return f};
// The owner opens a notation file, names a part, and fills the folder
const A=await mk({viewport:{width:1280,height:850}});await A.goto(U+'player/');await ready(A);
await A.setInputFiles('#file',process.env.XML);await A.waitForTimeout(1500);log('owner library',await lib(A));
await A.goto(U+'add.html');await A.waitForFunction('h1.textContent');log(await A.textContent('#h1'));
await A.fill('#folderpass','short');await A.click('#open1');log(await A.textContent('#e1'));await A.click('#open1');await A.waitForSelector('#s2:not([hidden])');log('short one accepted when pressed again');await A.reload();await A.waitForFunction('h1.textContent');
await A.click('#suggest');const pw=await A.inputValue('#folderpass');log('pw words',pw.split(' ').length);await A.click('#open1');await A.waitForSelector('#s2:not([hidden])');
await A.click('#fromPlayer');await A.waitForSelector('#own0');await A.check('#own0');await A.click('dialog .go');
let f=await save(A,'#save');log('locked',path.basename(f),fs.statSync(f).size,'readable?',/score-partwise/.test(fs.readFileSync(f)));fs.copyFileSync(f,O+'/scores/'+path.basename(f));
// singer on a phone
const S=await mk({viewport:{width:390,height:780},isMobile:true,hasTouch:true});await S.goto(U+'player/');await ready(S);await S.screenshot({path:'/tmp/p1.png'});
await S.tap('#choirBtn');await S.fill('#pass','wrong words here now');await S.tap('dialog .go');await S.waitForFunction(()=>/does not/.test(document.querySelector('dialog .err').textContent));log('wrong password refused');await S.screenshot({path:'/tmp/p2.png'});
await S.fill('#pass',pw.toUpperCase().replaceAll(' ','-')+' ');await S.tap('dialog .go');await S.waitForFunction(()=>!document.querySelector('dialog'));log('singer library',await lib(S),await S.textContent('#msgTxt'));
await S.setInputFiles('#file',process.env.XML2);await S.waitForTimeout(1500);
await S.evaluate(()=>{const v=document.getElementById('vol0');v.value=33;v.oninput()});log('singer adds own',await lib(S));
await S.click('#msgBtn').catch(()=>{});await S.click('#mixBtn');await S.evaluate(()=>document.querySelector('#backup').scrollIntoView());await S.screenshot({path:'/tmp/p3.png'});
const bk=await save(S,'#backup');log('backup',path.basename(bk),fs.statSync(bk).size,await S.textContent('#msgTxt'));
const own=()=>S.evaluate(()=>({lib:[...document.querySelectorAll('#library option')].map(x=>x.text),vol:Object.keys(localStorage).filter(k=>/Linden/.test(k)).map(k=>Object.values(JSON.parse(localStorage[k]).ch)[0].vol),home:document.title}));
await S.waitForFunction(()=>navigator.serviceWorker.controller,null,{timeout:20000});
// an update of the site, with the folder's score removed and another put in
await A.click('#scores button');await A.click('#scores button');await A.setInputFiles('#files',process.env.XML2);await A.waitForTimeout(500);await A.waitForTimeout(1000);f=await save(A,'#save');fs.copyFileSync(f,O+'/scores/'+path.basename(f));
const v0=fs.readFileSync(O+'/sw.js','utf8').match(/VERSION = '(\w+)/)[1];
fs.appendFileSync(__dirname+'/app/audio.js','\nwindow.NEWER = 1;\n');const keep=fs.readdirSync(O+'/scores').filter(n=>/^choir/.test(n)).map(n=>[n,fs.readFileSync(O+'/scores/'+n)]);
require('child_process').execSync('python3 build.py out',{cwd:__dirname});keep.forEach(([n,x])=>fs.writeFileSync(O+'/scores/'+n,x));
let nav=0;S.on('framenavigated',()=>nav++);await S.goto(U+'player/');await S.waitForFunction('window.NEWER&&window.practice?.model',null,{timeout:25000});await S.waitForTimeout(1500);log('after one reopening: new version, loads',nav,await own());
await S.evaluate(()=>caches.keys()).then(k=>log('caches',k));
// offline
down=true;await S.goto(U+'player/');await ready(S);log('offline',await own());await S.goto(U+'guide.html');log('offline guide',await S.title());down=false;
// lost phone: a new one, restored from the backup
const N=await mk({viewport:{width:390,height:780}});await N.goto(U+'player/');await ready(N);await N.setInputFiles('#restoreFile',bk);await N.waitForTimeout(1500);log('new phone',await N.textContent('#msgTxt'),await lib(N),await N.evaluate(()=>Object.keys(localStorage)));
await N.setInputFiles('#restoreFile',process.env.XML);await N.waitForTimeout(500);log(await N.textContent('#msgTxt'));
// password change
await A.click('#change');await A.click('#suggest');const pw2=await A.inputValue('#folderpass');await A.click('#open1');await A.waitForSelector('#s2:not([hidden])');await A.waitForTimeout(1100);f=await save(A,'#save');fs.copyFileSync(f,O+'/scores/'+path.basename(f));
await S.goto(U+'player/');await ready(S);await S.waitForTimeout(1500);log('changed pw:',await S.textContent('#msgTxt'),await lib(S));
// opening an own PDF asks first
await S.setInputFiles('#file',process.env.ANYPDF);await S.waitForSelector('dialog');log('reader:',await S.textContent('dialog p'));await S.tap('dialog .no');
if(process.env.PDF){await S.setInputFiles('#file',process.env.PDF);await S.waitForSelector('dialog');const t=Date.now();await S.tap('dialog .go');await S.waitForFunction(()=>!document.querySelector('dialog'),null,{timeout:60000});log('reader got ms',Date.now()-t);down=true;await S.waitForFunction(()=>/is ready|could not|memory|missing/.test(msgTxt.textContent),null,{timeout:500000});log('offline PDF:',await S.textContent('#msgTxt'));down=false}
await b.close();process.exit()})().catch(e=>{console.log('FAIL',e);process.exit(1)})
