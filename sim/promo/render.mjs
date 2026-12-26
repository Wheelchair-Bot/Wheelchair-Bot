// npm --prefix sim run film -- --preview, or render a 38 s sequence in dist/.
import { build } from "esbuild";
import { chromium } from "playwright";
import { mkdirSync, writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
process.chdir(fileURLToPath(new URL("../", import.meta.url)));
const { outputFiles } = await build({ entryPoints: ["promo/film.js"], bundle: true, write: false });
const preview = process.argv.includes("--preview");
const folder = preview ? "../dist/thumbs" : "../dist/frames";
mkdirSync("../media", { recursive: true });
mkdirSync(folder, { recursive: true });
const frames = preview
  ? [1.85, 6.5, 11.62, 14.8, 16.9, 18.8, 21.8, 23.86, 26.89, 29.73, 34.8]
  : Array.from({ length: 38 * 24 }, (_, i) => i / 24);
let done = 0;
async function render(id) {
  const browser = await chromium.launch({
    args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
  });
  try {
    const page = await browser.newPage();
    page.on("pageerror", console.error);
    page.on("console", (m) => console.log("chromium", m.type(), m.text().slice(0, 420)));
    await page.addScriptTag({ content: outputFiles[0].text });
    if (id === 0) {
      const captions = await page.evaluate(() => window.captions);
      const stamp = (t) => new Date(t * 1000).toISOString().slice(11, 23).replace(".", ",");
      writeFileSync(
        "../media/Wheelchair-Bot.srt",
        captions
          .map(
            ([a, b, line], n) => n + 1 + "\n" + stamp(a) + " --> " + stamp(b) + "\n" + line + "\n",
          )
          .join("\n"),
      );
    }
    while (frames.length) {
      const t = frames.shift();
      const name =
        folder + "/" + (preview ? t : String(Math.round(t * 24)).padStart(4, "0")) + ".jpg";
      if (!preview && existsSync(name)) continue;
      const jpg = await page.evaluate((t) => window.frame(t), t);
      writeFileSync(name, Buffer.from(jpg, "base64"));
      if (++done % 48 === 0) console.log(done + " frames");
    }
  } finally {
    await browser.close();
  }
}
await Promise.all(
  Array.from({ length: preview ? 2 : Number(process.env.WORKERS || 5) }, (_, i) => render(i)),
);
