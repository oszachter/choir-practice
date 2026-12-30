// Shared by every page of the site: language, updates, working offline, the choir folder's window and the optional PDF reader.
'use strict';
try { if (parent !== window && !window.claude && parent.claude) window.claude = parent.claude; } catch {} // the private trial page
const SITE = window.SITE = (() => {
  const base = FOLDER.base, he = () => { try { return localStorage.getItem('lang') === 'he'; } catch { return false; } };
  const T = (en, h) => he() ? h : en;
  function language(to) { try { localStorage.setItem('lang', to); } catch {} location.reload(); }

  // ---------- updates: a new version is fetched in the background, and used at once if the page was only just opened
  let api, touched = false, fresh = false, hold = false;
  const busy = () => hold || api?.busy || document.querySelector('dialog[open]');
  for (const e of ['pointerdown', 'keydown']) addEventListener(e, () => touched = true, true);
  if ('serviceWorker' in navigator && /^http/.test(location.protocol)) {
    const had = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.register(base + 'sw.js', {scope: base, updateViaCache: 'none'}).then(r => document.addEventListener('visibilitychange', () => { if (!document.hidden) r.update().catch(() => {}); })).catch(() => {});
    navigator.serviceWorker.addEventListener('controllerchange', () => { if (!had) return; if (!touched && !busy()) location.reload(); else fresh = true; });
    document.addEventListener('visibilitychange', () => { if (!document.hidden && fresh && !busy()) location.reload(); });
  }

  function box(html) {
    const d = document.createElement('dialog'); d.className = 'box'; d.innerHTML = html;
    d.addEventListener('close', () => d.remove()); document.body.append(d); d.showModal(); return d;
  }

  // ---------- the PDF reader: big, so only fetched when somebody wants it
  const parts = window.READER_FILES || [], MB = Math.round(parts.reduce((a, p) => a + p[2], 0) / 1e6);
  const at = p => `${base}player/reader/${p[0]}?h=${p[1]}`;
  const digest = async b => [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].slice(0, 8).map(x => x.toString(16).padStart(2, '0')).join('');
  async function readerLeft() { let n = 0; try { const c = await caches.open('reader'); for (const p of parts) if (!await c.match(at(p))) n += p[2]; } catch { return MB; } return Math.ceil(n / 1e6); } // MB still to download: after an update only the changed parts
  async function readerHere() { try { const c = await caches.open('reader'); for (const p of parts) if (!await c.match(at(p))) return false; return parts.length > 0; } catch { return false; } }
  async function readerGet(tell) {
    navigator.storage?.persist?.().catch(() => {});
    const c = await caches.open('reader'), all = parts.reduce((a, p) => a + p[2], 0); let done = 0;
    for (const p of parts) {
      if (!await c.match(at(p))) {
        const r = await fetch(at(p)); if (!r.ok) throw Error('offline');
        const got = [], from = done; let n = 0;
        for (const rd = r.body.getReader();;) { const {done: end, value} = await rd.read(); if (end) break; got.push(value); n += value.length; tell((from + n) / all); }
        const b = await new Blob(got).arrayBuffer(); if (await digest(b) !== p[1]) throw Error('changed');
        await c.put(at(p), new Response(b, {headers: {'Content-Type': 'text/javascript'}}));
      }
      tell((done += p[2]) / all);
    }
  }
  const readerDrop = () => caches.delete('reader');
  let agreed = false;
  async function readerOk() {
    if (agreed || await readerHere()) return true;
    const left = await readerLeft(), some = left < MB - 1;
    return new Promise(ok => {
      const d = box(`<h2>${T('Read PDFs and photos', 'קריאת PDF ותמונות')}</h2><p>${some ? T(`Part of the PDF reader is missing or has been improved. This downloads up to ${left} MB.`, `חלק מקורא ה-PDF חסר או השתפר. ההורדה היא עד ${left} מגה-בייט.`) : T(`This needs a one-time download of up to ${MB} MB, so use Wi-Fi. It stays on this device and then works offline.`, `נדרשת הורדה חד-פעמית של עד ${MB} מגה-בייט, ולכן כדאי להשתמש ב-Wi-Fi. ההורדה נשמרת במכשיר ואחר כך עובדת גם בלי אינטרנט.`)}</p><progress max="1" value="0" hidden></progress><p class="err" role="alert"></p><p class="btns"><button class="go">${T('Download', 'הורדה')}</button><button class="no">${T('Not now', 'לא עכשיו')}</button></p>`);
      const q = s => d.querySelector(s); let open = true;
      d.addEventListener('close', () => { open = false; ok(agreed); });
      q('.no').onclick = () => d.close();
      q('.go').onclick = async () => {
        q('.go').disabled = true; q('progress').hidden = false; q('.err').textContent = '';
        try { await readerGet(x => q('progress').value = x); if (open) { agreed = true; d.close(); } }
        catch (e) {
          if (!window.caches || e.name === 'SecurityError') { agreed = true; return d.close(); } // cannot be kept here, so it loads as it is used
          q('.go').disabled = false; q('.err').textContent = T('The download stopped. Try again, and it continues with the parts still missing.', 'ההורדה נעצרה. אפשר לנסות שוב, והיא תמשיך מהחלקים החסרים.');
        }
      };
    });
  }

  // ---------- the choir folder in the player
  async function choir() {
    const s = await FOLDER.state(), d = box(`<h2>${T('Choir scores', 'תווי המקהלה')}</h2><form><p>${s ? T('The choir folder is open on this device. Enter the password again only if it has changed.', 'תיקיית המקהלה פתוחה במכשיר הזה. צריך להזין שוב את הסיסמה רק אם היא השתנתה.') : T('Enter the password you got from the choir. You only need it once on this device.', 'יש להזין את הסיסמה שקיבלת מהמקהלה. במכשיר הזה צריך אותה רק פעם אחת.')}</p><label for="pass">${T('Password', 'סיסמה')}</label><input id="pass" dir="auto" autocomplete="off" autocapitalize="none" spellcheck="false" required><p class="err" role="alert"></p><p class="btns"><button class="go">${T('Open the folder', 'פתיחת התיקייה')}</button><button type="button" class="no">${T('Close', 'סגירה')}</button></p></form>`);
    const q = s => d.querySelector(s);
    q('.no').onclick = () => d.close();
    q('form').onsubmit = async e => {
      e.preventDefault(); q('.go').disabled = true; q('.err').textContent = T('Opening…', 'פותח…');
      try {
        const list = await FOLDER.enter(q('input').value);
        if (!list) q('.err').textContent = T('The folder is empty for now.', 'התיקייה ריקה בינתיים.');
        else { navigator.storage?.persist?.().catch(() => {}); api.folder(list); d.close(); if (list[0]) api.open(list[0].id); api.say(T(`The choir folder is open. Scores in it: ${list.length}. Find them in the list of scores.`, `תיקיית המקהלה פתוחה. מספר היצירות בה: ${list.length}. הן נמצאות ברשימת היצירות.`)); }
      } catch (x) { q('.err').textContent = x.message === 'password' ? T('That password does not open the folder. Check the spelling.', 'הסיסמה לא פותחת את התיקייה. כדאי לבדוק את האיות.') : T('The folder could not be reached. Check the internet connection and try again.', 'לא ניתן היה להגיע לתיקייה. כדאי לבדוק את החיבור לאינטרנט ולנסות שוב.'); }
      if (d.isConnected) q('.go').disabled = false;
    };
  }
  // ---------- a copy of the person's own scores, kept outside the browser
  async function backup() { // resolves to what to tell the person
    const b = await FOLDER.backup(), d = new Date(), two = n => String(n).padStart(2, '0'), name = `my-scores-${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}.json`;
    if (!b.count) return T('You have not added any scores yet, so there is nothing to back up.', 'עדיין לא הוספת יצירות, ולכן אין מה לגבות.');
    if (window.claude) return T('Backups work on the real site, not on this trial page.', 'הגיבוי עובד באתר האמיתי, לא בדף הניסיון.');
    const file = new File([b.text], name, {type: 'application/json'}), ios = /iP(hone|ad|od)/.test(navigator.userAgent) || /Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
    if (ios && navigator.canShare?.({files: [file]})) { try { await navigator.share({files: [file]}); } catch (e) { if (e.name === 'AbortError') return ''; throw e; } }
    else { const a = document.createElement('a'); a.href = URL.createObjectURL(file); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 6e4); }
    try { localStorage.setItem('backedUp', Date.now()); } catch {}
    return T(`Your scores are in ${name} (${b.count}). Keep it somewhere safe, such as iCloud Drive or Google Drive.`, `היצירות שלך נמצאות בקובץ ${name} (${b.count}). כדאי לשמור אותו במקום בטוח, כמו iCloud Drive או Google Drive.`);
  }
  async function wireBackup(tell, after) {
    const q = i => document.getElementById(i), last = () => { try { return +localStorage.getItem('backedUp') || 0; } catch { return 0; } };
    const show = async () => { const n = (await FOLDER.mine().catch(() => [])).filter(s => (s.at || 0) > last()).length; q('unsaved').textContent = n ? T(`Your own scores not in a backup yet: ${n}`, `יצירות שלך שעדיין לא בגיבוי: ${n}`) : ''; };
    q('backup').onclick = async () => { try { tell(await backup()); } catch { tell(T('The backup could not be saved.', 'לא ניתן היה לשמור את הגיבוי.')); } show(); };
    q('restore').onclick = () => q('restoreFile').click();
    q('restoreFile').onchange = async e => {
      const f = e.target.files[0]; e.target.value = ''; if (!f) return;
      try { const r = await FOLDER.restore(f); tell(T(`Restored ${r.added} of the ${r.total} scores in the backup.`, `שוחזרו ${r.added} מתוך ${r.total} היצירות שבגיבוי.`) + (r.added < r.total ? ' ' + T('The others were already here.', 'השאר כבר היו כאן.') : '')); await after?.(); }
      catch (x) { tell(x.message === 'not-backup' ? T('That is not a backup from this site.', 'זה לא קובץ גיבוי מהאתר הזה.') : T('The backup could not be restored.', 'לא ניתן היה לשחזר את הגיבוי.')); }
      show();
    };
    show(); return show;
  }
  async function start(a) {
    api = a;
    document.getElementById('choirBtn').onclick = choir;
    wireBackup(a.say, a.reload).then(show => { api.changed = show; });
    const look = () => FOLDER.refresh().then(l => { if (l) api.folder(l); }).catch(e => { if (e.message === 'password') api.say(T('The choir folder has a new password. Tap “Choir scores” to enter it. The scores you already have still work.', 'לתיקיית המקהלה יש סיסמה חדשה. יש ללחוץ על ״תווי המקהלה״ כדי להזין אותה. היצירות שכבר אצלך ממשיכות לעבוד.')); });
    look(); let last = Date.now();
    document.addEventListener('visibilitychange', () => { if (!document.hidden && Date.now() - last > 6e5) { last = Date.now(); look(); } });
  }
  return {added: () => api?.changed?.(), wireBackup, T, he, language, box, readerOk, readerHere, readerLeft, readerGet, readerDrop, MB, start, set hold(v) { hold = v; }};
})();
if (SITE.he()) { document.documentElement.lang = 'he'; document.documentElement.dir = 'rtl'; }
addEventListener('DOMContentLoaded', () => document.querySelectorAll('.lang').forEach(b => { b.textContent = SITE.he() ? 'English' : 'עברית'; b.lang = SITE.he() ? 'en' : 'he'; b.onclick = () => SITE.language(SITE.he() ? 'en' : 'he'); }));
