import { mkdirSync } from "node:fs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
mkdirSync("../dist", { recursive: true });
const browser = await chromium.launch({
  args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
});
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (err) => {
    errors.push(err);
    console.log(err);
  });
  page.on("console", (msg) => {
    if (msg.type() === "error") console.log(msg.text().slice(0, 200));
  });
  page.on("request", (req) => assert.doesNotMatch(req.url(), /^https?:/));
  // Count confirmed media starts, including cues after the initial click.
  await page.addInitScript(() => {
    window.plays = 0;
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      return play.call(this).then(() => {
        window.plays++;
      });
    };
  });
  await page.goto(new URL("../../media/Wheelchair-Bot.html", import.meta.url).href);
  await page.waitForFunction(() => {
    const gl = document.querySelector("canvas").getContext("webgl2");
    if (!gl || gl.isContextLost()) return false;
    const rgba = new Uint8Array(4);
    gl.readPixels(
      gl.drawingBufferWidth / 2,
      gl.drawingBufferHeight / 2,
      1,
      1,
      gl.RGBA,
      gl.UNSIGNED_BYTE,
      rgba,
    );
    return rgba[3] !== 0;
  });
  const shot = async (name) =>
    page.screenshot({ path: "../dist/" + name + ".png", fullPage: true });
  await shot("desktop");
  assert.equal(errors.length, 0);
  assert.ok(await page.locator("#views").isVisible());
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => window.plays > 0);
  await page.keyboard.press("Escape");
  assert.equal(await page.innerText("#status"), "Stopped");
  await page.keyboard.press("Home");
  await page.keyboard.press("v");
  assert.equal(await page.getAttribute("#voice", "aria-pressed"), "false");
  await page.keyboard.down("ArrowUp");
  await page.waitForFunction(() => Number(document.querySelector("#speed").textContent) > 0);
  await page.evaluate(() => window.dispatchEvent(new Event("blur")));
  await page.keyboard.up("ArrowUp");
  assert.equal(await page.innerText("#speed"), "0.00");
  assert.equal(await page.innerText("#status"), "Paused");
  await page.keyboard.press("Home");
  await page.keyboard.press("r");
  assert.equal(await page.getAttribute("#voice", "aria-pressed"), "true");
  await page.click("#contrast");
  assert.equal(await page.getAttribute("#contrast", "aria-pressed"), "true");
  await shot("contrast");
  await page.click("#contrast");
  await page.click('[data-view="follow"]');
  await page.waitForTimeout(300);
  await shot("follow");
  await page.click('[data-view="room"]');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(300);
  await shot("mobile");
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= window.innerWidth));
  await page.selectOption("#chair", "1");
  assert.match(await page.innerText("#dimensions"), /59 × 89/);
  await page.click("#tune");
  await page.fill("#gap", "65");
  await page.click("#settingsForm .primary");
  await page.click("#camera");
  await page.selectOption("#timing", "import");
  const upload = (ms) =>
    page.setInputFiles("#import", {
      name: "replay.json",
      mimeType: "application/json",
      buffer: Buffer.from(
        JSON.stringify({
          ms,
          format: "wheelchair-camera-v1",
          device: "mici",
          camera: "wide",
          skippedIds: 1,
        }),
      ),
    });
  await upload([0, 0]);
  await page.waitForFunction(() =>
    document.querySelector("#result").textContent.includes("valid timing"),
  );
  assert.ok(await page.isDisabled("#useTiming"));
  await upload([0, 50, 100, 800]);
  await page.waitForFunction(() =>
    document.querySelector("#result").textContent.includes("700.0 ms"),
  );
  await page.click("#useTiming");
  await page.click("#play");
  await page.waitForFunction(() => document.querySelector("#status").textContent === "Data gap");
  assert.match(await page.innerText("#cue"), /Camera data lost/);
  await page.click("#camera");
  await page.selectOption("#timing", "");
  await page.click("#useTiming");
  await page.selectOption("#chair", "0");
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.waitForTimeout(300);
  await shot("laptop");
  await page.locator("#chair").blur();
  await page.keyboard.press("2");
  assert.equal(await page.inputValue("#route"), "box");
  const before = await page.evaluate(() => window.plays);
  await page.click("#play");
  await page.waitForTimeout(1750);
  assert.equal(await page.innerText("#status"), "Demo");
  await shot("demo");
  await page.waitForFunction(
    () => document.getElementById("status").textContent === "Blocked",
    null,
    { timeout: 35000 },
  );
  await shot("blocked");
  await page.waitForFunction((n) => window.plays >= n + 3, before);
  assert.equal(await page.locator("#audioNotice").isVisible(), false);
  assert.deepEqual(errors, []);
  const fallback = await browser.newPage({ viewport: { width: 360, height: 720 } });
  await fallback.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (name, ...args) {
      return name.startsWith("webgl") ? null : orig.call(this, name, ...args);
    };
  });
  await fallback.goto(page.url());
  assert.equal(await fallback.isVisible("#views"), false);
  await fallback.keyboard.press("3");
  assert.equal(await fallback.inputValue("#route"), "steps");
  await fallback.keyboard.press("Enter");
  await fallback.waitForFunction(() => Number(document.querySelector("#speed").textContent) > 0);
  await fallback.keyboard.press("Escape");
  assert.equal(await fallback.innerText("#speed"), "0.00");
  await fallback.close();
  console.log(
    "Passed offline rendering, speech, keyboard, dimensions, camera timing and obstacle checks.",
  );
} finally {
  await browser.close();
}
