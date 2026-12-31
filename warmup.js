// The choir warm-up: a playlist of exercises that climbs a semitone at a time and comes back down. To add one, add an entry to WARMUP.
// d: semitones above the home note, b: beats, lines: where a new line of notes starts, words: a syllable for each note,
// short: notes from this index on are staccato, start / to / from: home notes (MIDI, low voices): first, highest, lowest.
// A syllable of _ shows nothing under that note. bar: beats in a bar (2 if left out); the piano plays a chord on each bar, and gives the key for one bar.
'use strict';
const WARMUP = [
  {id: 'five-vowels', name: {en: 'i e a o u', he: 'i e a o u'}, how: {en: 'Stay on the 5 for i, e, a, o. The u is short and runs straight down, 4 3 2 1. Keep the a round.', he: 'נשארים על 5 בתנועות ⁦i e a o⁩. התנועה u קצרה ויורדת מיד, 4 3 2 1. שומרים על a עגולה.'},
   why: {en: 'It evens out the vowels: the note and the breath stay the same while only the mouth and tongue move.', he: 'התרגיל מאזן בין התנועות: הצליל והנשימה נשארים אותו דבר, ורק הפה והלשון זזים.'},
   words: {en: 'i e a o u _ _ _ _', he: 'אִי אֶה אָה אוֹ אוּ _ _ _ _'},
   d: [7,7,7,7,7,5,4,2,0], b: [1,1,1,1,.5,.5,.5,.5,2], lines: [0], bpm: 94, start: 48, to: 50, from: 45},
  {id: 'viola', name: {en: 'Viola', he: 'ויולה'}, how: {en: '1 3 5 6 5 3 1 on the word “viola”, in one smooth line.', he: '1 3 5 6 5 3 1 על המילה ״ויולה״, בקו רצוף אחד.'},
   why: {en: 'It practises small jumps without gaps. The word starts on a narrow “i” and opens up.', he: 'התרגיל מאמן קפיצות קטנות בלי הפסקות ביניהן. המילה מתחילה ב־i צרה ונפתחת.'},
   words: {en: 'vi i o o o o la', he: 'וי אי או או או או לה'},
   d: [0,4,7,9,7,4,0], b: [1,1,1,1,1,1,3], lines: [0], bar: 3, bpm: 144, start: 48, to: 55, from: 46},
  {id: 'broccoli', name: {en: 'Broccoli', he: 'ברוקולי'}, how: {en: '5 4 3 2, then 4 3 2 1, smoothly. Then 1 3 5 8 5 3 1, short and light. All on one breath.', he: '5 4 3 2 ואז 4 3 2 1, בקו רצוף. אחר כך 1 3 5 8 5 3 1, קצר וקליל. הכול בנשימה אחת.'},
   why: {en: 'It switches from smooth to short notes and keeps the voice light and quick over an octave.', he: 'התרגיל עובר משירה קשורה לצלילים קצרים, ושומר על קול קליל וזריז לאורך אוקטבה.'},
   words: {en: 'bro o cco li bro o cco li bro o o o o cco li', he: 'ברו או קו לי ברו או קו לי ברו או או או או קו לי'},
   d: [7,5,4,2,5,4,2,0,0,4,7,12,7,4,0], b: [.5,.5,.5,1.5,.5,.5,.5,1.5,.5,.5,.5,.5,.5,.5,1.5], lines: [0, 8], short: 8, bpm: 110, start: 50, to: 53, from: 48},
];
{
const $ = i => document.getElementById(i), T = SITE.T, lang = SITE.he() ? 'he' : 'en';
const load = (k, d) => { try { return JSON.parse(localStorage.getItem('warmup-choir')) ?? d; } catch { return d; } }, set = {high: false, tempo: 100, shift: 0, guide: true, ...load('', {})};
const save = () => { try { localStorage.setItem('warmup-choir', JSON.stringify(set)); } catch {} };
const NOTE = lang === 'he' ? ['Do','Do♯','Re','Mi♭','Mi','Fa','Fa♯','Sol','La♭','La','Si♭','Si'] : ['C','C♯','D','E♭','E','F','F♯','G','A♭','A','B♭','B'], note = m => NOTE[(m % 12 + 12) % 12];
const player = new Player(); let rounds = [], at = -1;

// The whole playlist as one timeline: in each round the piano gives the key for one bar, then the exercise
function build() {
  const events = []; rounds = []; let t = 0;
  WARMUP.forEach((e, item) => {
    const ms = 60000 / e.bpm, bar = e.bar ?? 2, homes = []; for (let m = e.start; m <= e.to; m++) homes.push(m); for (let m = e.to - 1; m >= e.from; m--) homes.push(m);
    const beats = e.b.reduce((a, x) => a + x, 0);
    const put = (midi, ch, from, long) => { const p = {n: {midi, ch: [ch]}, t0: from, soundEnd: from + long}; events.push({t: from, k: 2, p, sound: true}, {t: from + long, k: 0, p}, {t: from + long, k: 1, p}); return p; };
    for (const h of homes) {
      const home = h + set.shift, r = {item, home, t, first: t + bar * ms, notes: []}, chord = (from, long) => [-12, 0, 4, 7].forEach(q => put(home + q, 0, from, long));
      chord(t, (bar - .15) * ms); for (let b = 0; b < beats; b += bar) chord(r.first + b * ms, Math.min(bar, beats - b) * ms * .95);
      let x = r.first; e.d.forEach((d, i) => { const long = e.b[i] * ms; r.notes.push(put(home + d, 1, x, long * (i >= e.short && e.b[i] < 1 ? .6 : .96))); x += long; });
      t = r.first + Math.ceil(beats) * ms; r.end = t; rounds.push(r);
    }
    t += 1500;
  });
  events.sort((a, b) => a.t - b.t || a.k - b.k); player.events = events; player.end = rounds.at(-1).end; player.seekIndex();
}
const mix = () => player.setMix([{octave: +set.high, sound: 'piano', gain: .32}, {octave: +set.high, sound: 'piano', gain: set.guide ? .8 : 0}]);

function draw() { // the notes of the current key, a row for each line of the exercise
  const r = rounds[at], e = WARMUP[r.item], w = $('lane').clientWidth, words = e.words[lang].split(' '), step = 9;
  const cut = [...e.lines, e.d.length], len = cut.slice(1).map((c, i) => e.b.slice(cut[i], c).reduce((a, x) => a + x, 0)), unit = (w - 8) / Math.max(...len); let s = '', top = 0;
  len.forEach((_, l) => { const part = e.d.slice(cut[l], cut[l + 1]), hi = Math.max(...part); let x = 4; for (let i = cut[l]; i < cut[l + 1]; i++) { const long = e.b[i] * unit, y = top + 8 + (hi - e.d[i]) * step, bw = Math.max(8, long * (i >= e.short && e.b[i] < 1 ? .62 : 1) - 3);
    s += `<g id="n${i}"><rect x="${x}" y="${y}" width="${bw}" height="18" rx="5"/><text x="${x + bw / 2}" y="${y + 35}">${words[i] === '_' ? '' : words[i]}</text></g>`; x += long; } top += (hi - Math.min(...part)) * step + 56; });
  $('lane').innerHTML = `<svg width="${w}" height="${top}" role="img" aria-label="${T('The notes to sing', 'התווים לשירה')}">${s}</svg>`;
}
function show(i) {
  if (i === at) return; const old = at; at = i; const r = rounds[i], e = WARMUP[r.item];
  if (old < 0 || rounds[old]?.item !== r.item || !$('keys').children.length) {
    $('exName').textContent = e.name[lang]; $('exHow').textContent = e.how[lang]; $('exWhy').textContent = e.why[lang];
    $('list').replaceChildren(...WARMUP.map((x, n) => { const li = document.createElement('li'), b = document.createElement('button'); b.textContent = x.name[lang]; b.setAttribute('aria-pressed', n === r.item); b.onclick = () => go(rounds.findIndex(q => q.item === n)); li.append(b); return li; }));
    $('list').hidden = WARMUP.length < 2; keys(); speed();
  }
  [...$('keys').children].forEach(b => b.setAttribute('aria-pressed', +b.dataset.r === i)); $('key').textContent = note(r.home); draw();
}
function keys() { $('keys').replaceChildren(...rounds.flatMap((r, i) => { if (r.item !== rounds[at].item) return []; const b = document.createElement('button'); b.textContent = note(r.home); b.dataset.r = i; b.onclick = () => go(i); return [b]; })); }
function go(i) { player.seek(rounds[i].t); show(i); tell(); }
const tell = () => { const r = rounds[at], t = player.now(); $('say').textContent = !player.playing ? T('Press Start. The piano gives the key, then you sing.', 'לוחצים על ״התחלה״. הפסנתר נותן את הסולם, ואז שרים.') : t < r.first ? T('Listen', 'מקשיבים') : T('Sing', 'שרים'); };
function label() { $('go').textContent = player.playing ? T('Stop', 'עצירה') : T('Start', 'התחלה'); speed(); tell(); }
const speed = () => { $('tempoTxt').textContent = Math.round(WARMUP[rounds[at].item].bpm * set.tempo / 100); };
function frame() {
  if (!player.playing) return; const t = player.now(); player.visual.length = 0;
  let i = rounds.findLastIndex(r => r.t <= t); if (i < 0) i = 0; show(i); tell();
  rounds[i].notes.forEach((p, n) => $('n' + n)?.classList.toggle('on', t >= p.t0 && t < p.soundEnd)); requestAnimationFrame(frame);
}
let lock;
async function toggle() {
  if (player.playing) { player.pause(); player.quiet?.pause(); player.pos = rounds[at].t; lock?.release().catch(() => {}); draw(); }
  else { $('go').textContent = T('Loading', 'טוען'); if (!await player.play()) { label(); $('say').textContent = T('This device is holding the sound back. Press Start once more.', 'המכשיר חוסם את הצליל. יש ללחוץ שוב על ״התחלה״.'); return; } frame(); lock = await navigator.wakeLock?.request('screen').catch(() => null); }
  SITE.hold = player.playing; label();
}
player.onend = () => { player.pause(); player.pos = 0; show(0); SITE.hold = false; label(); $('say').textContent = T('Finished. Well done!', 'סיימנו. כל הכבוד!'); };
const shift = d => { if (Math.abs(set.shift + d) > 7) return; const was = player.playing, i = at; if (was) player.pause(); set.shift += d; save(); build(); player.pos = rounds[i].t; player.seekIndex(); at = -1; $('keys').replaceChildren(); show(i); if (was) player.play().then(frame); };
$('go').onclick = toggle; $('down').onclick = () => shift(-1); $('up').onclick = () => shift(1);
$('tempo').value = set.tempo; $('tempo').oninput = e => { set.tempo = +e.target.value; player.setRate(set.tempo / 100); save(); label(); };
const voices = () => { $('low').setAttribute('aria-pressed', !set.high); $('high').setAttribute('aria-pressed', set.high); mix(); };
$('low').onclick = () => { set.high = false; save(); voices(); }; $('high').onclick = () => { set.high = true; save(); voices(); };
$('guide').checked = set.guide; $('guide').onchange = e => { set.guide = e.target.checked; save(); mix(); };
document.addEventListener('visibilitychange', () => { if (document.hidden && IPHONE) { if (player.playing) toggle(); player.stale = true; } });
build(); voices(); player.setRate(set.tempo / 100); show(0); label();
const ro = new ResizeObserver(() => draw()); ro.observe($('lane'));
window.WARM = {player, get rounds() { return rounds; }, get at() { return at; }};
}
