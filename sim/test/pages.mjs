// Check the static site bundle or the public Pages URL supplied on the command line.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdirSync, statSync } from "node:fs";

const url = process.argv[2] || new URL("../../dist/pages/index.html", import.meta.url).href;
const browser = await chromium.launch({
  args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
});
mkdirSync("../dist", { recursive: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (e) => { if (e.type() === "error") console.log(e.text().slice(0, 200)); });
  await page.addInitScript(() => {
    const AudioElement = window.Audio;
    window.Audio = class extends AudioElement {
      constructor(...args) {
        super(...args);
        window.cueAudio = this;
      }
    };
  });
  const response = await page.goto(url);
  assert.ok(response.ok());
  console.log("Browser loaded", page.url());
  await page.waitForFunction(() => {
    const canvas = document.querySelector("canvas");
    const gl = canvas?.getContext("webgl2");
    if (!gl) return document.getElementById("views").hidden;
    const rgba = new Uint8Array(4);
    gl.readPixels(gl.drawingBufferWidth / 2, gl.drawingBufferHeight / 2, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
    return rgba[3] > 0;
  });
  const shot = name => page.screenshot({ path: "../dist/pages-" + name + ".png" });
  await shot("desktop");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => window.cueAudio?.currentTime > 0 && !window.cueAudio.paused);
  await page.getByRole("button", { name: "Watch video" }).click();
  await page.waitForFunction(() => {
    const video = document.querySelector("video");
    return video.error || video.currentTime > 0.2;
  }, null, { timeout: 20000 });
  const result = await page.evaluate(() => {
    const film = document.querySelector("video");
    return { duration: film.duration, width: film.videoWidth, paused: film.paused,
      error: film.error?.message, cuePaused: window.cueAudio.paused };
  });
  console.log(result);
  assert.equal(result.error, undefined);
  assert.equal(result.duration, 38);
  assert.equal(result.width, 1920);
  assert.ok(!result.paused && result.cuePaused);
  assert.equal(await page.innerText("#status"), "Paused");
  await shot("film");
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => document.querySelector("video").paused);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(400);
  await shot("mobile");
  await page.keyboard.press("p");
  await page.waitForFunction(() => !document.querySelector("video").paused);
  await shot("mobile-film");
  assert.match(await page.textContent("#movie details"), /Stop\. Path blocked\./);
  await page.click("#tryDemo");
  await page.waitForFunction(() => !window.cueAudio.paused);
  assert.ok(await page.evaluate(() => document.querySelector("video").paused));
  assert.equal(await page.innerText("#status"), "Demo");
  await page.keyboard.press("Escape");
  assert.equal(await page.innerText("#status"), "Stopped");
  await page.getByRole("button", { name: "Help and keyboard shortcuts" }).click();
  await page.locator("#bench summary").click();
  assert.match(await page.innerText("#bench"), /Stop\. Camera data lost\./);
  const kit = page.getByRole("link", { name: /Download testing kit/ });
  assert.equal(await kit.getAttribute("href"), "Wheelchair-Bot-bench.zip");
  const [download] = await Promise.all([page.waitForEvent("download"), kit.click()]);
  assert.equal(await download.failure(), null);
  assert.equal(download.suggestedFilename(), "Wheelchair-Bot-bench.zip");
  await page.locator("#warnings").evaluate((audio) => audio.play());
  await page.waitForFunction(() => document.querySelector("#warnings").currentTime > 0);
  assert.equal(await page.locator("#warnings").evaluate((audio) => audio.duration), 11.75);
  const standalone = page.locator("#commaBench");
  await standalone.locator("summary").click();
  assert.match(await standalone.innerText(), /Camera warnings unavailable\./);
  const voice = standalone.getByLabel("Six comma camera prompts, 14 seconds");
  assert.equal(await standalone.getByRole("link", { name: /Open camera/ }).getAttribute("href"), "Comma-camera-prompts.wav");
  await voice.evaluate((audio) => audio.play());
  await page.waitForFunction(() => document.querySelector("#cameraPrompts").currentTime > 0 && document.querySelector("#warnings").paused);
  assert.equal(await voice.evaluate((audio) => audio.duration), 13.715);
  await standalone.locator("summary").click();
  await page.waitForFunction(() => document.querySelector("#cameraPrompts").paused);
  await standalone.locator("summary").click();
  const cameraKit = standalone.getByRole("link", { name: /Download standalone comma kit/ });
  const filename = "Wheelchair-Bot-comma.zip";
  assert.equal(await cameraKit.getAttribute("href"), filename);
  const [archive] = await Promise.all([page.waitForEvent("download"), cameraKit.click()]);
  assert.equal(await archive.failure(), null);
  assert.equal(archive.suggestedFilename(), filename);
  assert.equal(statSync(await archive.path()).size, statSync("../media/" + filename).size);
  await voice.evaluate((audio) => audio.play());
  const replay = page.locator("#indoorReplay");
  await replay.locator("summary").click();
  const reportURL = new URL("Indoor-results.html", url);
  assert.equal(await replay.locator("a").first().getAttribute("href"), "Indoor-results.html");
  assert.equal(await replay.locator("a[download]").getAttribute("href"), "Indoor-replay.zip");
  await replay.locator("audio").evaluate((audio) => audio.play());
  await page.waitForFunction(() => document.querySelector("#replayVoice").currentTime > 0 && document.querySelector("#cameraPrompts").paused);
  const stereo = page.locator("#stereoBench");
  await stereo.locator("summary").click();
  assert.match(await stereo.innerText(), /Distance unavailable/);
  assert.equal(await stereo.locator("a").first().getAttribute("href"), "Stereo-voice.wav");
  assert.equal(await stereo.getByRole("link", { name: /Download standalone stereo kit v2/ }).getAttribute("href"), "Wheelchair-Bot-stereo.zip");
  const board = stereo.getByRole("link", { name: /calibration checkerboard/ });
  const [target] = await Promise.all([page.waitForEvent("popup"), board.click()]);
  await target.waitForLoadState();
  assert.equal(target.url(), new URL("Stereo-checkerboard.svg", url).href);
  assert.equal(await target.locator("svg").getAttribute("width"), "280mm");
  assert.equal(await target.locator("svg").getAttribute("height"), "195mm");
  assert.equal(await target.locator("pattern").getAttribute("width"), "48");
  await target.close();
  const stereoAudio = stereo.getByLabel("Stereo distance preview, 14 seconds");
  await stereoAudio.evaluate((audio) => audio.play());
  await page.waitForFunction(() => document.querySelector("#stereoVoice").currentTime > 0 && document.querySelector("#replayVoice").paused);
  assert.ok(Math.abs(await stereoAudio.evaluate((audio) => audio.duration) - 13.86) < 0.1);
  const paired = page.locator("#stereoReplay");
  await paired.locator("summary").click();
  assert.equal(await paired.locator("a").first().getAttribute("href"), "Stereo-replay.html");
  assert.equal(await paired.locator("a").nth(1).getAttribute("href"), "Stereo-replay.html#warnings");
  assert.equal(await paired.getByRole("link", { name: /Compare the interrupted/ }).getAttribute("href"), "Stereo-replay.html#comparison");
  assert.equal(await paired.locator("a").last().getAttribute("href"), "Stereo-replay.wav");
  await paired.locator("audio").evaluate(audio => audio.play());
  await page.waitForFunction(() => document.querySelector("#stereoReplayVoice").currentTime > 0 && document.querySelector("#stereoVoice").paused);
  assert.ok(Math.abs(await paired.locator("audio").evaluate(audio => audio.duration) - 23.16) < 0.1);
  const measured = page.locator("#indoorStereo");
  await measured.locator("summary").click();
  assert.equal(await measured.locator("a").first().getAttribute("href"), "indoor-stereo/index.html");
  await measured.locator("audio").evaluate(audio => audio.play());
  await page.waitForFunction(() => document.querySelector("#indoorStereoVoice").currentTime > 0 && document.querySelector("#stereoReplayVoice").paused);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => [...document.querySelectorAll("#guide audio")].every((audio) => audio.paused));
  for (const width of [320, 360, 390, 680, 768, 920, 1024, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth), "width " + width);
  }
  assert.ok((await page.goto(reportURL.href)).ok());
  assert.match(await page.innerText("#values"), /4\.74 m/);
  await page.click('[data-time="28"]');
  await page.locator("#scene").evaluate((img) => img.decode());
  assert.match(await page.innerText("#values"), /0\.90 m/);
  await page.click('[data-angle="5"]');
  assert.match(await page.innerText("#falseCalls"), /158/);
  await page.getByRole("link", { name: /Listen to the replay/ }).click();
  await page.locator("audio").evaluate((audio) => audio.play());
  await page.waitForFunction(() => document.querySelector("audio").currentTime > 0);
  assert.ok(Math.abs(await page.locator("audio").evaluate((audio) => audio.duration) - 24.79) < 0.1);
  assert.ok((await page.locator("a[download]").getAttribute("href")).endsWith("/Indoor-replay.zip"));
  const pairedURL = new URL("Stereo-replay.html", url);
  assert.ok((await page.goto(pairedURL.href)).ok());
  assert.equal(await page.locator(".timeline i").count(), 240);
  const second = page.getByRole("slider");
  await second.press("Home");
  assert.match(await second.getAttribute("aria-valuetext"), /0–1 seconds.*20 on the four at night.*previous version passed 0/);
  await second.press("End");
  assert.match(await page.innerText("#counts"), /59–60 seconds/);
  assert.equal(await page.locator(".timeline .selected").count(), 4);
  await page.getByRole("link", {name: /Hear the seven/}).click();
  assert.equal(page.url(), pairedURL.href + "#warnings");
  await page.getByRole("button", {name: "Play all seven"}).click();
  await page.waitForFunction(() => document.querySelector("#preview").currentTime > 0);
  await page.getByRole("button", {name: "Pause preview"}).click();
  await page.getByRole("button", {name: "Resume preview"}).click();
  const examples = page.locator("#examples audio");
  assert.equal(await examples.count(), 7);
  for (const audio of await examples.all()) {
    await audio.evaluate(a => a.play());
    assert.ok(Math.abs(await audio.evaluate(a => a.duration) - 2.95) < 0.02);
    assert.equal(await page.evaluate(() => [...document.querySelectorAll("audio")].filter(a => !a.paused).length), 1);
  }
  assert.match(await page.innerText("#examples .clip:has-text('3X · thin')"), /Under half a meter/);
  assert.equal(await page.locator("#comparison").count(), 1);
  const previous = page.getByLabel("Previous 3X interrupted warning");
  const updated = page.getByLabel("Updated 3X complete warning");
  await previous.evaluate(a => a.play());
  await updated.evaluate(a => a.play());
  assert.ok(await previous.evaluate(a => a.paused));
  assert.notEqual(await previous.getAttribute("src"), await updated.getAttribute("src"));
  assert.equal(await updated.getAttribute("src"), await examples.nth(4).getAttribute("src"));
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth), "stereo width " + width);
  }
  const indoorStereo = new URL("indoor-stereo/index.html#warnings", url);
  assert.ok((await page.goto(indoorStereo.href)).ok());
  assert.match(await page.innerText("#lead"), /4 of 14 distance warnings finished/);
  assert.equal(await page.locator("#recordings tr").count(), 14);
  await page.locator("#preview").evaluate(audio => audio.play());
  await page.waitForFunction(() => document.querySelector("#preview").currentTime > 0);
  assert.ok(Math.abs(await page.locator("#preview").evaluate(audio => audio.duration) - 15.703) < 0.1);
  await page.getByRole("button", {name: /Under half a meter/}).click();
  await page.waitForFunction(() => document.querySelector("#voice").currentTime > 5.1 && document.querySelector("#preview").paused);
  await page.locator("#voice").evaluate(audio => audio.pause());
  assert.match(await page.innerText("#events"), /Cut short · 0.59 s/);
  await page.selectOption("#scene", "boxes");
  await page.locator(".pair img").evaluateAll(images => Promise.all(images.map(img => img.decode())));
  assert.match(await page.innerText("#score"), /3 of 8 distance phrases finished/);
  await page.locator("#seek").press("End");
  assert.match(await page.innerText("#readout"), /Stopped/);
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth), "indoor stereo width " + width);
  }
  assert.deepEqual(errors, []);
  console.log("Verified simulator, film, bench downloads, indoor and stereo results and all voice previews.");
} finally {
  await browser.close();
}
