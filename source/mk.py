# Writes the site's three pages from one frame: mk.py is only used by build.py
def b(en,he,tag='',**k):
    t=tag or 'span'; return f'<{t} class="en">{en}</{t}><{t} class="he" lang="he">{he}</{t}>'
LINKS=[('index.html','Choir practice','תרגול למקהלה'),('player/index.html','Player','נגן'),('warmup.html','Warm-up','חימום'),('guide.html','Guide','מדריך')]
def frame(title,he,desc,hero,body,extra=''):
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#641234">
<link rel="manifest" href="manifest.webmanifest"><link rel="icon" href="icon-192.png"><link rel="apple-touch-icon" href="icon-180.png">
<meta name="apple-mobile-web-app-title" content="Choir">
<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="box.css">
<script src="version.js"></script><script src="folder.js"></script><script src="site.js"></script>
<script>if (SITE.he()) document.title = {he!r};</script>
</head>
<body>
<div class="top"><nav class="in">{''.join(f'<a href="{u}">{b(e,h)}</a>' for u,e,h in LINKS)}<button class="lang" id="lang">עברית</button></nav>
{hero}</div>
<main>{body}</main>
<footer><div class="in"><a href="guide.html">{b('Guide','מדריך')}</a><a href="add.html">{b('Add choir scores','הוספת תווי מקהלה')}</a><a href="licences.html">{b('Licences','רישיונות')}</a></div></footer>
{extra}</body>
</html>
'''
def face(x,y,fill,shade,mouth,flag,d):
    f=f'<path d="M{x+47} {y-150}c4 34 44 40 40 86c-8-26-30-32-40-34z" fill="{fill}"/>' if flag else ''
    return f'''<g class="n" style="animation-delay:{d}s"><path d="M{x+44} {y-8}V{y-150}" stroke="{fill}" stroke-width="7" stroke-linecap="round"/>{f}<ellipse cx="{x}" cy="{y}" rx="50" ry="42" fill="{fill}"/><path d="M{x-46} {y+16}a50 42 0 0 0 95-14a62 50 0 0 1-95 14z" fill="{shade}"/><path d="M{x-29} {y-8}q9-11 18 0M{x+10} {y-8}q9-11 18 0" fill="none" stroke="#3a0a1e" stroke-width="4.5" stroke-linecap="round"/><ellipse cx="{x}" cy="{y+16}" rx="{mouth*.72}" ry="{mouth}" fill="#3a0a1e"/><ellipse cx="{x}" cy="{y+16+mouth*.5}" rx="{mouth*.42}" ry="{mouth*.32}" fill="#e2406f"/></g>'''
def art():
    lines=''.join(f'<path d="M-20 {150+i*42}C260 {110+i*42} 420 {200+i*42} 700 {160+i*42}S1080 {110+i*42} 1240 {150+i*42}" fill="none" stroke="#c0668a" stroke-width="3.5"/>' for i in range(5))
    P=[('#ffd6e2','#f3a9c0'),('#ff8f7a','#e56a5a'),('#ffffff','#f0ccd8'),('#ffb59c','#ee9079')]
    xs=[(130,196,15,0),(300,250,11,1),(480,172,17,0),(660,290,13,1),(830,214,16,0),(1010,262,12,1)]
    return f'<svg viewBox="0 0 1160 400" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><style>.n{{animation:s 2.4s ease-in-out infinite alternate}}@keyframes s{{to{{transform:translateY(-9px)}}}}@media(prefers-reduced-motion:reduce){{.n{{animation:none}}}}</style>{lines}{"".join(face(x,y+34,*P[i%4],m,f,-i*.55) for i,(x,y,m,f) in enumerate(xs))}</svg>'

HOME=frame('Choir practice','תרגול למקהלה','Practise your choir part at home: hear every voice, change the volume, key and tempo, and follow the notes.',
 f'''<div class="hero"><div class="in">{b('Practise your part at home','לתרגל את הקול שלך בבית','h1')}
{b('Hear every voice of the piece, turn yours up, slow it down, and follow the notes as they are sung.','לשמוע כל קול ביצירה, להגביר את הקול שלך, להאט ולעקוב אחרי התווים בזמן השירה.','p')}
<p class="btns"><a class="btn go" href="player/index.html">{b('Open the player','פתיחת הנגן')}</a><a class="btn ghost" href="guide.html">{b('Read the guide','למדריך')}</a></p></div>{art()}</div>''',
 f'''<section><div class="in">{b('What you can do','מה אפשר לעשות','h2')}<div class="three">
