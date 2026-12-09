// Astral Age Sprint — entry program.
//
// Copies the sheet of stills (keyframes.jpg, made from video.mp4 with the
// kit's exact ffmpeg commands) to /output/entry.png and prints that path.
// The gate takes it as a JPEG of at most 1024 by 1024 pixels and
// 1,048,576 bytes, so after copying we verify the file we wrote: it must
// be a JPEG, under the byte cap, and within the pixel caps (read from the
// JPEG start-of-frame marker). Node 22+ standard library only; no network,
// no input.
//
// Run: node main.ts
// Requires Node.js 22.18 or later.

import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const MAX_BYTES = 1_048_576;
const MAX_DIM = 1024;

const here = dirname(fileURLToPath(import.meta.url));
const sheet = join(here, "keyframes.jpg");
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const outFile = join(outDir, "entry.png");

if (!existsSync(sheet)) {
  throw new Error(`sheet not found next to main.ts: ${sheet}`);
}
mkdirSync(outDir, { recursive: true });
copyFileSync(sheet, outFile);

// Verify what we wrote against the gate, so a bad sheet fails loudly
// here instead of being refused silently at submission.
const bytes = statSync(outFile).size;
if (bytes > MAX_BYTES) {
  throw new Error(`entry.png is ${bytes} bytes, over the ${MAX_BYTES} cap`);
}
const buf = readFileSync(outFile);
if (buf[0] !== 0xff || buf[1] !== 0xd8) {
  throw new Error("entry.png is not a JPEG (missing SOI marker)");
}
// Walk the JPEG markers to the start-of-frame segment for dimensions.
let off = 2;
let width = 0;
let height = 0;
while (off + 9 < buf.length) {
  if (buf[off] !== 0xff) {
    throw new Error("entry.png is not a well-formed JPEG");
  }
  const marker = buf[off + 1];
  const len = buf.readUInt16BE(off + 2);
  if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
    height = buf.readUInt16BE(off + 5);
    width = buf.readUInt16BE(off + 7);
    break;
  }
  off += 2 + len;
}
if (!width || !height) {
  throw new Error("entry.png has no JPEG start-of-frame marker");
}
if (width > MAX_DIM || height > MAX_DIM) {
  throw new Error(`entry.png is ${width}x${height}, over the ${MAX_DIM}x${MAX_DIM} cap`);
}
console.log(outFile);
