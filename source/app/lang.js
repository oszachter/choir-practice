// The player's words in Hebrew. English is the default; the website sets 'lang'. L`text ${x}` looks the sentence up here, with {} for each value.
'use strict';
const LANG = (() => { try { return window.SITE && localStorage.getItem('lang') === 'he' ? 'he' : 'en'; } catch { return 'en'; } })();
const HE = {
  'Cancel': 'ביטול', 'Close': 'סגירה', 'Parts': 'קולות', 'Open score': 'פתיחת תווים', 'Play': 'נגינה', 'Pause': 'השהיה', 'Loading': 'טוען', 'Key': 'סולם', 'Tempo': 'קצב', 'Loop bars': 'חזרה על תיבות', 'to': 'עד', 'Size': 'גודל',
  'Loading the player…': 'הנגן נטען…', 'Note names': 'שמות התווים', 'Save as PDF': 'שמירה כ-PDF', 'Save as PDF in {}': 'שמירה כ-PDF ב{}', 'Save notation file': 'שמירת קובץ תווים', 'Remove score': 'הסרת היצירה', 'Really remove?': 'להסיר באמת?',
  'Mute': 'השתקה', 'Solo': 'סולו', 'Unmute all': 'ביטול כל ההשתקות', 'Mute the other parts, but not the accompaniment': 'השתקת שאר הקולות, בלי הליווי', 'Mute all other parts': 'השתקת כל שאר הקולות', 'Mine': 'הקול שלי', 'Octave lower': 'אוקטבה למטה', '♪ Voice': '♪ קול', '♪ Piano': '♪ פסנתר', 'Join': 'איחוד', 'Split': 'פיצול', 'Joins {}': 'מצטרף אל {}', 'the other voice': 'הקול השני', '{} volume': 'עוצמה: {}',
  'Rename': 'שינוי שם', 'Name of this part': 'שם הקול', 'This is the part I sing': 'זה הקול שאני שר/ה', 'Change the sound of this part': 'החלפת הצליל של הקול', 'Play and name this part an octave below the written notes': 'הקול יישמע וייקרא אוקטבה מתחת לכתוב',
  'Control this part as one': 'שליטה בקול כיחידה אחת', 'Control each voice or hand separately': 'שליטה נפרדת בכל קול או יד', 'Where the page has one staff for both voices, this part sings it too. Turn off if it rests there.': 'במקום שבו יש חמשה אחת לשני הקולות, גם הקול הזה שר אותה. אפשר לכבות אם הוא שותק שם.',
  'Your note, {}': 'התו שלך, {}', 'Range {} to {}': 'מנעד: {} עד {}', 'Next {}': 'הבא: {}', 'Bar {} of {}': 'תיבה {} מתוך {}', 'Written key': 'הסולם הכתוב',
  'Choose a score': 'בחירת יצירה', 'Back to the start': 'חזרה להתחלה', 'Down a semitone': 'חצי טון למטה', 'Up a semitone': 'חצי טון למעלה', 'Loop from bar': 'חזרה מתיבה', 'Loop to bar': 'חזרה עד תיבה', 'Smaller notes': 'תווים קטנים יותר', 'Larger notes': 'תווים גדולים יותר', 'Parts and volume': 'קולות ועוצמה',
  'Choir folder': 'תיקיית המקהלה', 'On this device': 'במכשיר הזה',
  '{} could not be read. The player opens PDFs, photos and MusicXML files (.musicxml, .xml, .mxl or .zip).': 'לא הצלחתי לקרוא את {}. הנגן פותח קובצי PDF, תמונות וקובצי MusicXML ‏(.musicxml, ‏.xml, ‏.mxl או ‏.zip).',
  'One score is still being read. Open the next one when it is done.': 'יצירה אחת עדיין בקריאה. אפשר לפתוח את הבאה כשהיא תסתיים.', '{} was converted before, so here is the saved score.': '{} כבר הומרה בעבר, והנה הגרסה השמורה.',
  'Starting the reader…': 'מפעיל את הקורא…', 'About {} minutes left.': 'נשארו בערך {} דקות.', 'About {} seconds left.': 'נשארו בערך {} שניות.', 'Reading {}: {} of {} pages done.{} You can keep practising meanwhile.': 'קורא את {}: {} מתוך {} עמודים מוכנים.{} אפשר להמשיך לתרגל בינתיים.',
  'No music was found in {}.': 'לא נמצאו תווים ב-{}.', '{} is ready.': '{} מוכן.', '{} is ready in the list of scores.': '{} מוכן ונמצא ברשימת היצירות.', 'It is saved, so it opens at once next time.': 'הוא נשמר, ובפעם הבאה ייפתח מיד.', 'It could not be saved here, so use “Save notation file” under the parts to keep it.': 'לא ניתן היה לשמור כאן. כדי לא לאבד אותו, יש ללחוץ על ״שמירת קובץ תווים״ מתחת לקולות.',
  'Expect a few wrong notes and syllables.': 'ייתכנו כמה תווים והברות שגויים.', 'Expect a few wrong notes.': 'ייתכנו כמה תווים שגויים.', 'Page {} holds a separate part for an instrument, so it was left out.': 'בעמוד {} יש תפקיד נפרד לכלי נגינה, ולכן הוא לא נכלל.',
  'The PDF reading part could not be downloaded. Check the internet connection and try again.': 'לא ניתן היה להוריד את החלק שקורא PDF. כדאי לבדוק את החיבור לאינטרנט ולנסות שוב.', 'The part that reads PDFs is missing. Keep the “reader” folder next to this file, then try again.': 'החלק שקורא PDF חסר.',
  'This browser cannot open {}. Save it as a JPEG or PDF and try again.': 'הדפדפן לא יכול לפתוח את {}. אפשר לשמור אותו כ-JPEG או PDF ולנסות שוב.', '{} is locked with a password. Save a copy without one and try again.': '{} נעול בסיסמה. יש לשמור עותק ללא סיסמה ולנסות שוב.', 'This device ran out of memory while reading. Try on a computer, or with fewer pages.': 'נגמר הזיכרון במכשיר בזמן הקריאה. כדאי לנסות במחשב, או עם פחות עמודים.', '{} could not be read.': 'לא ניתן היה לקרוא את {}.',
  'These bars do not add up, so check them against the page:': 'אורך התיבות האלה לא מסתדר, וכדאי להשוות אותן לדף:', 'Files cannot be saved from this page here.': 'אי אפשר לשמור קבצים מהדף הזה.', 'Wait a moment, then save again.': 'יש לחכות רגע ולשמור שוב.', 'This app cannot save files. Open the page in a browser to save it.': 'האפליקציה הזו לא יכולה לשמור קבצים. יש לפתוח את הדף בדפדפן.', 'The file could not be saved.': 'לא ניתן היה לשמור את הקובץ.',
  'The PDF could not be made on this device.': 'לא ניתן היה ליצור את ה-PDF במכשיר הזה.', 'Making the PDF…': 'יוצר את ה-PDF…', 'Making the PDF: page {} of {}': 'יוצר את ה-PDF: עמוד {} מתוך {}', 'This score could not be read.': 'לא ניתן היה לקרוא את היצירה.', 'This score could not be drawn.': 'לא ניתן היה להציג את היצירה.',
  'This device is holding the sound back. Tap Play once more.': 'המכשיר חוסם את הצליל. יש ללחוץ שוב על ״נגינה״.', 'Those bars are not in this score.': 'התיבות האלה לא קיימות ביצירה.',
  'Choir scores': 'תווי המקהלה', 'My scores': 'היצירות שלי', 'Back up my scores': 'גיבוי היצירות שלי', 'Restore a backup': 'שחזור מגיבוי', 'Home': 'דף הבית', 'Warm-up': 'חימום',
};
const L = (s, ...v) => { const t = LANG === 'he' && HE[s.join('{}')]; const p = t ? t.split('{}') : s; return p.reduce((a, x, i) => a + (t ? '\u2068' + v[i - 1] + '\u2069' : v[i - 1]) + x); };
const NAMES = {soprano: 'סופרן', alto: 'אלט', tenor: 'טנור', bass: 'בס', baritone: 'בריטון', voice: 'קול', piano: 'פסנתר'};
const partName = n => LANG === 'he' ? n.replace(/^(soprano|alto|tenor|bass|baritone|voice|piano)(?=$| \d+$)/i, w => NAMES[w.toLowerCase()]) : n;
const keyText = k => LANG === 'he' ? k.replace(/^(\S+) (major|minor)$/, (_, n, m) => `\u2066${n}\u2069 ${m === 'major' ? 'מז׳ור' : 'מינור'}`) : k;
if (LANG === 'he') {
  document.documentElement.lang = 'he'; document.documentElement.dir = 'rtl';
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; n = w.nextNode();) { const t = n.data.trim(); if (HE[t]) n.data = n.data.replace(t, HE[t]); }
  document.querySelectorAll('[aria-label]').forEach(e => { const t = HE[e.getAttribute('aria-label')]; if (t) e.setAttribute('aria-label', t); });
}