<div>{b('Hear your own voice clearly','לשמוע היטב את הקול שלך','h3')}{b('Each part has its own volume. Mute the others, or mute yours and sing it with the choir.','לכל קול יש עוצמה משלו. אפשר להשתיק את האחרים, או להשתיק את שלך ולשיר אותו עם המקהלה.','p')}</div>
<div>{b('Change the key and the tempo','לשנות סולם וקצב','h3')}{b('Move the piece up or down and the notes on the page change with it. Slow a hard passage down and repeat it.','אפשר להעלות או להוריד את היצירה, והתווים בדף משתנים בהתאם. קטע קשה אפשר להאט ולחזור עליו.','p')}</div>
<div>{b('Use your own sheet music','להשתמש בתווים שלך','h3')}{b('Open a PDF or a photo and the player turns it into notes. Your scores stay on your device.','פותחים PDF או תמונה, והנגן הופך אותם לתווים. היצירות שלך נשארות במכשיר שלך.','p')}</div></div></div></section>
<section class="tint"><div class="in pair"><div>{b('Scores from our choir','התווים של המקהלה','h2')}{b('In the player, tap “Choir scores” and enter the password you got from the choir. You need it once on each device.','בנגן לוחצים על ״תווי המקהלה״ ומזינים את הסיסמה שקיבלתם מהמקהלה. צריך אותה פעם אחת בכל מכשיר.','p')}</div><a class="btn go" href="player/index.html">{b('Open the player','פתיחת הנגן')}</a></div></section>
<section id="warmup"><div class="in pair"><div>{b('Choir warm-up','חימום המקהלה','h2')}{b('Sing along with the piano, key by key. Three exercises: i e a o u, Viola and Broccoli.','שרים עם הפסנתר, סולם אחר סולם. שלושה תרגילים: i e a o u, ויולה וברוקולי.','p')}</div><a class="btn go" href="warmup.html">{b('Open the warm-up','פתיחת החימום')}</a></div></section>
<section class="tint"><div class="in pair"><div>{b('Reading PDFs is an extra download','קריאת PDF היא הורדה נוספת','h2')}{b('You don’t need it for the choir’s scores. If you want to open your own PDFs or photos, download it once over Wi-Fi.','אין בה צורך בשביל התווים של המקהלה. מי שרוצה לפתוח PDF או תמונות משלו יכול להוריד אותה פעם אחת ב-Wi-Fi.','p')}
<progress id="prog" max="1" value="0" hidden></progress><p class="err" id="readerMsg" role="status"></p></div><p class="btns"><button id="reader" class="go"></button></p></div></section>
<section><div class="in">{b('Put it on your phone','להתקין בטלפון','h2')}{b('The same link works on iPhone, Android and computers. Add it to your home screen and it opens like an app, also without internet.','אותו קישור עובד באייפון, באנדרואיד ובמחשב. כשמוסיפים אותו למסך הבית הוא נפתח כמו אפליקציה, גם בלי אינטרנט.','p')}<p class="btns"><a class="btn" href="guide.html#phone">{b('Show me how','איך עושים את זה')}</a></p></div></section>''',
 '''<script>
{ // the optional PDF reader
const $ = i => document.getElementById(i), T = SITE.T; let here = false;
const show = async () => { here = await SITE.readerHere(); const left = here ? 0 : await SITE.readerLeft(); $('reader').disabled = false; $('reader').className = here ? '' : 'go'; $('reader').textContent = here ? T('Remove from this device', 'הסרה מהמכשיר') : T(`Download (up to ${left} MB)`, `הורדה (עד ${left} מגה-בייט)`); $('readerMsg').textContent = here ? T('Ready on this device.', 'מוכן במכשיר הזה.') : ''; };
$('reader').onclick = async () => {
  $('reader').disabled = true;
  if (here) { await SITE.readerDrop(); return show(); }
  $('prog').hidden = false; SITE.hold = true;
  try { await SITE.readerGet(x => $('prog').value = x); await show(); } catch { await show(); $('readerMsg').textContent = T('The download stopped. Try again, and it continues with the parts still missing.', 'ההורדה נעצרה. אפשר לנסות שוב, והיא תמשיך מהחלקים החסרים.'); }
  $('prog').hidden = true; SITE.hold = false;
};
show();
}
</script>
''')

S=[('phone','Put it on your phone','להתקין בטלפון',f'''<div class="three"><div><h3>iPhone</h3>{b('<li>Open the link in Safari.</li><li>Tap Share. In newer versions, tap ⋯ first.</li><li>Choose “Add to Home Screen”, then “Add”.</li>','<li>פותחים את הקישור ב-Safari.</li><li>לוחצים על שיתוף. בגרסאות חדשות לוחצים קודם על ⋯.</li><li>בוחרים ״הוספה למסך הבית״ ואז ״הוספה״.</li>','ol')}</div>
<div><h3>Android</h3>{b('<li>Open the link in Chrome.</li><li>Tap ⋮ at the top.</li><li>Choose “Add to Home screen” or “Install app”.</li>','<li>פותחים את הקישור ב-Chrome.</li><li>לוחצים על ⋮ למעלה.</li><li>בוחרים ״הוספה למסך הבית״ או ״התקנת האפליקציה״.</li>','ol')}</div>
<div>{b('Computer','מחשב','h3')}{b('Open the link in any up-to-date browser and bookmark it. A bigger screen is the best place to open long PDFs.','פותחים את הקישור בכל דפדפן מעודכן ושומרים במועדפים. מסך גדול הוא המקום הנוח ביותר לפתיחת קובצי PDF ארוכים.','p')}</div></div>
{b('Do this first, then enter the password and add your scores in the app you open from the icon. On an iPhone the icon keeps its own scores, separate from Safari. If the link opened inside WhatsApp, open it in Safari or Chrome first.','כדאי לעשות את זה קודם, ורק אז להזין את הסיסמה ולהוסיף יצירות באפליקציה שנפתחת מהסמל. באייפון הסמל שומר יצירות משלו, בנפרד מ-Safari. אם הקישור נפתח בתוך WhatsApp, פתחו אותו קודם ב-Safari או ב-Chrome.','p')}'''),
('choir','Open the choir’s scores','לפתוח את תווי המקהלה',b('<li>Open the player and tap “Choir scores”.</li><li>Enter the password you got from the choir. Capitals and hyphens don’t matter.</li><li>Pick a piece from the list of scores.</li>','<li>פותחים את הנגן ולוחצים על ״תווי המקהלה״.</li><li>מזינים את הסיסמה שקיבלתם מהמקהלה. אין הבדל בין אותיות גדולות לקטנות, והמקפים לא חשובים.</li><li>בוחרים יצירה מרשימת היצירות.</li>','ol')+b('New pieces appear by themselves the next time you open the player with internet. Please don’t pass the password or the scores on outside the choir.','יצירות חדשות מופיעות לבד בפעם הבאה שפותחים את הנגן עם אינטרנט. אנא אל תעבירו את הסיסמה או את התווים מחוץ למקהלה.','p')),
('part','Practise your part','לתרגל את הקול שלך',f'''<div class="pair"><div><dl class="keys">'''+''.join(f'<dt>{b(a,c)}</dt><dd>{b(d,e)}</dd>' for a,c,d,e in [
 ('Parts','קולות','On a phone, opens the list of voices. On a computer it is always at the side.','בטלפון, פותח את רשימת הקולות. במחשב היא תמיד בצד.'),
 ('Mine','הקול שלי','Marks the part you sing. Its notes light up in pink, and its name shows in large letters.','מסמן את הקול שלך. התווים שלו נצבעים בוורוד ושם התו מופיע בגדול.'),
 ('Slider, Mute, Solo','מחוון, השתקה, סולו','The slider sets the volume of each voice, and Mute silences it. Solo mutes the other singers and leaves the accompaniment on. “Unmute all” brings everyone back.','המחוון קובע את העוצמה של כל קול, והשתקה משתיקה אותו. סולו משתיק את שאר הזמרים ומשאיר את הליווי. ״ביטול כל ההשתקות״ מחזיר את כולם.'),
 ('Octave lower','אוקטבה למטה','For low voices written in treble clef.','לקולות נמוכים שכתובים במפתח סול.'),
 ('Split','פיצול','Separates two voices that share one staff.','מפריד בין שני קולות שכתובים על אותה חמשה.')])+f'''</dl></div><figure><img src="guide-player.png" width="390" height="780" class="en" alt="The player on a phone with the current note lit up"><img src="guide-player-he.png" width="390" height="780" class="he" alt="הנגן בטלפון, והתו הנוכחי מסומן"></figure></div>'''),
('move','Jump, slow down, repeat','לדלג, להאט, לחזור','<dl class="keys">'+''.join(f'<dt>{b(a,c)}</dt><dd>{b(d,e)}</dd>' for a,c,d,e in [
 ('Tap a note','לחיצה על תו','Hear it and continue from there.','שומעים אותו וממשיכים ממנו.'),
 ('Tap twice','לחיצה כפולה','Jump to that place, anywhere on the page.','דילוג למקום הזה, בכל נקודה בדף.'),
 ('Tempo','קצב','Drag the slider, or type a number of beats per minute.','גוררים את המחוון או מקלידים מספר פעימות לדקה.'),
 ('Loop bars','חזרה על תיבות','Type the first and last bar, then tap it to repeat only those bars.','מקלידים תיבה ראשונה ואחרונה, ואז לוחצים כדי לחזור רק עליהן.'),
 ('Key − and +','סולם − ו-+','Moves everything by a semitone and rewrites the notes.','מזיז הכול בחצי טון וכותב את התווים מחדש.'),
 ('Save as PDF','שמירה כ-PDF','Saves the score in the key on screen, ready to print. It is under the parts.','שומר את היצירה בסולם שעל המסך, מוכנה להדפסה. נמצא מתחת לקולות.'),
 ('Note names','שמות התווים','C D E or Do Re Mi. Also under the parts.','C D E או דו רה מי (Do Re Mi). גם הוא מתחת לקולות.')])+'</dl>'),
('sing','Warm up with the choir','להתחמם עם המקהלה',b('Open “Warm-up” at the top of the page and press Start. The piano gives the key, you sing, and it moves up a semitone each time, then back down. The next exercise follows by itself, or tap its name. Choose low or high voices, and tap a key to go straight to it. Turn off “Play the melody” when you know it by heart.','פותחים את ״חימום״ בראש הדף ולוחצים על ״התחלה״. הפסנתר נותן את הסולם, שרים, ובכל פעם עולים בחצי טון ואז יורדים חזרה. התרגיל הבא מתחיל מעצמו, ואפשר גם ללחוץ על השם שלו. בוחרים קולות נמוכים או גבוהים, ואפשר ללחוץ על סולם כדי לעבור ישר אליו. כשיודעים בעל פה אפשר לכבות את ״לנגן את המנגינה״.','p')),
('own','Add your own sheet music','להוסיף תווים משלך',b('<li>Tap “Open score” and choose a PDF, photos of the pages, or a MusicXML file.</li><li>The first PDF or photo asks to download the reading part, up to about 250 MB. Use Wi-Fi.</li><li>Keep the player open while it reads. Expect a minute or more for each page, and longer on a phone.</li><li>Compare the result with the page. A few wrong notes are normal.</li>','<li>לוחצים על ״פתיחת תווים״ ובוחרים PDF, תמונות של העמודים או קובץ MusicXML.</li><li>בפעם הראשונה תתבקשו להוריד את החלק שקורא PDF, עד כ-250 מגה-בייט. כדאי להשתמש ב-Wi-Fi.</li><li>משאירים את הנגן פתוח בזמן הקריאה. כל עמוד לוקח דקה או יותר, ובטלפון יותר מזה.</li><li>משווים את התוצאה לדף. כמה תווים שגויים הם דבר רגיל.</li>','ol')+b('If a phone runs out of memory, convert the PDF on a computer. Then use “Save notation file” there and open that file on the phone.','אם נגמר הזיכרון בטלפון, המירו את ה-PDF במחשב. אחר כך שמרו שם עם ״שמירת קובץ תווים״ ופתחו את הקובץ בטלפון.','p')),
('keep','Where your scores are kept','איפה היצירות שלך נשמרות',b('Scores you add stay only on your device. Nobody else can see them, and updates to this site or to the choir folder never remove them.','יצירות שמוסיפים נשמרות רק במכשיר שלכם. אף אחד אחר לא רואה אותן, ועדכונים של האתר או של תיקיית המקהלה לא מוחקים אותן.','p')+b('The phone itself can still lose them, if you clear the browser’s data for this site or delete the app’s icon. So keep a backup outside the browser:','הטלפון עצמו עדיין יכול לאבד אותן, אם מנקים את נתוני הדפדפן של האתר או מוחקים את סמל האפליקציה. לכן כדאי לשמור גיבוי מחוץ לדפדפן:','p')+b('<li>In the player, open “Parts” and scroll down to “My scores”.</li><li>Tap “Back up my scores”. All your scores and settings go into one file.</li><li>Keep the file in Files, iCloud Drive or Google Drive.</li><li>To get everything back, or to move to a new phone, tap “Restore a backup” and choose the file. It only adds scores and never deletes any.</li>','<li>בנגן פותחים את ״קולות״ וגוללים למטה אל ״היצירות שלי״.</li><li>לוחצים על ״גיבוי היצירות שלי״. כל היצירות וההגדרות נשמרות בקובץ אחד.</li><li>שומרים את הקובץ ב״קבצים״, ב-iCloud Drive או ב-Google Drive.</li><li>כדי להחזיר הכול, או לעבור לטלפון חדש, לוחצים על ״שחזור מגיבוי״ ובוחרים את הקובץ. השחזור רק מוסיף יצירות ולא מוחק אף אחת.</li>','ol')+b('The choir’s own scores are not in the backup. They come back with the password.','התווים של המקהלה לא נכללים בגיבוי. הם חוזרים עם הסיסמה.','p')),
('help','If something doesn’t work','אם משהו לא עובד','<dl class="keys">'+''.join(f'<dt>{b(a,c)}</dt><dd>{b(d,e)}</dd>' for a,c,d,e in [
 ('No sound','אין צליל','Turn the volume up, tap Pause and then Play again. Check that your part isn’t muted.','מגבירים את העוצמה, לוחצים על השהיה ואז שוב על נגינה. כדאי לוודא שהקול לא מושתק.'),
 ('The password fails','הסיסמה לא נקלטת','Check the spelling, then ask whoever sent it. It may have changed.','בודקים את האיות, ואז שואלים את מי ששלח אותה. ייתכן שהיא השתנתה.'),
 ('A new score is missing','יצירה חדשה חסרה','Close the player and open it again with internet. New scores can take about ten minutes to appear.','סוגרים את הנגן ופותחים שוב עם אינטרנט. יצירות חדשות עשויות להופיע רק אחרי כעשר דקות.')])+'</dl>')]
GUIDE=frame('Player guide','מדריך לנגן','How to install and use the choir practice player.',
 f'''<div class="in" style="padding-block:20px 34px">{b('How to use the player','איך משתמשים בנגן','h1')}<ul class="toc">{''.join(f'<li><a href="#{i}">{b(e,h)}</a></li>' for i,e,h,_ in S)}</ul></div>''',
 ''.join(f'<section id="{i}"{" class=tint" if n%2 else ""}><div class="in">{b(e,h,"h2")}{t}</div></section>' for n,(i,e,h,t) in enumerate(S)))

ADD=frame('Add choir scores','הוספת תווי מקהלה','For the person who looks after the choir folder.',
 f'''<div class="in" style="padding-block:20px 34px">{b('Add choir scores','הוספת תווי מקהלה','h1')}{b('For whoever looks after the choir folder. Everything is locked on this device before it goes to GitHub, where only the site’s owner can put it.','למי שמנהל/ת את תיקיית המקהלה. הכול ננעל במכשיר הזה לפני שהוא עולה ל-GitHub, ורק בעל/ת האתר יכול/ה להעלות אותו לשם.','p')}</div>''',
 f'''<section><div class="in"><div id="s1"><h2 id="h1"></h2><p id="p1"></p><form id="f1"><label for="folderpass">{b('Folder password','סיסמת התיקייה')}</label><input id="folderpass" type="text" dir="auto" autocomplete="off" autocapitalize="none" spellcheck="false"><p class="err" id="e1" role="alert"></p><p class="btns"><button class="go" id="open1"></button><button type="button" id="suggest">{b('Suggest a password','הצעת סיסמה')}</button></p></form></div>
