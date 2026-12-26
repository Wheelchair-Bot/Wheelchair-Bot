import { build } from "esbuild";
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
process.chdir(fileURLToPath(new URL(".", import.meta.url)));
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
  define: { VOICE_FILES: JSON.stringify(voice) },
  legalComments: "inline",
});
const html = read("index.html")
  .replace("/*INLINE*/", () => read("styles.css"))
  .replace("/*APP*/", () => outputFiles[0].text.replaceAll("</script", "<\\/script"))
  .replace(
    "</html>",
    () => "<!-- Three.js\n" + read("node_modules/three/LICENSE") + "-->\n</html>",
  );
mkdirSync("../media", { recursive: true });
writeFileSync("../media/Wheelchair-Bot.html", html);
console.log("Built media/Wheelchair-Bot.html");
