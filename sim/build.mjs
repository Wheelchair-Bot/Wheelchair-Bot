import { buildHome } from "./home.mjs";
import { build } from "esbuild";
import { copyFileSync, cpSync, readFileSync, writeFileSync, mkdirSync, readdirSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
process.chdir(fileURLToPath(new URL(".", import.meta.url)));
const hosted = process.argv.includes("--pages");
const read = (name) => readFileSync(name, "utf8");
const voice = Object.fromEntries(
  readdirSync("audio")
    .filter((f) => f.endsWith(".mp3"))
    .sort()
    .map((f) => [
      f.slice(0, -4),
      "data:audio/mpeg;base64," + readFileSync("audio/" + f).toString("base64"),
    ]),
);
const { outputFiles } = await build({
  entryPoints: ["app.js"],
  target: "es2020",
  minify: true,
  write: false,
  bundle: true,
  define: { HOSTED: String(hosted), VOICE_FILES: JSON.stringify(voice) },
  legalComments: "inline",
});
let template = read("index.html");
let styles = read("styles.css");
let watch = "";
let video = "";
if (hosted) {
  const transcript = read("../media/Wheelchair-Bot.srt")
    .trim()
    .split(/\r?\n\r?\n/)
    .map((cue) => cue.split(/\r?\n/).slice(2).join(" "))
    .join(" ")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;");
  template = template
    .replace("media-src data:", "media-src 'self' data:")
    .replace("<!--BENCH-->", () => read("bench.html"))
    .replace("<dt>Enter</dt>", "<dt>P</dt><dd>Watch the overview video</dd>\n      <dt>Enter</dt>")
    .replace("<title>", '<meta name="description" content="Listen to turns and obstacle warnings in a virtual apartment. Play the power chair simulator or watch the 38-second overview.">\n  <title>');
  styles += read("video.css");
  watch = '    <button id="watch" aria-keyshortcuts="P" aria-haspopup="dialog"><i data-icon="play"></i>Watch video</button>\n';
  video = read("video.html").replace("<!--TRANSCRIPT-->", () => transcript);
}
const html = template
  .replace("<!--BENCH-->", "")
  .replace("<!--WATCH-->", () => watch)
  .replace("<!--VIDEO-->", () => video)
  .replace("/*INLINE*/", () => styles)
  .replace("/*APP*/", () => outputFiles[0].text.replaceAll("</script", "<\\/script"))
  .replace(
    "</html>",
    () => "<!-- Three.js\n" + read("node_modules/three/LICENSE") + "-->\n</html>",
  );
const destination = hosted ? "../dist/pages" : "../media";
mkdirSync(destination, { recursive: true });
if (hosted) {
  for (const name of [
    "Wheelchair-Bot.mp4", "Wheelchair-Bot.srt", "stereo-comparison.html",
    "Wheelchair-Bot-bench.zip", "bench-warnings.wav",
    "Wheelchair-Bot-comma.zip", "Comma-camera-prompts.wav",
  ]) {
    copyFileSync("../media/" + name, destination + "/" + name);
  }
  for (const name of ["Indoor-results.html", "Recorded-cues.mp3", "Recorded-cues.wav", "Indoor-replay.sha256"]) {
    copyFileSync("../media/indoor/" + name, destination + "/" + name);
  }
  for (const name of [
    "Stereo-voice.mp3", "Stereo-voice.wav", "Wheelchair-Bot-stereo.sha256",
    "Stereo-replay.html", "Stereo-replay.mp3", "Stereo-replay.wav",
  ]) {
    copyFileSync("../media/stereo/" + name, destination + "/" + name);
  }
  copyFileSync("../examples/stereo/board.svg", destination + "/Stereo-checkerboard.svg");
  cpSync("../media/indoor-stereo", destination + "/indoor-stereo", { recursive: true });
  cpSync("../media/edge-bench", destination + "/edge-bench", { recursive: true });
  // Each comparison links to the previous version's audio. Copy only the
  // reviewed files in each study's manifest and verify them before staging.
  for (const study of ["stereo-v4", "stereo-v5", "stereo-v6", "stereo-v7"]) {
    const source = "../media/" + study + "/";
    const target = destination + "/" + study + "/";
    const manifest = read(source + "checksums.sha256");
    mkdirSync(target + "audio", { recursive: true });
    for (const entry of manifest.trim().split(/\r?\n/)) {
      const match = /^([a-f0-9]{64})  ((?:audio\/)?[\w-]+\.[\w]+)$/.exec(entry);
      if (!match) throw new Error("Invalid checksum entry in " + study);
      const [, hash, name] = match;
      const data = readFileSync(source + name);
      if (createHash("sha256").update(data).digest("hex") !== hash)
        throw new Error("Checksum mismatch in " + study + "/" + name);
      writeFileSync(target + name, data);
    }
    writeFileSync(target + "checksums.sha256", manifest);
  }
  buildHome(destination);
  // The publishing branch adds the large ZIPs from their matching GitHub releases.
  mkdirSync(destination + "/.github/workflows", { recursive: true });
  copyFileSync("../.github/workflows/pages.yml", destination + "/.github/workflows/pages.yml");
  writeFileSync(destination + "/.nojekyll", "");
}
const file = destination + (hosted ? "/simulator.html" : "/Wheelchair-Bot.html");
writeFileSync(file, html);
console.log("Built " + file);