<div id="s2" class="step" hidden>{b('Scores in the folder','היצירות בתיקייה','h2')}<p id="count"></p><ul class="list" id="scores"></ul>
<p class="btns"><button id="fromPlayer">{b('Add from the player on this device','הוספה מהנגן במכשיר הזה')}</button><button id="fromFile">{b('Add notation files','הוספת קובצי תווים')}</button><button id="change">{b('Change the password','החלפת הסיסמה')}</button><input id="files" type="file" accept=".musicxml,.xml,.mxl,.zip" multiple hidden></p>
{b('For a PDF, open it in the player first and check it there. Then add it from the player. The part names you gave and “Octave lower” come along. Add only scores the choir may share.','קובץ PDF פותחים קודם בנגן ובודקים שם. אחר כך מוסיפים אותו מהנגן. שמות הקולות שנתתם ו״אוקטבה למטה״ נשמרים. יש להוסיף רק יצירות שמותר למקהלה לשתף.','p')}<p class="err" id="e2" role="alert"></p></div></div></section>
<section class="tint step" id="s3" hidden><div class="in">{b('Put the folder online','העלאת התיקייה לאתר','h2')}<ol><li>{b('Save the locked file to this device.','שומרים את הקובץ הנעול במכשיר.')}<p class="btns" style="margin:8px 0"><button class="go" id="save">{b('Save the locked file','שמירת הקובץ הנעול')}</button></p><p class="err" id="e3" role="status"></p></li><li><span id="up"></span></li><li>{b('Press the green “Commit changes” button. The choir gets the new scores within about ten minutes.','לוחצים על הכפתור הירוק ״Commit changes״. המקהלה מקבלת את היצירות החדשות תוך כעשר דקות.')}</li></ol>{b('Each file holds the whole folder, so only the newest one is used. Leaving older ones there does no harm, except after a password change: anyone with the old password can still open old files.','כל קובץ מכיל את כל התיקייה, ולכן רק החדש ביותר בשימוש. אין בעיה להשאיר קבצים ישנים, אלא אם הוחלפה הסיסמה: מי שיש לו הסיסמה הישנה עדיין יכול לפתוח את הקבצים הישנים.','p')}</div></section>''',
 '<script src="player/score.js"></script><script src="add.js"></script>\n')
LIC=frame('Licences','רישיונות','Open-source parts used by the player.','<div class="in" style="padding-block:20px 34px">'+b('Licences','רישיונות','h1')+'</div>',
 '''<section dir="ltr" lang="en"><div class="in"><p>The player and this site are free software under the <a href="https://www.gnu.org/licenses/agpl-3.0.html">GNU AGPL 3.0</a>. The full source is in this site’s GitHub repository.</p>
