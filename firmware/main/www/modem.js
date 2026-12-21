/* Brionix OmniPTT - data modes for the operating page: APRS (1200 baud packet) and SSTV pictures, both ways.
   Copyright (c) 2026 Brionix, MIT License.

   Everything here works on plain audio samples (16 kHz mono) and knows nothing about the page or the radio, so the same
   file runs in the browser (window.Modem) and in the tests on a PC (require("./modem.js")).

     new Modem.AfskReceiver(cb)     .push(Int16Array)    cb(frame) for every packet with a correct checksum
     Modem.afskTransmit(frames)     -> Int16Array         audio of one or more packets
     Modem.ax25 / Modem.aprs        addresses, frames; positions and messages
     new Modem.SstvReceiver(cbs)    .push(Int16Array)    finds pictures by their header and draws them line by line
     Modem.sstvTransmit(mode, rgba) -> Int16Array         audio of one picture                                          */
(function (root) {
"use strict";
const RATE = 16000, TAU = 2 * Math.PI;

/* ------------------------------------------------------------------ AX.25 frames */
const CRC = new Uint16Array(256);
for (let i = 0; i < 256; i++) { let c = i; for (let k = 0; k < 8; k++) c = c & 1 ? (c >> 1) ^ 0x8408 : c >> 1; CRC[i] = c; }
function crc16(b, n) { let c = 0xffff; for (let i = 0; i < n; i++) c = (c >> 8) ^ CRC[(c ^ b[i]) & 0xff]; return c ^ 0xffff; }

const CALL = /^[A-Z0-9]{1,6}(-([0-9]|1[0-5]))?$/;
function address(text, last, flag) {                         // "PA3XYZ-7" -> 7 bytes.  flag: bit 7 of the last one
  const [call, ssid] = text.split("-"), out = new Uint8Array(7);
  for (let i = 0; i < 6; i++) out[i] = (call.charCodeAt(i) || 32) << 1;
  out[6] = (flag ? 0x80 : 0) | 0x60 | (Number(ssid || 0) << 1) | (last ? 1 : 0);
  return out;
}
const ax25 = {
  valid: s => CALL.test(s),
  /* an unnumbered information frame, the only kind APRS uses; without the checksum */
  encode({ dest, src, path = [], info }) {
    const text = typeof info === "string" ? new TextEncoder().encode(info) : info, all = [dest, src, ...path];
    for (const a of all) if (!CALL.test(a)) throw new Error("not a call sign: " + a);
    const out = new Uint8Array(all.length * 7 + 2 + text.length);
    all.forEach((a, i) => out.set(address(a, i === all.length - 1, i === 0), i * 7));
    out.set([0x03, 0xf0], all.length * 7);
    out.set(text, all.length * 7 + 2);
    return out;
  },
  /* bytes without the checksum -> { dest, src, path: [{ call, used }], info (bytes), text } or null when it is no such frame */
  decode(b) {
    const calls = [];
    let p = 0, last = false;
    while (!last) {
      if (p + 7 > b.length || calls.length > 9) return null;
      let call = "";
      for (let i = 0; i < 6; i++) {
        const c = b[p + i] >> 1;
        if ((b[p + i] & 1) || !(c === 32 || (c >= 48 && c <= 57) || (c >= 65 && c <= 90))) return null;
        if (c !== 32) call += String.fromCharCode(c);
      }
      const s = (b[p + 6] >> 1) & 15;
      calls.push({ call: call + (s ? "-" + s : ""), used: !!(b[p + 6] & 0x80) });
      last = !!(b[p + 6] & 1);
      p += 7;
    }
    if (calls.length < 2 || !calls[1].call || p >= b.length) return null;
    const ui = (b[p] & 0xef) === 0x03, info = b.slice(ui ? p + 2 : p + 1);
    let text;
    try { text = new TextDecoder("utf-8", { fatal: true }).decode(info); } catch (e) { text = Array.from(info, c => String.fromCharCode(c)).join(""); }
    return { dest: calls[0].call, src: calls[1].call, path: calls.slice(2), ui, info, text };
  },
};

/* ------------------------------------------------------------------ 1200 baud AFSK, transmit
   Tones 1200 and 2200 Hz; a 0 changes the tone, a 1 keeps it; after five ones a 0 is put in between; 0x7E marks the ends. */
function afskTransmit(frames, { delayMs = 400, tailMs = 40, level = 0.5 } = {}) {
  const tone = [];                                           // per bit: 0 = 1200 Hz, 1 = 2200 Hz
  let cur = 0;
  const bit = b => { if (!b) cur ^= 1; tone.push(cur); };
  const flag = () => { for (let i = 0; i < 8; i++) bit((0x7e >> i) & 1); };
  for (let i = Math.max(1, Math.round(delayMs * 0.15)); i > 0; i--) flag();
  for (const f of frames) {
    const crc = crc16(f, f.length);
    let ones = 0;
    for (const v of [...f, crc & 0xff, crc >> 8])
      for (let i = 0; i < 8; i++) {
        const b = (v >> i) & 1;
        bit(b);
        if (!b) ones = 0; else if (++ones === 5) { bit(0); ones = 0; }
      }
    flag();
  }
  for (let i = Math.round(tailMs * 0.15); i > 0; i--) flag();
  const n = Math.floor(tone.length * RATE / 1200), out = new Int16Array(n), inc = [TAU * 1200 / RATE, TAU * 2200 / RATE];
  let ph = 0;
  for (let i = 0; i < n; i++) { out[i] = Math.round(Math.sin(ph) * level * 32767); ph += inc[tone[Math.floor(i * 1200 / RATE)]]; if (ph > TAU) ph -= TAU; }
  return out;
}

/* ------------------------------------------------------------------ 1200 baud AFSK, receive
   Both tones are measured separately and compared.  A radio's speaker output passes 2200 Hz weaker than 1200 Hz, by an
   amount that differs per radio and per transmitting station, so the comparison is made nine times with different weights,
   each with its own bit clock and frame search; a packet that several of them find is reported once. */
function lowpass(taps, cut) {                                // windowed sinc (Hamming), cut in Hz
  const h = new Float32Array(taps), m = (taps - 1) / 2;
  let sum = 0;
  for (let i = 0; i < taps; i++) { const x = i - m; h[i] = (x ? Math.sin(TAU * cut / RATE * x) / (Math.PI * x) : 2 * cut / RATE) * (0.54 - 0.46 * Math.cos(TAU * i / (taps - 1))); sum += h[i]; }
  for (let i = 0; i < taps; i++) h[i] /= sum;
  return h;
}
class AfskReceiver {
  constructor(onFrame) {
    this.cb = onFrame;
    const band = new Float32Array(41), lo = lowpass(41, 2700), hi = lowpass(41, 800);     // passes about 800 to 2700 Hz
    for (let i = 0; i < 41; i++) band[i] = lo[i] - hi[i];
    this.pre = band;
    this.lp = lowpass(23, 560);
    this.x = new Float32Array(41); this.xp = 0;
    this.q = [0, 1, 2, 3].map(() => new Float32Array(23)); this.qp = 0;
    this.w1 = 0; this.w2 = 0; this.n = 0;
    this.slicers = [];
    for (let k = 0; k < 9; k++) this.slicers.push({ gain: 0.4 * Math.pow(10, k / 8), pll: 0, last: 0, prev: 0, sr: 0, buf: new Uint8Array(400), len: -1, acc: 0, nb: 0, ones: 0 });
    this.recent = [];
  }
  push(pcm) {
    const { pre, lp, x, q, slicers } = this, np = pre.length, nl = lp.length;
    for (let i = 0; i < pcm.length; i++) {
      x[this.xp] = pcm[i] / 32768;
      let v = 0;
      for (let k = 0, j = this.xp; k < np; k++) { v += pre[k] * x[j]; if (--j < 0) j = np - 1; }
      if (++this.xp === np) this.xp = 0;
      q[0][this.qp] = v * Math.cos(this.w1); q[1][this.qp] = v * Math.sin(this.w1);
      q[2][this.qp] = v * Math.cos(this.w2); q[3][this.qp] = v * Math.sin(this.w2);
      if ((this.w1 += TAU * 1200 / RATE) > TAU) this.w1 -= TAU;
      if ((this.w2 += TAU * 2200 / RATE) > TAU) this.w2 -= TAU;
      let a = 0, b = 0, c = 0, d = 0;
      for (let k = 0, j = this.qp; k < nl; k++) { const h = lp[k]; a += h * q[0][j]; b += h * q[1][j]; c += h * q[2][j]; d += h * q[3][j]; if (--j < 0) j = nl - 1; }
      if (++this.qp === nl) this.qp = 0;
      const mark = Math.sqrt(a * a + b * b), space = Math.sqrt(c * c + d * d);
      this.n++;
      for (const s of slicers) {
        const y = mark - space * s.gain > 0 ? 1 : 0;
        if (y !== s.last) { s.last = y; s.pll *= s.len >= 0 ? 0.74 : 0.5; }        // a change of tone belongs halfway between two bits
        if ((s.pll += 1200 / RATE) >= 0.5) { s.pll -= 1; this.bit(s, y); }
      }
    }
  }
  bit(s, y) {
    const b = y === s.prev ? 1 : 0;
    s.prev = y;
    s.sr = ((s.sr >> 1) | (b << 7)) & 0xff;
    if (s.sr === 0x7e) {                                     // flag: end of a frame, or the start of the next
      if (s.len >= 17 && s.nb === 7) this.frame(s.buf.slice(0, s.len));
      s.len = 0; s.nb = 0; s.acc = 0; s.ones = 0;
      return;
    }
    if (s.len < 0) return;
    if (b) { if (++s.ones > 6) { s.len = -1; return; } }
    else { const stuffed = s.ones === 5; s.ones = 0; if (stuffed) return; }
    s.acc = (s.acc >> 1) | (b << 7);
    if (++s.nb === 8) { if (s.len >= s.buf.length) { s.len = -1; return; } s.buf[s.len++] = s.acc; s.nb = 0; s.acc = 0; }
  }
  frame(b) {
    const n = b.length - 2, crc = b[n] | (b[n + 1] << 8);
    if (crc16(b, n) !== crc) return;
    this.recent = this.recent.filter(r => this.n - r.at < RATE / 4);
    if (this.recent.some(r => r.crc === crc && r.len === n)) return;
    this.recent.push({ crc, len: n, at: this.n });
    this.cb(b.slice(0, n));
  }
}

/* ------------------------------------------------------------------ APRS: what is in the packets */
const pad = (v, n) => String(v).padStart(n, "0");
function latText(d) { const a = Math.min(Math.round(Math.abs(d) * 6000), 540000); return pad(Math.floor(a / 6000), 2) + pad(((a % 6000) / 100).toFixed(2), 5) + (d < 0 ? "S" : "N"); }
function lonText(d) { const a = Math.min(Math.round(Math.abs(d) * 6000), 1080000); return pad(Math.floor(a / 6000), 3) + pad(((a % 6000) / 100).toFixed(2), 5) + (d < 0 ? "W" : "E"); }

function plainPosition(s) {                                  // DDMM.mmN/DDDMM.mmE> : digits may be blanked for privacy
  const m = /^(\d\d)([\d ]{2})\.([\d ]{2})([NS])(.)(\d\d\d)([\d ]{2})\.([\d ]{2})([EW])(.)/.exec(s);
  if (!m) return null;
  const min = (a, b) => Number((a + "." + b).replace(/ /g, "5"));
  const lat = Number(m[1]) + min(m[2], m[3]) / 60, lon = Number(m[6]) + min(m[7], m[8]) / 60;
  if (lat > 90 || lon > 180) return null;
  return { lat: m[4] === "S" ? -lat : lat, lon: m[9] === "W" ? -lon : lon, symbol: m[5] + m[10], rest: s.slice(19) };
}
function packedPosition(s) {                                 // /YYYYXXXX$csT : base 91
  if (!/^[\/\\A-Za-j][!-{]{8}[!-~][ -{]{2}./.test(s)) return null;
  const v = i => { let n = 0; for (let k = 0; k < 4; k++) n = n * 91 + s.charCodeAt(i + k) - 33; return n; };
  const out = { lat: 90 - v(1) / 380926, lon: -180 + v(5) / 190463, symbol: s[0] + s[9], rest: s.slice(13) };
  const c = s.charCodeAt(10) - 33, sp = s.charCodeAt(11) - 33, t = s.charCodeAt(12) - 33;
  if (s[10] !== " " && c >= 0 && c < 90 && (t & 0x18) !== 0x10) { out.course = c * 4 || 360; out.speed = (Math.pow(1.08, sp) - 1) * 1.852; }
  return out;
}
function micE(dest, info) {                                  // position squeezed into the destination address and 8 bytes
  const d = dest.split("-")[0];
  if (d.length !== 6 || info.length < 9) return null;
  let lat = "", north = false, west = false, plus = 0;
  for (let i = 0; i < 6; i++) {
    const c = d[i], o = c.charCodeAt(0), hi = o >= 80 && o <= 90;
    if (c >= "0" && c <= "9") lat += c; else if (c >= "A" && c <= "J") lat += String(o - 65); else if (o >= 80 && o <= 89) lat += String(o - 80);
    else if (c === "K" || c === "L" || c === "Z") lat += "5"; else return null;
    if (i === 3) north = hi; else if (i === 4) plus = hi ? 100 : 0; else if (i === 5) west = hi;
  }
  let deg = info[1] - 28 + plus, min = info[2] - 28;
  if (deg >= 180 && deg <= 189) deg -= 80; else if (deg >= 190 && deg <= 199) deg -= 190;
  if (min >= 60) min -= 60;
  const la = Number(lat.slice(0, 2)) + Number(lat.slice(2, 4) + "." + lat.slice(4)) / 60, lo = deg + (min + (info[3] - 28) / 100) / 60;
  if (!(la <= 90) || !(lo >= 0 && lo <= 180) || min < 0) return null;
  let sp = (info[4] - 28) * 10 + Math.floor((info[5] - 28) / 10), co = ((info[5] - 28) % 10) * 100 + info[6] - 28;
  if (sp >= 800) sp -= 800;
  if (co >= 400) co -= 400;
  const rest = Array.from(info.slice(9), c => String.fromCharCode(c)).join("");
  return { lat: north ? la : -la, lon: west ? -lo : lo, symbol: String.fromCharCode(info[8]) + String.fromCharCode(info[7]), speed: sp * 1.852, course: co, rest: rest.replace(/^[ >\]`']/, "").replace(/^.{3}\}/, "") };
}
const aprs = {
  /* a decoded AX.25 frame -> { kind, lat, lon, symbol, comment, course, speed (km/h), to, text, id, ack, name } */
  parse(f) {
    const s = f.text.replace(/[\r\n\0]+$/, ""), t = s[0];       // many stations end a packet with a line break
    const pos = (p, kind, name) => p && { kind, name, lat: p.lat, lon: p.lon, symbol: p.symbol, course: p.course, speed: p.speed, comment: p.rest.trim() };
    let m;
    if (t === "!" || t === "=") { const p = plainPosition(s.slice(1)) || packedPosition(s.slice(1)); if (p) return pos(p, "position"); }
    if ((t === "/" || t === "@") && /^\d{6}[hz\/]$/.test(s.slice(1, 8))) { const p = plainPosition(s.slice(8)) || packedPosition(s.slice(8)); if (p) return pos(p, "position"); }
    if (t === "`" || t === "'") { const p = micE(f.dest, f.info); if (p) return pos(p, "position"); }
    if (t === ";" && s.length > 18) { const p = plainPosition(s.slice(18)) || packedPosition(s.slice(18)); if (p) return pos(p, s[10] === "_" ? "object removed" : "object", s.slice(1, 10).trim()); }
    if (t === ")" && (m = /^\)([^!_]{3,9})([!_])/.exec(s))) { const p = plainPosition(s.slice(m[0].length)) || packedPosition(s.slice(m[0].length)); if (p) return pos(p, m[2] === "_" ? "object removed" : "object", m[1]); }
    if (t === ":" && (m = /^:([^:]{9}):([^{]*)(?:\{(\S{1,5}).*)?$/s.exec(s))) {      // the number goes back as it came, also in the newer form {MM}AA
      const to = m[1].trim(), a = /^(ack|rej)([^ }]{1,5})/.exec(m[2]);
      return a ? { kind: a[1] === "ack" ? "acknowledged" : "refused", to, ack: a[2] } : { kind: "message", to, text: m[2], id: m[3] };
    }
    if (t === ">") return { kind: "status", comment: s.slice(1).replace(/^\d{6}z/, "").trim() };
    if (t === "}") return { kind: "relayed", comment: s.slice(1) };
    if (t === "T" && s[1] === "#") return { kind: "telemetry", comment: s };
    if (t === "_") return { kind: "weather", comment: s.slice(1) };
    return { kind: "packet", comment: s };
  },
  position: (lat, lon, symbol = "/[", comment = "") => "=" + latText(lat) + symbol[0] + lonText(lon) + symbol[1] + comment.replace(/[|~\r\n]/g, " ").slice(0, 43),
  message: (to, text, id) => ":" + to.padEnd(9).slice(0, 9) + ":" + text.replace(/[|~{\r\n]/g, " ").slice(0, 67) + (id ? "{" + id : ""),
  ack: (to, id) => ":" + to.padEnd(9).slice(0, 9) + ":ack" + id,
  DEST: "APZOPT",                                            // APZ... is set aside for software under development
};
function distance(a, b, c, d) {                              // km and degrees from (a, b) to (c, d)
  const r = Math.PI / 180, dl = (d - b) * r, y = Math.sin(dl) * Math.cos(c * r), x = Math.cos(a * r) * Math.sin(c * r) - Math.sin(a * r) * Math.cos(c * r) * Math.cos(dl);
  const h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(dl / 2) ** 2;
  return { km: 12742 * Math.asin(Math.min(1, Math.sqrt(h))), bearing: (Math.atan2(y, x) / r + 360) % 360 };
}

/* ------------------------------------------------------------------ SSTV: the modes
   Times in milliseconds, frequencies in Hz; 1500 is black, 2300 white, 1200 the sync pulse.  After the paper "Proposal for
   SSTV Mode Specifications" (J.L. Barber, Dayton 2000).  A line is a list of parts: [frequency, ms] for a fixed tone,
   [channel, ms] for a row of pixels.  Y1 and Y2 are two picture rows that share their colour parts (the PD modes).      */
const martin = t => [[1200, 4.862], [1500, 0.572], ["G", t], [1500, 0.572], ["B", t], [1500, 0.572], ["R", t], [1500, 0.572]];
const scottie = t => [[1500, 1.5], ["G", t], [1500, 1.5], ["B", t], [1200, 9], [1500, 1.5], ["R", t]];
const pd = t => [[1200, 20], [1500, 2.08], ["Y1", t], ["RY", t], ["BY", t], ["Y2", t]];
const MODES = {
  "Martin M1":  { vis: 44, w: 320, h: 256, line: martin(146.432) },
  "Martin M2":  { vis: 40, w: 320, h: 256, line: martin(73.216) },
  "Scottie S1": { vis: 60, w: 320, h: 256, line: scottie(138.24), start: true },
  "Scottie S2": { vis: 56, w: 320, h: 256, line: scottie(88.064), start: true },
  "Scottie DX": { vis: 76, w: 320, h: 256, line: scottie(345.6), start: true },
  "Robot 36":   { vis: 8,  w: 320, h: 240, line: [[1200, 9], [1500, 3], ["Y1", 88], ["SEL", 4.5], [1900, 1.5], ["C", 44]] },
  "Robot 72":   { vis: 12, w: 320, h: 240, line: [[1200, 9], [1500, 3], ["Y1", 138], [1500, 4.5], [1900, 1.5], ["RY", 69], [2300, 4.5], [1500, 1.5], ["BY", 69]] },
  "PD 50":      { vis: 93, w: 320, h: 256, line: pd(91.52) },
  "PD 90":      { vis: 99, w: 320, h: 256, line: pd(170.24) },
  "PD 120":     { vis: 95, w: 640, h: 496, line: pd(121.6) },
  "PD 160":     { vis: 98, w: 512, h: 400, line: pd(195.584) },
  "PD 180":     { vis: 96, w: 640, h: 496, line: pd(183.04) },
  "PD 240":     { vis: 97, w: 640, h: 496, line: pd(244.48) },
  "PD 290":     { vis: 94, w: 800, h: 616, line: pd(228.8) },
};
for (const name in MODES) {
  const m = MODES[name];
  let t = 0;
  m.name = name;
  m.at = {};                                                 // where each channel starts in the line, and how long it is
  for (const [what, ms] of m.line) { if (what === 1200) { m.sync = t; m.syncLen = ms; } else if (typeof what === "string") m.at[what] = [t, ms]; t += ms; }
  m.period = t;
  m.rows = m.at.Y2 ? 2 : 1;                                  // picture rows per line
  m.lines = m.h / m.rows;
  m.seconds = (910 + (m.start ? 9 : 0) + m.lines * t) / 1000;
}
const clamp = v => v < 0 ? 0 : v > 255 ? 255 : v;
function yuv(y, ry, by, out, o) {                            // luminance and colour differences, 16 to 235 and 16 to 240
  const l = 298.082 * (y - 16);
  out[o] = clamp((l + 408.583 * (ry - 128)) / 256); out[o + 1] = clamp((l - 100.291 * (by - 128) - 208.12 * (ry - 128)) / 256); out[o + 2] = clamp((l + 516.411 * (by - 128)) / 256); out[o + 3] = 255;
}

/* ------------------------------------------------------------------ SSTV, transmit */
function sstvTransmit(name, rgba, { level = 0.5, leadMs = 400, tailMs = 60 } = {}) {
  const m = MODES[name], { w, h } = m;
  if (!m || rgba.length !== w * h * 4) throw new Error("picture does not fit " + name);
  const total = Math.ceil((leadMs + tailMs + m.seconds * 1000) * RATE / 1000), out = new Int16Array(total);
  let pos = 0, t = leadMs, ph = 0;
  pos = Math.round(leadMs * RATE / 1000);                    // silence first: the transmitter needs a moment
  const tone = (f, ms) => {                                  // the end of every tone is computed from the start of the picture: no error adds up
    t += ms;
    const end = Math.min(total, Math.round(t * RATE / 1000)), inc = TAU * f / RATE;
    for (; pos < end; pos++) { out[pos] = Math.round(Math.sin(ph) * level * 32767); if ((ph += inc) > TAU) ph -= TAU; }
  };
  const px = (x, y, c) => rgba[(y * w + x) * 4 + c];
  const value = {
    R: (x, y) => px(x, y, 0), G: (x, y) => px(x, y, 1), B: (x, y) => px(x, y, 2),
    Y: (x, y) => 16 + (65.738 * px(x, y, 0) + 129.057 * px(x, y, 1) + 25.064 * px(x, y, 2)) / 256,
    RY: (x, y) => 128 + (112.439 * px(x, y, 0) - 94.154 * px(x, y, 1) - 18.285 * px(x, y, 2)) / 256,
    BY: (x, y) => 128 + (-37.945 * px(x, y, 0) - 74.494 * px(x, y, 1) + 112.439 * px(x, y, 2)) / 256,
  };
  const row = (get, ms) => { for (let x = 0; x < w; x++) tone(1500 + clamp(get(x)) * 800 / 255, ms / w); };
  const pair = (get, y) => { const a = Math.min(y, h - 1), b = Math.min(a + 1, h - 1); return x => (get(x, a) + get(x, b)) / 2; };
  tone(1900, 300); tone(1200, 10); tone(1900, 300); tone(1200, 30);
  let ones = 0;
  for (let i = 0; i < 7; i++) { const b = (m.vis >> i) & 1; ones += b; tone(b ? 1100 : 1300, 30); }
  tone(ones & 1 ? 1100 : 1300, 30); tone(1200, 30);
  if (m.start) tone(1200, 9);
  for (let l = 0; l < m.lines; l++) {
    const y = l * m.rows;
    for (const [what, ms] of m.line) {
      if (typeof what === "number") tone(what, ms);
      else if (what === "SEL") tone(l & 1 ? 2300 : 1500, ms);                       // Robot 36: which colour follows
      else if (what === "C") row(pair(l & 1 ? value.BY : value.RY, y & ~1), ms);
      else if (what === "Y1") row(x => value.Y(x, y), ms);
      else if (what === "Y2") row(x => value.Y(x, y + 1), ms);
      else if (what.length === 2) row(m.rows === 2 ? pair(value[what], y) : x => value[what](x, y), ms);
      else row(x => value[what](x, y), ms);
    }
  }
  return out;
}

/* ------------------------------------------------------------------ SSTV, receive
   The audio is mixed down around 1750 Hz.  From every sample the product with the one before it is kept: its angle is the
   frequency at that moment, and the angle of a sum of products the frequency over a longer stretch.
   A picture starts with its header (1900 Hz, a 1200 Hz start bit, eight bits of 1100 or 1300 Hz with even parity).  Lines
   are drawn as they come in, each at the place where its own sync pulse says it is; when the picture is complete it is
   drawn once more along the line that fits all sync pulses, which takes out the slant of a transmitter whose clock runs
   differently. */
const MID = 1750, KEEP = 2 * RATE, RING = 32768;
class SstvReceiver {
  /* cbs: start(mode), rows(first, count, picture), done(picture, complete).  picture = { mode, w, h, rgba, rows } */
  constructor(cbs) {
    this.cbs = cbs;
    this.h = lowpass(39, 760);
    this.br = new Float32Array(39); this.bi = new Float32Array(39); this.bp = 0;
    this.ph = 0; this.lr = 0; this.li = 0;
    this.zr = new Float32Array(RING); this.zi = new Float32Array(RING);       // the last 2 s of the mixed-down signal, for the header
    this.re = new Float32Array(1 << 20); this.im = new Float32Array(1 << 20);
    this.base = 0; this.n = 0;                               // products kept: numbers base to n-1
    this.next = RATE;                                        // where the search for a header has got to
    this.pic = null;
  }
  push(pcm) { for (let i = 0; i < pcm.length; i += 1600) this.take(pcm.subarray(i, i + 1600)); }     // in pieces: the header search looks back 2 s
  take(pcm) {
    const { h, br, bi } = this, nt = h.length, inc = TAU * MID / RATE;
    if (this.n - this.base + pcm.length > this.re.length) this.room(pcm.length);
    for (let i = 0; i < pcm.length; i++) {
      const v = pcm[i] / 32768;
      br[this.bp] = v * Math.cos(this.ph); bi[this.bp] = -v * Math.sin(this.ph);
      if ((this.ph += inc) > TAU) this.ph -= TAU;
      let a = 0, b = 0;
      for (let k = 0, j = this.bp; k < nt; k++) { a += h[k] * br[j]; b += h[k] * bi[j]; if (--j < 0) j = nt - 1; }
      if (++this.bp === nt) this.bp = 0;
      this.zr[this.n % RING] = a; this.zi[this.n % RING] = b;
      const o = this.n++ - this.base;
      this.re[o] = a * this.lr + b * this.li; this.im[o] = b * this.lr - a * this.li;
      this.lr = a; this.li = b;
    }
    if (this.pic) this.draw(); else this.search();
  }
  room(more) {                                               // forget what is no longer needed; grow for a long picture, and shrink again after it
    const from = Math.max(this.base, this.pic ? this.pic.t0 - RATE : this.n - KEEP), have = this.n - from, off = from - this.base;
    let re = this.re, im = this.im, size = this.pic ? re.length : 1 << 20;
    while (have + more > size) size *= 2;
    if (size !== re.length) { re = new Float32Array(size); im = new Float32Array(size); }
    re.set(this.re.subarray(off, off + have)); im.set(this.im.subarray(off, off + have));
    this.re = re; this.im = im; this.base = from;
  }
  freq(a, b) {                                               // mean frequency from sample a to b (fractions allowed), in Hz
    let r = 0, i = 0;
    const s = Math.max(0, Math.round(a) - this.base), e = Math.min(this.n - this.base, Math.max(s + 1, Math.round(b) - this.base));
    for (let k = s; k < e; k++) { r += this.re[k]; i += this.im[k]; }
    return MID + Math.atan2(i, r) * RATE / TAU;
  }
  tone(a, f, ms = 26) {                                      // how much of the 26 ms from sample a on is a tone of f Hz: 0 to 1
    const len = Math.round(ms * RATE / 1000), s = Math.round(a), w = TAU * (f - MID) / RATE, cw = Math.cos(w), sw = Math.sin(w);
    let r = 0, i = 0, e = 0, c = 1, d = 0;
    for (let k = 0; k < len; k++) {
      const x = this.zr[(s + k) % RING], y = this.zi[(s + k) % RING], t = c * cw - d * sw;
      r += x * c + y * d; i += y * c - x * d; e += x * x + y * y;
      d = c * sw + d * cw; c = t;
    }
    return e > 1e-9 ? (r * r + i * i) / (e * len) : 0;
  }
  /* ---- header: looked for every 4 ms; T is the start of the start bit.  The sender may be up to 90 Hz off (on shortwave) */
  search() {
    const ms = RATE / 1000;
    for (; this.next + 330 * ms < this.n; this.next += 4 * ms) {
      const T = this.next;
      let off = 0, best = 0.2;
      for (let o = -90; o <= 90; o += 15) { const c = this.tone(T - 40 * ms, 1900 + o); if (c > best) { best = c; off = o; } }
      if (best === 0.2 || this.tone(T + 2 * ms, 1200 + off) < 0.2) continue;
      let hit = this.header(T, off);
      if (!hit) continue;
      /* the exact start and offset: where the header fits best */
      for (const [reach, step, fine] of [[16, 1, 10], [1.5, 0.25, 4]]) {
        const { at, off: o0 } = hit;
        for (let d = -reach; d <= reach; d += step) for (let o = -fine; o <= fine; o += fine) { const r = this.header(at + d * ms, o0 + o); if (r && r.score > hit.score) hit = r; }
      }
      const mode = Object.values(MODES).find(m => m.vis === hit.code);
      if (!mode) { this.next += 300 * ms; continue; }
      this.begin(mode, hit.at + 300 * ms, hit.off);
      return;
    }
  }
  header(T, off) {
    const ms = RATE / 1000, slot = (i, f) => this.tone(T + (30 * i + 2) * ms, f + off);
    let code = 0, ones = 0, score = slot(0, 1200) + slot(9, 1200);
    for (let i = 1; i <= 6; i++) score += this.tone(T - (40 * i) * ms, 1900 + off) / 2;
    if (score < 1.2) return null;
    for (let i = 0; i < 8; i++) {
      const one = slot(i + 1, 1100), zero = slot(i + 1, 1300);
      if (Math.max(one, zero) < 0.12 || Math.max(one, zero) < 2 * Math.min(one, zero)) return null;
      if (one > zero) { ones++; if (i < 7) code |= 1 << i; }
      score += Math.max(one, zero);
    }
    return ones & 1 || score < 3.9 ? null : { code, score, at: T, off };                          // of 13 at most
  }
  begin(mode, t0, off) {
    if (mode.start) t0 += 9 * RATE / 1000;
    const rgba = new Uint8ClampedArray(mode.w * mode.h * 4);
    for (let i = 3; i < rgba.length; i += 4) rgba[i] = 255;
    this.pic = { mode, w: mode.w, h: mode.h, rgba, rows: 0, t0, off, sync: [], shift: 0 };
    this.cbs.start && this.cbs.start(mode, this.pic);
    this.draw();
  }
  /* ---- one line's sync pulse: how far it is from where it is expected, in samples; null when there is none */
  findSync(line, period, t0, reach) {
    const p = this.pic, len = p.mode.syncLen * RATE / 1000, at = t0 + line * period + p.mode.sync * RATE / 1000, step = 4;
    const from = Math.round(at - reach), cells = Math.ceil((2 * reach + len) / step) + 1, low = new Float32Array(cells);
    if (from < this.base || from + cells * step + 8 > this.n) return null;
    for (let i = 0; i < cells; i++) { const f = this.freq(from + i * step - 4, from + i * step + 8) - p.off; low[i] = f < 1350 ? 1 : f < 1420 ? 0.3 : 0; }
    const win = Math.max(2, Math.round(len / step));
    let sum = 0, best = 0, first = 0, last = 0;
    for (let i = 0; i < win; i++) sum += low[i];
    for (let i = 0; ; i++) {
      if (sum > best + 0.01) { best = sum; first = last = i; } else if (sum > best - 0.01) last = i;
      if (i + win >= cells) break;
      sum += low[i + win] - low[i];
    }
    if (best < win * 0.7) return null;
    /* exactly: the end of the pulse, where 1200 Hz changes to 1500 Hz in every mode.  The first pulse follows on the header's last
       bit, also 1200 Hz: of a pulse that seems too long the last part is the real one */
    const end = from + ((last - first) * step > 2 * RATE / 1000 ? last : (first + last) / 2) * step + len, f = t => this.freq(t - 5, t + 5) - p.off - 1350;
    let near = null;
    for (let t = Math.round(end - 1.5 * RATE / 1000), a = f(t); t < end + 1.5 * RATE / 1000; t += 2) { const b = f(t + 2); if (a < 0 && b >= 0) { const c = t + 2 * a / (a - b); if (near === null || Math.abs(c - end) < Math.abs(near - end)) near = c; } a = b; }
    return (near === null ? end : near) - len - at;
  }
  scan(start, what, into) {                                  // one row of pixels as values 0 to 255; what lies beside it (sync, the next part) must not colour its edge
    const p = this.pic, k = RATE / 1000, [at, len] = p.mode.at[what], dx = len / p.w * k, a = start + at * k, half = Math.max(dx * 0.6, 2.6);
    const colour = what === "RY" || what === "BY" || what === "C", first = a + (colour ? 0.6 : 0.2) * k, last = a + (len - (colour ? 0.6 : 0.4)) * k;      // the filter needs about 0.6 ms to settle
    for (let x = 0; x < p.w; x++) { const c = Math.min(Math.max(a + (x + 0.5) * dx, first), last); into[x] = clamp((this.freq(c - half, c + half) - p.off - 1500) * 255 / 800); }
    return into;
  }
  paint(line, start) {
    const p = this.pic, m = p.mode, w = p.w, y = line * m.rows, o = y * w * 4, row = () => new Float32Array(w);
    if (m.at.G) {
      const g = this.scan(start, "G", row()), b = this.scan(start, "B", row()), r = this.scan(start, "R", row());
      for (let x = 0; x < w; x++) { p.rgba[o + x * 4] = r[x]; p.rgba[o + x * 4 + 1] = g[x]; p.rgba[o + x * 4 + 2] = b[x]; }
      return 1;
    }
    const y1 = this.scan(start, "Y1", row());
    if (m.at.C) {                                            // Robot 36: even lines carry one colour difference, odd lines the other
      const c = this.scan(start, "C", row());
      if (line & 1) { p.by = c; } else { p.ry = c; p.y0 = y1; for (let x = 0; x < w; x++) yuv(y1[x], c[x], p.by ? p.by[x] : 128, p.rgba, o + x * 4); return 1; }
      const ry = p.ry || c.map(() => 128), y0 = p.y0 || y1;
      for (let x = 0; x < w; x++) { yuv(y0[x], ry[x], c[x], p.rgba, o - w * 4 + x * 4); yuv(y1[x], ry[x], c[x], p.rgba, o + x * 4); }
      return 2;
    }
    const ry = this.scan(start, "RY", row()), by = this.scan(start, "BY", row());
    for (let x = 0; x < w; x++) yuv(y1[x], ry[x], by[x], p.rgba, o + x * 4);
    if (m.at.Y2) { const y2 = this.scan(start, "Y2", row()); for (let x = 0; x < w; x++) yuv(y2[x], ry[x], by[x], p.rgba, o + (w + x) * 4); }
    return m.rows;
  }
  draw() {
    const p = this.pic, m = p.mode, k = RATE / 1000, period = m.period * k;
    for (let line = p.sync.length; line < m.lines; line++) {
      /* three lines without a sync pulse: audio went missing on the way, so it is looked for over a whole line */
      const lost = line > 3 && p.sync.slice(-3).every(s => s === null), reach = lost ? period / 2 : 12 * k;
      if (p.t0 + p.shift + (line + 1) * period + 40 * k > this.n) return;
      const d = this.findSync(line, period, p.t0 + p.shift, reach);
      p.sync.push(d === null ? null : d + p.shift);
      /* the header gives the start to about a millisecond, the first pulse exactly; after that small errors are followed slowly, a jump once it repeats */
      if (d !== null && Math.abs(d) < 3 * k) { p.shift += d * (p.found ? 0.3 : 1); p.found = true; }
      else if (d !== null && this.settled(d)) p.shift += d;
      const count = this.paint(line, p.t0 + p.shift + line * period);
      p.rows = (line + 1) * m.rows;
      this.cbs.rows && this.cbs.rows(p.rows - count, count, p);
      if (line === 11 && p.sync.every(s => s === null)) return this.end(false);                  // a header, but no picture behind it
      if (line > 24 && p.sync.slice(-16).every(s => s === null) && this.quiet(line, period)) return this.end(false);
    }
    this.straighten();
    this.end(true);
  }
  settled(d) { const p = this.pic, s = p.jump; p.jump = d; return s !== undefined && Math.abs(s - d) < RATE / 1000; }
  quiet(line, period) {                                      // the transmission has ended early: silence or noise for 16 lines
    const p = this.pic, a = p.t0 + p.shift + (line - 15) * period;
    let good = 0;
    for (let i = 0; i < 200; i++) { const t = a + i * period * 16 / 200, f = this.freq(t, t + 24), g = this.freq(t + 24, t + 48); if (f !== MID && Math.abs(f - g) < 40) good++; }
    return good < 70;
  }
  /* The true line length from all sync pulses, then every line anew.  Where audio went missing the pulses jump: the picture is
     then cut into stretches that each have their own start but share the line length. */
  straighten() {
    const p = this.pic, m = p.mode, k = RATE / 1000, period = m.period * k, parts = [];
    const median = a => { a.sort((x, y) => x - y); return a[a.length >> 1]; };
    let prev = null;
    p.sync.forEach((d, i) => { if (d === null) return; if (prev === null || Math.abs(d - prev) > 3 * k) parts.push([]); parts[parts.length - 1].push([i, d]); prev = d; });
    const good = parts.filter(a => a.length > 3), slopes = [];
    if (good.reduce((n, a) => n + a.length, 0) < m.lines / 4) return;
    for (const a of good) for (let h = a.length >> 1, i = 0; i + h < a.length; i++) if (h > 7) slopes.push((a[i + h][1] - a[i][1]) / (a[i + h][0] - a[i][0]));
    const slope = slopes.length ? median(slopes) : 0, off = good.map(a => median(a.map(([i, d]) => d - slope * i)));
    delete p.ry; delete p.by; delete p.y0;
    for (let line = 0, g = 0; line < m.lines; line++) {
      while (g + 1 < good.length && line >= good[g + 1][0][0]) g++;
      this.paint(line, p.t0 + line * (period + slope) + off[g]);
    }
    p.slant = slope / period;
    this.cbs.rows && this.cbs.rows(0, p.h, p);
  }
  end(complete) {
    const p = this.pic;
    this.pic = null;
    this.next = this.n;
    this.cbs.done && this.cbs.done(p, complete);
  }
  stop() { if (this.pic) this.end(false); }                  // give up on the picture that is coming in
}

const Modem = { RATE, crc16, ax25, aprs, distance, afskTransmit, AfskReceiver, MODES, sstvTransmit, SstvReceiver };
if (typeof module !== "undefined" && module.exports) module.exports = Modem; else root.Modem = Modem;
})(typeof window !== "undefined" ? window : globalThis);
