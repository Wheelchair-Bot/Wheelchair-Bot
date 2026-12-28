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
  const shot = name => page.screenshot({ path: "../dist/pages-" + name + ".png" });
  async function checkLayout(name) {
    await page.evaluate(() => document.fonts.ready);
    await page.evaluate(() => Promise.all([...document.images].map(image => image.decode())));
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    await shot(name);
    for (const width of [320, 390, 768, 1024, 1280]) {
      await page.setViewportSize({ width, height: 844 });
      assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth), name + " width " + width);
      if (width === 390) await shot(name + "-mobile");
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  }
  async function openFromHome(path) {
    await page.locator(`a[href="${path}"]:visible`).first().click();
    await page.waitForURL(new URL(path, url).href);
  }
  assert.ok((await page.goto(url)).ok());
  await checkLayout("home");
  const stats = await page.locator(".numbers dd").allTextContents();
  assert.deepEqual(stats.map(s => s.trim()), ["36", "22,688", "55 of 55", "51 of 55"]);
  assert.deepEqual(await page.locator(".edge dd").allTextContents(), ["43 of 452", "111 of 492"]);
  for (const asset of ["Wheelchair-Bot-stereo.zip", "Wheelchair-Bot-stereo.sha256", "Stereo-voice.mp3", "Stereo-voice.wav"]) {
    assert.equal(await page.locator(`#kits a[href="${asset}?v=7"]`).count(), 1, asset);
  }
  for (const path of ["warnings-preview.mp3", "new-warnings.wav", "warnings-preview.txt", "index.html#warnings"]) {
    assert.equal(await page.locator(`#warnings a[href="stereo-v7/${path}"]`).count(), 1, path);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator("#menu").click();
  await page.locator("#navigation a[href='#warnings']").click();
  assert.equal(await page.locator("#menu").getAttribute("aria-expanded"), "false");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.locator(".bubble").click();
  await page.waitForFunction(() => document.querySelector("#word").currentTime > 0);
  assert.equal(await page.locator("#word").getAttribute("src"), "assets/stereoCloseQuick.wav");
  const video = page.locator("#replay-video");
  await page.locator("#watch").click();
  await page.waitForFunction(() => document.querySelector("#replay-video").currentTime > 0);
  assert.equal(await video.evaluate(v => v.videoWidth), 1536);
  assert.ok(Math.abs(await video.evaluate(v => v.duration) - 18.725) < 0.05);
  assert.ok((await video.evaluate(v => v.currentSrc)).endsWith("/edge-bench/foreground-occlusion.mp4"));
  // Chromium restricts loading a VTT sidecar from file URLs.
  if (new URL(url).protocol !== "file:") {
    await video.evaluate(v => { v.textTracks[0].mode = "hidden"; });
    await page.waitForFunction(() => document.querySelector("#replay-video").textTracks[0].cues?.length === 6);
  }
  const excerpts = { close: 1.5125, far: 1.3864, middle: 1.6646 };
  const clips = new Set();
  for (const button of await page.locator("[data-preview]").all()) {
    await button.click();
    await page.waitForFunction(() => {
      const audio = document.querySelector("#sample-audio");
      return !audio.paused && audio.currentTime > 0 && document.querySelector("#replay-video").paused;
    });
    const id = await button.getAttribute("data-preview");
    const [src, duration] = await page.locator("#sample-audio").evaluate(a => [a.currentSrc, a.duration]);
    assert.equal(src, new URL("stereo-v7/preview-" + id + ".wav", url).href);
    assert.ok(Math.abs(duration - excerpts[id]) < 0.01, src);
    clips.add(id);
  }
  assert.deepEqual(clips, new Set(Object.keys(excerpts)));
  await video.evaluate(v => v.play());
  await page.waitForFunction(() => document.querySelector("#sample-audio").paused);
  await video.evaluate(v => v.pause());

  const preview = page.locator("#warnings audio");
  for (const revision of [7, 6, 5]) {
    const folder = "stereo-v" + revision;
    await openFromHome(folder + "/index.html");
    await checkLayout(folder);
    const comparison = JSON.parse(await page.textContent("#data"));
    const { scenes, groups } = comparison;
    assert.equal(await page.locator("#list tr").count(), 36);
    assert.equal(await page.locator("#choice option").count(), 36);
    assert.equal(new Set(scenes.map(s => s.name)).size, 36);
    assert.equal(scenes.reduce((n, s) => n + s.track.length, 0), 22688);
    const baseline = groups.all[revision === 7 ? "v6" : "v5"].speech;
    assert.equal(baseline.matched, 42);
    assert.equal(baseline.sessions, 19);
    assert.equal(baseline.matching_onset, 50);
    const completions = {
      4: [26, 20, 46], 5: [27, 24, 51], 6: [27, 24, 51], 7: [29, 26, 55],
    };
    for (const [index, subset] of ["first14", "additional22", "all"].entries()) {
      await page.selectOption("#subset", subset);
      const row = page.locator("#summary tr").filter({ hasText: "Distance warnings completed" });
      const expected = [revision - 1, revision].map(v => completions[v][index]);
      assert.deepEqual(await row.locator("td").allTextContents(), expected.map(n => n + " / " + n));
    }
    const filters = {
      5: { silent: 21, remaining: 17, all: 36, dark: 3, other_held: 15, close_held: 3, recovered: 4 },
      6: { silent: 17, all: 36, dark: 3, other_held: 11, close_held: 3, gained: 6 },
      7: { silent: 17, remaining: 13, all: 36, dark: 3, other_held: 10, close_held: 4, gained: 7, recovered: 4 },
    }[revision];
    for (const [group, count] of Object.entries(filters)) {
      await page.selectOption("#group", group);
      assert.equal(await page.locator("#examples button").count(), count, group);
    }
    if (revision < 7) {
      const release = "https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/download/stereo-bench-v" + revision;
      const kit = page.getByRole("link", { name: "Download v" + revision + " bench kit" });
      assert.equal(await kit.getAttribute("href"), release + "/Wheelchair-Bot-stereo.zip");
    }
    if (revision === 5) {
      assert.equal(groups.all.v4.speech.matched, 37);
      assert.equal(groups.all.v4.speech.sessions, 15);
      await page.locator("#examples button").filter({ hasText: "Desk in fast motion" }).click();
      assert.match(await page.innerText("#trace"), /v5 · Distance warning started/);
      assert.match(await page.locator("#moment").getAttribute("aria-valuetext"), /Distance warning started/);
      assert.match(await page.innerText("#before"), /No distance warnings/);
      assert.equal(await page.locator("#after li button").filter({ hasText: "Close." }).count(), 2);
    } else if (revision === 6) {
      assert.deepEqual(groups.all.v6.speech, groups.all.v5.speech);
      assert.deepEqual(await page.locator("#numbers strong").allTextContents(), ["51 / 51", "42 / 452", "101 / 492"]);
      assert.equal(await page.locator('a[href="silence.csv"]').count(), 1);
      assert.equal(scenes.filter(s => s.audit).length, 17);
      assert.equal(scenes[await page.inputValue("#choice")].name, "scale_change");
      await page.locator("#examples button").filter({ hasText: "Approach and retreat" }).click();
      assert.match(await page.innerText("#after .diagnosis"), /11 close/);
      assert.match(await page.innerText("#after"), /No distance warnings/);
      assert.match(await page.innerText("#audit"), /possible starts/);
      const trace = await page.textContent("#trace");
      assert.match(trace, /v5 · Waiting for usable camera exposures.*v6 · Startup audio/);
      assert.ok((await page.locator("#moment").getAttribute("aria-valuetext")).includes(trace));
    } else {
      const { speech } = groups.all.v7;
      assert.equal(speech.sessions, 23);
      assert.equal(speech.matched, 51);
      assert.equal(speech.matching_onset, 55);
      assert.deepEqual(await page.locator("#numbers strong").allTextContents(), ["55 / 55", "43 / 452", "111 / 492"]);
      await page.locator("#examples button").filter({ hasText: "Cables 3" }).click();
      assert.match(await page.innerText("#trace"), /v6 · Startup audio.*v7 · Distance warning started/);
      assert.match(await page.innerText("#before"), /No distance warnings/);
      assert.equal(await page.locator("#after li button").filter({ hasText: "Close." }).count(), 1);
    }
    const breakdown = page.locator("#why summary").filter({ hasText: "dim edges" });
    await breakdown.click();
    assert.equal(await page.locator("#breakdown tr").count(), 6);
    const local = { 5: ["11", "33", "44"], 6: ["15", "34", "49"], 7: ["16", "36", "52"] }[revision];
    assert.deepEqual(await page.locator("#breakdown tr").last().locator("td").allTextContents(), local);
    await breakdown.click();
    for (const file of ["warnings-preview.txt", revision === 7 ? "new-warnings.wav" : "warnings-preview.wav", "warnings-preview.mp3"]) {
      assert.ok(await page.locator(`#warnings a[href="${file}"]`).count(), file);
    }
    if (revision === 7) {
      const lines = page.locator("#transcript li");
      assert.equal(await lines.count(), 4);
      assert.deepEqual(await lines.locator("b").allTextContents(),
        ["Test only. Close.", "One to two meters.", "Half a meter to one meter.", "One to two meters."]);
      for (const [i, clip] of comparison.preview.entries()) {
        await lines.nth(i).locator("button").first().click();
        await page.waitForFunction(start => {
          const audio = document.querySelector("#warnings audio");
          return !audio.paused && audio.currentTime > start;
        }, clip.start);
        await lines.nth(i).locator("button").last().click();
        assert.ok(await preview.evaluate(audio => audio.paused));
        assert.equal(scenes[await page.inputValue("#choice")].name, clip.name);
        assert.equal(await page.inputValue("#moment"), String(clip.index));
        assert.match(await page.innerText("#trace"), /v7 · Distance warning started/);
      }
    } else {
      await page.locator("#warnings summary").click();
      assert.match(await page.innerText("#warnings details"), /One to two meters\..*Half a meter to one meter\..*Close\..*Close\..*Close\./s);
      await page.locator("#warnings summary").click();
    }
    // Decode both complete timelines locally. Only sample full tracks on the live site.
    if (new URL(url).protocol === "file:") {
      const tracks = new Set();
      for (const [index, scene] of scenes.entries()) {
        await page.selectOption("#choice", String(index));
        for (const version of ["before", "after"]) {
          const panel = page.locator("#" + version);
          const events = scene[version].events;
          assert.equal(await panel.locator("li button").count(), events.length);
          const [src, duration] = await panel.locator("audio").evaluate(async audio => {
            await audio.play();
            audio.pause();
            return [audio.currentSrc, audio.duration];
          });
          const source = version === "before" ? "stereo-v" + (revision - 1) : folder;
          assert.equal(src, new URL(source + "/audio/" + scene.name + ".wav", url).href);
          assert.ok(duration >= events.at(-1).stop - 0.001, src);
          tracks.add(src);
        }
      }
      assert.equal(tracks.size, 72);
    }
    await page.locator("#list button").filter({ hasText: /^Plant 2$/ }).click();
    assert.doesNotMatch(await page.innerText("#listen"), /Cut after/);
    await preview.evaluate(a => a.play());
    assert.ok(Math.abs(await preview.evaluate(a => a.duration) - (revision === 7 ? 7.45 : 15.15)) < 0.1);
    for (const version of ["before", "after"]) {
      await page.locator("#" + version + " li button").filter({ hasText: "Close." }).click();
      await page.waitForFunction(id => {
        const player = document.querySelector("#" + id + " audio");
        return !player.paused && player.currentTime > 1.6 &&
          [...document.querySelectorAll("audio")].every(a => a === player || a.paused);
      }, version);
    }
    await page.locator("#moment").press("End");
    assert.ok(await page.locator("#moment").evaluate(s => s.value === s.max));
    assert.ok(await page.locator("#listen audio").evaluateAll(players => players.every(a => a.paused)));
    for (const [side, column] of [["Left", 7], ["Right", 8]]) {
      await page.click("#go" + side);
      const selected = scenes[await page.inputValue("#choice")].track[await page.inputValue("#moment")];
      assert.ok(selected[6] && selected[column] >= 250 && selected[column] < 500);
      assert.match(await page.innerText("#edges"), /Dim light/);
    }
    console.log("Verified", folder, "comparison, diagnostics, speech and dim edge examples.");
    await page.goto(url);
  }
  await openFromHome("stereo-v4/index.html");
  await checkLayout("stereo-v4");
  assert.equal(await page.locator("#list tr").count(), 36);
  await page.locator("#list button").filter({ hasText: /^Plant 2$/ }).click();
  assert.match(await page.innerText("#before"), /Cut after 111 ms/);
  assert.doesNotMatch(await page.innerText("#after"), /Cut after/);
  await preview.evaluate(a => a.play());
  assert.ok(Math.abs(await preview.evaluate(a => a.duration) - 12) < 0.1);
  await page.goto(url);
  await openFromHome("edge-bench/index.html");
  await checkLayout("edge-bench");
  const edge = JSON.parse(await page.textContent("#data"));
  assert.equal(await page.locator("#recordings tr").count(), 22);
  assert.equal(await page.locator("#scene option").count(), 22);
  assert.equal(await page.locator("#edges tr").count(), 4);
  assert.equal(edge.all.pairs, 15136);
  assert.equal(edge.speech.starts, 17);
  assert.equal(edge.speech.finished, 7);
  assert.equal(new Set(edge.scenes.map(s => s.audio)).size, 22);
  assert.equal(edge.scenes.flatMap(s => Object.keys(s.photos)).length, 30);
  assert.match(await page.innerText("#events"), /Cut short/);
  await page.locator("#events button").filter({ hasText: "Close." }).first().click();
  await page.waitForFunction(() => {
    const audio = document.querySelector("#voice");
    return !audio.paused && audio.currentTime > 4.28;
  });
  assert.equal(edge.examples.length, 6);
  for (const { name, index, label } of edge.examples) {
    await page.getByRole("button", { name: label, exact: true }).click();
    assert.equal(await page.inputValue("#scene"), name);
    assert.equal(await page.inputValue("#seek"), String(index));
    assert.ok(await page.locator("#voice").evaluate(a => a.paused));
    await page.locator(".pair img").evaluateAll(images => Promise.all(images.map(img => img.decode())));
    if (index === 406) assert.match(await page.innerText("#caption"), /Nearest 414 mm.*Raw 926 mm/);
  }
  // Check every source in CI without making the live smoke test fetch the full archive.
  if (new URL(url).protocol === "file:") {
    for (const scene of edge.scenes) {
      await page.selectOption("#scene", scene.name);
      assert.equal(await page.locator("#events button").count(), scene.events.length);
      const duration = await page.locator("#voice").evaluate(async a => {
        await a.play();
        a.pause();
        return a.duration;
      });
      assert.ok(duration >= scene.events.at(-1).stop - 0.001, scene.name);
      await page.evaluate(files => Promise.all(files.map(src => {
        const image = new Image();
        image.src = src;
        return image.decode();
      })), Object.values(scene.photos).flat());
    }
  }
  await page.locator("#seek").press("End");
  assert.ok(await page.locator("#seek").evaluate(s => s.value === s.max));
  console.log("Verified homepage, replay, spoken samples and the 22-recording indoor report.");
  await page.goto(url);
  await page.addInitScript(() => {
    const AudioElement = window.Audio;
    window.Audio = class extends AudioElement {
      constructor(...args) {
        super(...args);
        window.cueAudio = this;
      }
    };
  });
  await openFromHome("simulator.html");
  console.log("Browser loaded", page.url());
  await page.waitForFunction(() => {
    const canvas = document.querySelector("canvas");
    const gl = canvas?.getContext("webgl2");
    if (!gl) return document.getElementById("views").hidden;
    const rgba = new Uint8Array(4);
    gl.readPixels(gl.drawingBufferWidth / 2, gl.drawingBufferHeight / 2, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
    return rgba[3] > 0;
  });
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
  async function checkVersion(version, locator, expected, attribute = "href") {
    const actual = new URL(await locator.getAttribute(attribute), page.url());
    const asset = new URL(expected, page.url());
    asset.searchParams.set("v", String(version));
    assert.equal(actual.href, asset.href);
  }
  async function checkWav(link, duration) {
    const seconds = await link.evaluate(a => new Promise((resolve, reject) => {
      const audio = new Audio();
      audio.onloadedmetadata = () => resolve(audio.duration);
      audio.onerror = () => reject(new Error("Could not decode " + a.href));
      audio.src = a.href;
    }));
    assert.ok(Math.abs(seconds - duration) < 0.01);
  }
  assert.match(await stereo.innerText(), /Close\..*Distance unavailable/s);
  const kitWav = stereo.locator('a[href*="Stereo-voice.wav"]');
  await checkVersion(7, kitWav, "Stereo-voice.wav");
  await checkWav(kitWav, 12.379);
  await checkVersion(7, stereo.getByRole("link", { name: /Download standalone stereo kit v7/ }), "Wheelchair-Bot-stereo.zip");
  await checkVersion(7, stereo.locator('a[href*="Wheelchair-Bot-stereo.sha256"]'), "Wheelchair-Bot-stereo.sha256");
  const board = stereo.getByRole("link", { name: /calibration checkerboard/ });
  const [target] = await Promise.all([page.waitForEvent("popup"), board.click()]);
  await target.waitForLoadState();
  assert.equal(target.url(), new URL("Stereo-checkerboard.svg", url).href);
  assert.equal(await target.locator("svg").getAttribute("width"), "280mm");
  assert.equal(await target.locator("svg").getAttribute("height"), "195mm");
  assert.equal(await target.locator("pattern").getAttribute("width"), "48");
  await target.close();
  const stereoAudio = stereo.getByLabel(/12 seconds/);
  await checkVersion(7, stereoAudio, "Stereo-voice.mp3", "src");
  await stereoAudio.evaluate((audio) => audio.play());
  await page.waitForFunction(() => document.querySelector("#stereoVoice").currentTime > 0 && document.querySelector("#replayVoice").paused);
  assert.ok(Math.abs(await stereoAudio.evaluate((audio) => audio.duration) - 12.379) < 0.1);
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
  await checkVersion(3, measured.locator("a").first(), "indoor-stereo/index.html");
  await checkVersion(3, measured.locator('a[href*="#warnings"]'), "indoor-stereo/index.html#warnings");
  await checkVersion(3, measured.locator('a[href*="Indoor-stereo-preview.wav"]'), "indoor-stereo/Indoor-stereo-preview.wav");
  await checkVersion(3, measured.getByLabel(/12 seconds/), "indoor-stereo/Indoor-stereo-preview.mp3", "src");
  await measured.locator("audio").evaluate(audio => audio.play());
  await page.waitForFunction(() => document.querySelector("#indoorStereoVoice").currentTime > 0 && document.querySelector("#stereoReplayVoice").paused);
  assert.ok(Math.abs(await measured.locator("audio").evaluate(a => a.duration) - 11.75) < 0.1);
  for (const [version, seconds, previousPlayer] of [
    [4, 12, "#indoorStereoVoice"], [5, 15.15, "#stereoV4 audio"], [6, 15.15, "#stereoV5 audio"],
    [7, 7.45, "#stereoV6 audio"],
  ]) {
    const panel = page.locator("#stereoV" + version);
    await panel.locator("summary").click();
    const folder = "stereo-v" + version;
    assert.equal(await panel.locator(`a[href="${folder}/index.html"]`).count(), 1);
    assert.equal(await panel.locator("audio").getAttribute("src"), folder + "/warnings-preview.mp3");
    await panel.locator("audio").evaluate(a => a.play());
    await page.waitForFunction(([id, previous]) => document.querySelector(id).currentTime > 0 &&
      document.querySelector(previous).paused, ["#stereoV" + version + " audio", previousPlayer]);
    assert.ok(Math.abs(await panel.locator("audio").evaluate(a => a.duration) - seconds) < 0.1);
  }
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
  const pausedAt = await page.locator("#preview").evaluate(a => a.currentTime);
  await page.getByRole("button", {name: "Resume preview"}).click();
  // Wait for the resumed player's play event to silence other sources before switching.
  await page.getByRole("button", {name: "Pause preview"}).waitFor();
  await page.waitForFunction(t => document.querySelector("#preview").currentTime > t + 0.1, pausedAt);
  const examples = page.locator("#examples audio");
  assert.equal(await examples.count(), 7);
  for (const [index, audio] of (await examples.all()).entries()) {
    await audio.evaluate(a => a.play());
    await page.waitForFunction(i => document.querySelectorAll("#examples audio")[i].currentTime > 0, index);
    assert.ok(Math.abs(await audio.evaluate(a => a.duration) - 2.95) < 0.02);
    assert.equal(await page.evaluate(() => [...document.querySelectorAll("audio")].filter(a => !a.paused).length), 1);
  }
  assert.match(await page.innerText("#examples .clip:has-text('3X · thin')"), /Under half a meter/);
  assert.equal(await page.locator("#comparison").count(), 1);
  const previous = page.getByLabel("Previous 3X interrupted warning");
  const updated = page.getByLabel("Updated 3X complete warning");
  await previous.evaluate(a => a.play());
  await page.waitForFunction(() => document.querySelector('audio[aria-label="Previous 3X interrupted warning"]').currentTime > 0);
  await updated.evaluate(a => a.play());
  assert.ok(await previous.evaluate(a => a.paused));
  assert.notEqual(await previous.getAttribute("src"), await updated.getAttribute("src"));
  assert.equal(await updated.getAttribute("src"), await examples.nth(4).getAttribute("src"));
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth), "stereo width " + width);
  }
  const indoorStereo = new URL("indoor-stereo/index.html?v=3#warnings", url);
  assert.ok((await page.goto(indoorStereo.href)).ok());
  assert.match(await page.innerText("#lead"), /26 of 26 distance warnings finished/);
  assert.equal(await page.locator("#recordings tr").count(), 14);
  await checkVersion(3, page.locator('#warnings a[href*=".mp3"]'), "Indoor-stereo-preview.mp3");
  await checkVersion(3, page.locator("#preview"), "Indoor-stereo-preview.mp3", "src");
  const previewWav = page.locator("#warnings a[download]");
  await checkVersion(3, previewWav, "Indoor-stereo-preview.wav");
  await checkWav(previewWav, 11.75);
  await page.locator("#warnings summary").click();
  assert.match(await page.innerText("#warnings details"), /Close\..*Half a meter to one meter\..*One to two meters\./s);
  await page.locator("#preview").evaluate(audio => audio.play());
  await page.waitForFunction(() => document.querySelector("#preview").currentTime > 0);
  assert.ok(Math.abs(await page.locator("#preview").evaluate(audio => audio.duration) - 11.75) < 0.1);
  await page.locator("#events button").filter({ hasText: "Close." }).first().click();
  await page.waitForFunction(() => {
    const voice = document.querySelector("#voice");
    return voice.currentTime > 2.15 && !voice.paused && document.querySelector("#preview").paused;
  });
  await page.locator("#voice").evaluate(audio => audio.pause());

  const data = JSON.parse(await page.textContent("#data"));
  const warnings = data.scenes.flatMap(s => s.events).filter(e => e.index != null);
  assert.equal(warnings.length, 26);
  assert.ok(warnings.every(e => e.complete));
  assert.equal(warnings.filter(e => e.same_band_throughout).length, 25);
  assert.equal(data.scenes.length, 14);
  for (const scene of data.scenes) {
    await page.selectOption("#scene", scene.name);
    assert.equal(await page.locator("#events button").count(), scene.events.length);
    assert.doesNotMatch(await page.innerText("#events"), /Cut short/);
    const player = page.locator("#voice");
    await checkVersion(3, player, scene.name + ".wav", "src");
    const duration = await player.evaluate(async audio => {
      await audio.play();
      audio.pause();
      return audio.duration;
    });
    assert.ok(duration >= scene.events.at(-1).stop - 0.001, scene.name);
    await page.evaluate(files => Promise.all(files.map(src => {
      const image = new Image();
      image.src = src;
      return image.decode();
    })), Object.values(scene.photos).flat());
  }
  assert.equal(await page.locator("#examples button").count(), 6);
  for (const [label, [name, frame]] of Object.entries(data.examples)) {
    await page.getByRole("button", {name: label, exact: true}).click();
    assert.equal(await page.inputValue("#scene"), name);
    assert.equal(await page.inputValue("#seek"), String(frame));
    assert.ok((await page.innerText("#caption")).startsWith("Original pair " + frame + " at "));
    await page.locator(".pair img").evaluateAll(images => Promise.all(images.map(img => img.decode())));
  }
  await page.selectOption("#scene", "boxes");
  assert.match(await page.innerText("#score"), /11 of 11 distance phrases finished/);
  assert.match(await page.innerText("#events"), /Different measured band during playback/);
  await page.selectOption("#scene", "desk_3");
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
