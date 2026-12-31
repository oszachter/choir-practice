// Sampled instruments and a look-ahead scheduler.
'use strict';
const LOUD = 2.2, IPHONE = /iP(hone|ad|od)/.test(navigator.userAgent) || /Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
class Player {
  constructor() { this.rate = 1; this.pos = 0; this.playing = false; this.idx = 0; this.visual = []; this.live = new Map(); this.tones = new Set(); this.past = []; this.mix = []; this.gains = []; this.events = []; this.loop = null; this.bank = {}; }
  // An iPhone in silent mode mutes web sound unless the page plays like a music app: it asks for that, and older systems need a silent recording that plays on
  unmute() {
    try { navigator.audioSession.type = 'playback'; } catch {}
    if (!IPHONE) return;
    if (!this.quiet) {
      const n = 8000, d = new DataView(new ArrayBuffer(44 + n)), txt = (at, s) => [...s].forEach((c, i) => d.setUint8(at + i, c.charCodeAt(0)));
      txt(0, 'RIFF'); d.setUint32(4, 36 + n, true); txt(8, 'WAVEfmt '); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
      d.setUint32(24, 8000, true); d.setUint32(28, 8000, true); d.setUint16(32, 1, true); d.setUint16(34, 8, true); txt(36, 'data'); d.setUint32(40, n, true);
      for (let i = 0; i < n; i++) d.setUint8(44 + i, 128);
      this.quiet = new Audio(URL.createObjectURL(new Blob([d.buffer], {type: 'audio/wav'}))); this.quiet.loop = true; this.quiet.setAttribute('playsinline', '');
    }
    this.quiet.play().catch(() => {});
  }
  open() { // a fresh output; the samples are kept
    this.ctx?.close().catch(() => {});
    this.stale = false; this.gains = []; this.tones.clear(); this.live.clear(); this.horizon = 0;
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.ctx.resume().catch(() => {});
    this.out = this.ctx.createDynamicsCompressor();
    this.out.threshold.value = -12; this.out.ratio.value = 12; this.out.attack.value = .002;
    this.bus = this.ctx.createGain(); this.bus.gain.value = LOUD;
    this.bus.connect(this.out).connect(this.ctx.destination);
    this.setMix(this.mix);
  }
  // Resolves to false when the device holds the sound back
  async init() {
    this.unmute();
    if (!this.ctx || this.stale || this.ctx.state === 'closed') this.open(); // iPhones can leave the old output silent after another app was in front
    this.ready ||= this.decode();
    const wake = () => this.ctx.state === 'running' || Promise.race([this.ctx.resume().catch(() => {}), new Promise(r => setTimeout(r, 1000))]);
    await Promise.all([wake(), this.ready]);
    if (this.ctx.state !== 'running') { this.open(); await wake(); }
    return this.ctx.state === 'running';
  }
  decode() {
    return Promise.all(Object.entries(SAMPLES).map(async ([k, set]) => {
      this.bank[k] = await Promise.all(Object.entries(set).map(async ([m, b]) => {
        const buf = await this.ctx.decodeAudioData(Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer);
        return ({m: +m, trim: TRIM[k][m], ...(k === 'voice' ? this.sustain(buf) : {buf})});
      }));
    }));
  }
  // Blend a stretch of the sample into itself so a sung note can be held for any length
  sustain(b) {
    const sr = b.sampleRate, s = Math.floor(.7 * sr), x = Math.floor(.35 * sr), e = Math.min(b.length - 1, Math.floor(2 * sr));
    const o = this.ctx.createBuffer(b.numberOfChannels, e, sr);
    for (let c = 0; c < b.numberOfChannels; c++) {
      const i = b.getChannelData(c), d = o.getChannelData(c);
      d.set(i.subarray(0, e));
      for (let j = 0; j < x; j++) { const f = j / x * Math.PI / 2; d[e - x + j] = i[e - x + j] * Math.cos(f) + i[s - x + j] * Math.sin(f); }
    }
    return {buf: o, loop: [s / sr, e / sr]};
  }
  setMix(mix) { // [{gain, sound}]
    this.mix = mix;
    if (!this.ctx) return;
    while (this.gains.length < mix.length) { const g = this.ctx.createGain(); g.connect(this.bus); this.gains.push(g); }
    mix.forEach((m, i) => this.gains[i].gain.setTargetAtTime(m.gain, this.ctx.currentTime, .02));
  }
  // joined: the note before runs into this one. It then starts past the slow onset of the sample; again: on the same pitch, so a little onset stays
  tone(midi, ch, when, soft = 1, joined = false, again = false) {
    midi += 12 * (this.mix[ch].octave || 0);
    const kind = this.mix[ch].sound, s = this.bank[kind].reduce((a, b) => Math.abs(b.m - midi) < Math.abs(a.m - midi) ? b : a);
    const src = this.ctx.createBufferSource(), g = this.ctx.createGain(), peak = s.trim[1] * soft;
    src.buffer = s.buf; src.playbackRate.value = 2 ** ((midi - s.m + s.trim[0] / 100) / 12);
    if (s.loop) { src.loop = true; [src.loopStart, src.loopEnd] = s.loop; }
    const legato = joined && kind === 'voice', cut = this.ctx.createGain();
    g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(peak, when + (kind === 'voice' ? legato ? .06 : .05 : .004));
    src.connect(g).connect(cut).connect(this.gains[ch]); src.start(when, legato ? again ? .2 : 0.5 : 0);
    const tone = {
      stop: (t, leads) => { if (leads && kind === 'voice') t += .02; const r = kind === 'voice' ? .05 : .09; g.gain.setTargetAtTime(0, t, r); src.stop(t + r * 7); },
      cut: () => { const t = this.ctx.currentTime; cut.gain.setTargetAtTime(0, t, .025); src.stop(t + .2); }, // also when it is still to come
    };
    this.tones.add(tone); src.onended = () => { this.tones.delete(tone); cut.disconnect(); };
    return tone;
  }
  seekIndex() { let a = 0, b = this.events.length; while (a < b) { const m = a + b >> 1; this.events[m].t < this.pos ? a = m + 1 : b = m; } this.idx = a; }
  silence(when) { for (const v of this.live.values()) v.forEach(x => x.stop(when)); this.live.clear(); }
  cut() { this.tones.forEach(x => x.cut()); this.tones.clear(); this.live.clear(); this.visual = []; this.past = []; }
  // Notes are prepared ahead of time, so where the music is now may still follow from an earlier speed or loop round
  rebase(t0, pos) { this.past = [...this.past.slice(-60), {t0: this.t0, pos: this.pos, rate: this.rate}]; this.t0 = t0; this.pos = pos; }
  now() {
    if (!this.playing) return this.pos;
    const t = this.ctx.currentTime, s = t >= this.t0 ? this : this.past.findLast(x => x.t0 <= t) || this;
    return Math.max(0, s.pos + (t - s.t0) * 1000 * s.rate);
  }
  async play() {
    if (!await this.init()) return false;
    if (this.playing) return true;
    this.t0 = this.ctx.currentTime + .08; this.past = []; this.playing = true; this.seekIndex();
    this.sustained(); this.timer = setInterval(() => this.pump(), 40); this.pump(); return true;
  }
  pause() { if (!this.playing) return; this.pos = this.now(); this.playing = false; clearInterval(this.timer); this.cut(); }
  seek(ms) { const was = this.playing; if (was) { this.cut(); this.t0 = this.ctx.currentTime + .05; } this.pos = ms; this.seekIndex(); if (was) { this.sustained(); this.pump(); } }
  // Starting in the middle of a long note: it sounds from here, instead of silence until the next one
  sustained() {
    for (const e of this.events) {
      if (e.t >= this.pos) break;
      if (e.k === 2 && e.sound && e.p.soundEnd - this.pos > 150) this.live.set(e.p, e.p.n.ch.map(c => this.tone(e.p.n.midi, c, this.t0, e.p.n.ch.length > 1 ? .7 : 1)));
    }
  }
  setRate(r) {
    if (this.playing) { // what is already scheduled stays; the new speed starts after it
      const h = Math.max(this.horizon, this.t0);
      if (h > this.t0) this.rebase(h, this.pos + (h - this.t0) * 1000 * this.rate);
    }
    this.rate = r;
  }
  pump() {
    this.horizon = Math.max(this.horizon && this.horizon < this.ctx.currentTime + 3 ? this.horizon : 0, this.ctx.currentTime + (document.hidden ? 2.5 : .8)); // far enough ahead that scrolling or drawing never delays a note
    for (;;) {
      const e = this.events[this.idx], lim = this.loop ? this.loop[1] : this.end, time = ms => this.t0 + (ms - this.pos) / 1000 / this.rate;
      if (!e || e.t >= lim && (this.loop || e.k === 3)) {
        const w = time(Math.max(lim, this.pos));
        if (w > this.horizon) return;
        this.silence(w);
        if (this.loop) { this.visual.push({w, clear: true}); this.rebase(w, this.loop[0]); this.seekIndex(); continue; }
        if (this.ctx.currentTime >= w) this.onend();
        return;
      }
      const w = time(e.t);
      if (w > this.horizon) return;
      this.idx++;
      if (e.k === 2 && e.sound) this.live.set(e.p, e.p.n.ch.map(c => this.tone(e.p.n.midi, c, w, e.p.n.ch.length > 1 ? .7 : 1, e.p.joined, e.p.again)));
      if (e.k === 0) { this.live.get(e.p)?.forEach(x => x.stop(w, e.p.leads)); this.live.delete(e.p); }
      if (e.k) this.visual.push({w, e});
    }
  }
}
