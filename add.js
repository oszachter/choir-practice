// The page that fills the choir folder: opens it with the password, changes the list, and saves it locked again.
'use strict';
{
const $ = i => document.getElementById(i), T = SITE.T, F = FOLDER;
let list = [], k, salt, first = false, changing = false, dirty = false, sure;
const WORDS = 'apple arrow autumn bamboo banjo barley basket beacon bell berry birch bishop blanket blossom boat bottle branch brass bread breeze brick bridge bronze brook bucket butter button cabin cactus camel candle canyon carpet carrot castle cedar cello cherry chestnut circle clay cliff clock cloud clover coast cobalt coffee copper coral cotton cradle crane cricket crystal curtain daisy dancer dawn desert diamond dolphin donkey dragon drum eagle earth echo elbow ember emerald engine falcon feather fern fiddle field finger flame flute forest fossil fountain fox garden garlic garnet gate ginger giraffe glacier glove goat granite grape guitar hammer harbor harp harvest hazel helmet heron hill honey horizon horse island ivory jacket jasmine jungle kettle kitten ladder lagoon lake lantern laurel lemon lentil library lily linen lion lizard lobster lotus magnet mango maple marble market meadow melon mirror mitten monkey moon morning moss mountain mustard needle nest nickel night north nutmeg oak oasis ocean olive onion orange orchard organ otter owl oyster paddle palace panda paper parrot peach pearl pebble pencil pepper piano pigeon pillow pine planet plum pocket pond poppy potato prairie pumpkin puzzle quartz rabbit radish rain raven ribbon rice river robin rocket rose ruby saddle saffron sail salmon sand sapphire scarf school shadow sheep shell silver snow sofa spice spider spoon spring squirrel stable star stone storm stove summer sunset swan table teapot temple thistle thunder tiger timber tomato tower train trumpet tulip tunnel turtle umbrella valley vanilla velvet village violet walnut water whale wheat willow window winter wolf yellow zebra'.split(' ');
const pick = () => { const u = new Uint32Array(1), max = Math.floor(2 ** 32 / WORDS.length) * WORDS.length; do crypto.getRandomValues(u); while (u[0] >= max); return WORDS[u[0] % WORDS.length]; };

function ask() { // first screen: open the folder, start it, or choose a new password
  const fresh = first || changing;
  $('h1').textContent = changing ? T('Choose a new password', 'בחירת סיסמה חדשה') : first ? T('Start the choir folder', 'פתיחת תיקייה חדשה') : T('Open the choir folder', 'פתיחת תיקיית המקהלה');
  $('p1').textContent = fresh ? T('Anyone can download the locked file, so the password must be hard to guess. Use at least four random words, and write it down: nobody can recover it.', 'כל אחד יכול להוריד את הקובץ הנעול, ולכן הסיסמה חייבת להיות קשה לניחוש. כדאי להשתמש בארבע מילים אקראיות לפחות ולרשום אותה: אי אפשר לשחזר אותה.') : T('Enter the password that the choir uses now.', 'יש להזין את הסיסמה שהמקהלה משתמשת בה עכשיו.');
  $('open1').textContent = fresh ? T('Use this password', 'שימוש בסיסמה הזו') : T('Open', 'פתיחה'); $('suggest').hidden = !fresh;
  $('s1').hidden = false; $('s2').hidden = $('s3').hidden = true;
}
$('suggest').onclick = () => { $('folderpass').value = Array.from({length: 5}, pick).join(' '); };
$('f1').onsubmit = async e => {
  e.preventDefault(); const p = $('folderpass').value; $('open1').disabled = true; $('e1').textContent = '';
  try {
    if (first || changing) {
      const n = F.tidy(p).length;
      if (n < 4) $('e1').textContent = T('Use at least 4 characters.', 'צריך לפחות 4 תווים.');
      else if (n < 16 && sure !== p) { sure = p; $('e1').textContent = T('This password is easy to guess: anyone can download the locked file and try common words on it. Four random words are much safer. To use this one anyway, press the button again.', 'קל לנחש את הסיסמה הזו: כל אחד יכול להוריד את הקובץ הנעול ולנסות עליו מילים נפוצות. ארבע מילים אקראיות בטוחות הרבה יותר. כדי להשתמש בה בכל זאת, יש ללחוץ שוב על הכפתור.'); }
      else { salt = F.newSalt(); k = await F.key(p, salt); if (changing) dirty = true; first = changing = false; show(); }
    } else {
      $('e1').textContent = T('Opening…', 'פותח…');
      const file = await F.get(await F.newest()); salt = file.salt; k = await F.key(p, salt); list = await F.unlock(file, k); $('e1').textContent = ''; show();
    }
  } catch (x) { $('e1').textContent = x.message === 'password' ? T('That password does not open the folder.', 'הסיסמה לא פותחת את התיקייה.') : T('The folder could not be reached. Check the internet connection.', 'לא ניתן היה להגיע לתיקייה. כדאי לבדוק את החיבור לאינטרנט.'); }
  $('open1').disabled = false;
};
function show() {
  SITE.hold = true; list.sort((a, b) => a.title.localeCompare(b.title));
  $('s1').hidden = true; $('s2').hidden = $('s3').hidden = false; $('save').disabled = !list.length;
  $('count').textContent = list.length ? '' : T('Nothing here yet.', 'עדיין אין כאן יצירות.');
  $('scores').replaceChildren(...list.map((s, n) => {
    const li = document.createElement('li'), i = document.createElement('input'), b = document.createElement('button');
    i.type = 'text'; i.value = s.title; i.id = 'title' + n; i.dir = 'auto'; i.setAttribute('aria-label', T('Name of the score', 'שם היצירה')); i.onchange = () => { s.title = i.value.trim() || s.title; dirty = true; };
    b.textContent = T('Remove', 'הסרה'); b.onclick = () => { if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = T('Really remove?', 'להסיר באמת?'); return; } list = list.filter(x => x !== s); dirty = true; show(); };
    li.append(i, b); return li;
  }));
}
function put(s) { // a score with the same name is replaced and keeps its id, so singers keep their volumes for it
  const old = list.find(x => x.title === s.title); s.id = old ? old.id : 'choir:' + [...crypto.getRandomValues(new Uint8Array(8))].map(x => x.toString(16).padStart(2, '0')).join('');
  list = list.filter(x => x !== old).concat(s); dirty = true;
}
$('fromFile').onclick = () => $('files').click();
$('files').onchange = async e => {
  const bad = [];
  for (const f of [...e.target.files]) try { const xml = await readScoreFile(f); put({title: readParts(xml).title || f.name.replace(/\.[^.]+$/, ''), xml}); } catch { bad.push(f.name); }
  e.target.value = ''; show();
  $('e2').textContent = bad.length ? T(`These could not be read: ${bad.join(', ')}`, `לא ניתן היה לקרוא: ${bad.join(', ')}`) : '';
};
$('fromPlayer').onclick = async () => {
  const own = await F.mine().catch(() => []);
  const d = SITE.box(`<h2>${T('Scores on this device', 'יצירות במכשיר הזה')}</h2><ul class="list"></ul><p class="btns"><button class="go">${T('Add', 'הוספה')}</button><button class="no">${T('Close', 'סגירה')}</button></p>`), ul = d.querySelector('ul');
  if (!own.length) ul.textContent = T('No scores of your own yet. Open one in the player first.', 'עדיין אין יצירות משלך. פתחו קודם יצירה בנגן.');
  own.forEach((s, n) => { const li = document.createElement('li'), c = document.createElement('input'), l = document.createElement('label'); c.type = 'checkbox'; c.id = 'own' + n; l.htmlFor = c.id; l.textContent = s.title; li.append(c, l); ul.append(li); });
  d.querySelector('.go').hidden = !own.length; d.querySelector('.no').onclick = () => d.close();
  d.querySelector('.go').onclick = () => {
    own.forEach((s, n) => {
      if (!d.querySelector('#own' + n).checked) return;
      let st = {}; try { st = JSON.parse(localStorage.getItem('score:' + s.id)) || {}; } catch {}
      const octave = Object.fromEntries(Object.entries(st.ch || {}).filter(([, c]) => c.octave).map(([n, c]) => [n, c.octave]));
      put({title: s.title, xml: s.xml, octave, label: st.label || {}, split: st.split || {}, ...(s.shared && {shared: s.shared}), ...(s.unsure && {unsure: s.unsure})});
    });
    d.close(); show();
  };
};
$('change').onclick = () => { changing = true; $('folderpass').value = ''; ask(); };
$('save').onclick = async () => {
  const d = new Date(), two = n => String(n).padStart(2, '0'); // UTC, so the newest name always sorts last
  const name = `choir-scores-${d.getUTCFullYear()}-${two(d.getUTCMonth() + 1)}-${two(d.getUTCDate())}-${two(d.getUTCHours())}${two(d.getUTCMinutes())}${two(d.getUTCSeconds())}.json`;
  const blob = new Blob([await F.lock(list, k, salt)], {type: 'application/json'});
  if (window.claude) { $('e3').textContent = T('Saving works on the real site, not on this trial page.', 'השמירה עובדת באתר האמיתי, לא בדף הניסיון.'); return; }
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4);
  dirty = false; $('e3').textContent = T(`Saved as ${name}`, `נשמר בשם ${name}`);
};
addEventListener('beforeunload', e => { if (dirty) e.preventDefault(); });
{ // where to upload, worked out from the site's address
  const o = location.hostname.match(/^([\w-]+)\.github\.io$/)?.[1], r = location.pathname.split('/')[1];
  const [a, z] = SITE.he() ? ['פותחים את ', ' וגוררים לשם את הקובץ.'] : ['Open ', ' and drop the file there.'], t = SITE.he() ? 'עמוד ההעלאה ב-GitHub' : 'the upload page on GitHub';
  const l = document.createElement(o ? 'a' : 'span'); l.textContent = t; if (o) { l.href = `https://github.com/${o}/${r}/upload/main/scores`; l.target = '_blank'; l.rel = 'noopener'; }
  $('up').append(a, l, z);
}
F.newest().then(n => { first = !n; ask(); }).catch(() => { ask(); $('e1').textContent = T('The folder could not be reached. Check the internet connection.', 'לא ניתן היה להגיע לתיקייה. כדאי לבדוק את החיבור לאינטרנט.'); });
}
