import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

// Peak envelopes of our 16-bit mono WAV excerpts. Preserve the silent gaps.
function waveform(file) {
  const wav = readFileSync(file);
  const offset = wav.indexOf("data") + 8;
  if (offset !== 44 || wav.readUInt16LE(22) !== 1 || wav.readUInt16LE(34) !== 16)
    throw new Error("Expected mono 16-bit PCM with a standard header in " + file);
  const count = 38;
  const boundary = i => 2 * Math.floor((wav.length - offset) * i / (2 * count)) + offset;
  let path = "";
  for (let i = 0; i < count; i++) {
    let peak = 0;
    for (let j = boundary(i); j < boundary(i + 1); j += 2)
      peak = Math.max(peak, Math.abs(wav.readInt16LE(j)));
    const height = Math.round(15 * Math.sqrt(peak / 32768));
    path += "M" + (i * 4 + 2) + " " + (18 - height) + "v" + (height * 2);
  }
  return '<svg viewBox="0 0 152 36" preserveAspectRatio="none"><path d="' + path + '"/></svg>';
}

export function buildHome(destination) {
  const assets = destination + "/assets/";
  mkdirSync(assets, { recursive: true });
  for (const name of ["home.css", "home.js", "mark.svg", "type.css", "power-chair.webp"])
    copyFileSync("home/" + name, assets + name);
  const font = "node_modules/@fontsource-variable/dm-sans/";
  copyFileSync(font + "files/dm-sans-latin-standard-normal.woff2", assets + "dm-sans.woff2");
  copyFileSync(font + "LICENSE", assets + "DM-Sans-LICENSE.txt");
  copyFileSync("../src/wheelchair/live/audio/stereoCloseQuick.wav", assets + "stereoCloseQuick.wav");
  let home = readFileSync("home/index.html", "utf8");
  for (const id of ["far", "middle", "close"]) {
    home = home.replace("<!--" + id + "-->", waveform(destination + "/stereo-v7/preview-" + id + ".wav"));
  }
  writeFileSync(destination + "/index.html", home);
}
