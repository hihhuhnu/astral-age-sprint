#!/usr/bin/env node
// Astral Age Sprint — original ambient pad, synthesized from scratch.
// A slow New Age chord pad (Am9 -> Fmaj7 -> Cmaj7 -> G6, 12s each) with a
// gentle arpeggio. No borrowed audio: every sample is computed here.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const SR = 44100;
const DUR = 48; // seconds, matches the 48s video
const N = SR * DUR;

// Chords: [name, [frequencies Hz]]
const CHORDS = [
  ["Am9", [110.0, 130.81, 164.81, 196.0, 246.94]],
  ["Fmaj7", [87.31, 110.0, 130.81, 164.81]],
  ["Cmaj7", [130.81, 164.81, 196.0, 246.94]],
  ["G6", [98.0, 123.47, 146.83, 164.81]],
];
const CHORD_LEN = 12; // seconds per chord
const XFADE = 2; // seconds of crossfade between chords

// Arpeggio: one pluck every 0.75s, cycling the current chord's notes,
// an octave up, quiet, with a 1.4s exponential decay.
const ARP_STEP = 0.75;

function chordAmp(t) {
  // returns [{freqs, amp}] for the chords sounding at time t.
  // Each chord fades in over the XFADE seconds before its start and
  // fades out over the last XFADE seconds, so neighbours crossfade.
  const out = [];
  for (let c = 0; c < CHORDS.length; c++) {
    const start = c * CHORD_LEN;
    const end = start + CHORD_LEN;
    let a = 0;
    if (t >= start - XFADE && t < start) a = (t - (start - XFADE)) / XFADE;
    else if (t >= start && t <= end - XFADE) a = 1;
    else if (t > end - XFADE && t < end) a = (end - t) / XFADE;
    if (a > 0) out.push({ freqs: CHORDS[c][1], amp: a });
  }
  return out;
}

// Precompute arpeggio plucks: [time, freq, pan]
const plucks = [];
for (let t = 1.0; t < DUR - 1; t += ARP_STEP) {
  const c = Math.min(Math.floor(t / CHORD_LEN), CHORDS.length - 1);
  const notes = CHORDS[c][1];
  const idx = Math.floor(t / ARP_STEP) % notes.length;
  plucks.push({ t, freq: notes[idx] * 2, pan: (Math.floor(t / ARP_STEP) % 2 ? 0.35 : -0.35) });
}

// Oscillator phases, one per (chord, note) plus a detuned twin for chorus.
const oscs = [];
for (let c = 0; c < CHORDS.length; c++) {
  for (const f of CHORDS[c][1]) {
    oscs.push({ c, f, ph: 0, det: 1.0 });
    oscs.push({ c, f: f * 1.003, ph: 0, det: 0.5 }); // detuned twin, quieter
  }
}

const out = Buffer.alloc(N * 4); // 16-bit stereo
let pluckIdx = 0;
for (let i = 0; i < N; i++) {
  const t = i / SR;
  const sounding = chordAmp(t);
  const ampByChord = new Map(sounding.map((s) => [CHORDS.findIndex((c) => c[1] === s.freqs), s.amp]));
  // slow breathing LFO on the pad
  const lfo = 0.82 + 0.18 * Math.sin(2 * Math.PI * 0.09 * t);
  let padL = 0, padR = 0;
  for (const o of oscs) {
    const a = ampByChord.get(o.c);
    if (!a) continue;
    o.ph += (2 * Math.PI * o.f) / SR;
    if (o.ph > 2 * Math.PI) o.ph -= 2 * Math.PI;
    const s = Math.sin(o.ph);
    // fundamental + a soft 2nd harmonic for warmth
    const v = s * 0.9 + Math.sin(2 * o.ph) * 0.12;
    padL += v * a * o.det * lfo * 0.075;
    padR += v * a * o.det * lfo * 0.075;
  }
  // arpeggio plucks (sine, exponential decay)
  let arpL = 0, arpR = 0;
  while (pluckIdx < plucks.length && plucks[pluckIdx].t <= t) pluckIdx++;
  for (let p = Math.max(0, pluckIdx - 4); p < pluckIdx; p++) {
    const pl = plucks[p];
    const dt = t - pl.t;
    if (dt < 0 || dt > 1.6) continue;
    const env = Math.exp(-dt * 3.2);
    const s = Math.sin(2 * Math.PI * pl.freq * dt) * env * 0.13;
    const gL = pl.pan >= 0 ? 1 : 1 + pl.pan;
    const gR = pl.pan <= 0 ? 1 : 1 - pl.pan;
    arpL += s * gL;
    arpR += s * gR;
  }
  // master fade in/out + soft clip
  let fade = 1;
  if (t < 2) fade = t / 2;
  if (t > DUR - 3) fade = Math.max(0, (DUR - t) / 3);
  const L = Math.max(-0.9, Math.min(0.9, (padL + arpL) * fade));
  const R = Math.max(-0.9, Math.min(0.9, (padR + arpR) * fade));
  out.writeInt16LE(Math.round(L * 32767), i * 4);
  out.writeInt16LE(Math.round(R * 32767), i * 4 + 2);
}

// WAV header (44 bytes, PCM16 stereo 44.1kHz)
const header = Buffer.alloc(44);
header.write("RIFF", 0);
header.writeUInt32LE(36 + out.length, 4);
header.write("WAVE", 8);
header.write("fmt ", 12);
header.writeUInt32LE(16, 16);
header.writeUInt16LE(1, 20); // PCM
header.writeUInt16LE(2, 22); // stereo
header.writeUInt32LE(SR, 24);
header.writeUInt32LE(SR * 4, 28);
header.writeUInt16LE(4, 32);
header.writeUInt16LE(16, 34);
header.write("data", 36);
header.writeUInt32LE(out.length, 40);

const wav = Buffer.concat([header, out]);
const dest = path.join(__dirname, "audio.wav");
fs.writeFileSync(dest, wav);
console.log("wrote", dest, wav.length, "bytes,", DUR + "s");