<ul><li>Verovio 6.5.0 draws the music (<a href="https://github.com/rism-digital/verovio">LGPL-3.0</a>).</li><li>The sounds come from FluidR3 GM (MIT).</li><li>The Frank Ruhl Libre typeface (SIL Open Font License).</li><li>The PDF reader uses homr and others, listed in <a href="player/reader/LICENSES.txt">its own licence file</a>. The changes to homr are in the repository under source/reader_src.</li><li>“Lift Every Voice and Sing” by J. Rosamond Johnson and James Weldon Johnson. Public domain, encoded by Michael Scott Asato Cuthbert (CC0).</li></ul></div></section>''')
WARM=frame('Choir warm-up','חימום המקהלה','Sing the choir warm-up along with the piano.','<div class="in" style="padding-block:14px 26px">'+b('Choir warm-up','חימום המקהלה','h1')+'</div>',
 f'''<section style="padding-top:28px"><div class="in"><ul id="list"></ul><div class="warm"><div><h2 id="exName"></h2><p id="exHow"></p></div><div id="key"></div></div><div class="start"><button id="go" class="go"></button><p id="say" role="status"></p></div><div id="lane"></div><div id="keys"></div>
<div class="bar"><div>{b('Key','סולם')}<button id="down" aria-label="Down a semitone">−</button><button id="up" aria-label="Up a semitone">+</button></div><div><label for="tempo">{b('Tempo','קצב')}</label><input id="tempo" type="range" min="50" max="150" step="5"><span id="tempoTxt"></span></div>
<div><button id="low">{b('Low voices','קולות נמוכים')}</button><button id="high">{b('High voices','קולות גבוהים')}</button></div><div><input type="checkbox" id="guide"><label for="guide">{b('Play the melody','לנגן את המנגינה')}</label></div></div>
<p class="small" id="exWhy" style="margin-top:22px"></p></div></section>''','<script src="player/samples.js"></script><script src="player/audio.js"></script><script src="warmup.js"></script>\n')
PAGES={'warmup.html':WARM,'index.html':HOME,'guide.html':GUIDE,'add.html':ADD,'licences.html':LIC}
