import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { Practice, routes, words, readReplay, layout, sweep } from "../engine.js";

const rows = JSON.parse(
  readFileSync(new URL("../../src/wheelchair/wheelchairs/profiles.json", import.meta.url)),
);
const chairs = rows.flatMap((row) =>
  row.models ? row.models.map((name) => ({ ...row, name })) : [row],
);
const [navigator, foldawheel] = chairs;
const cues = {
  living: ["door", "straight", "nextLeft", "left", "straight", "arrived"],
  right: ["door", "straight", "nextRight", "right", "straight", "arrived"],
  box: ["door", "box", "blocked"],
  steps: ["door", "steps", "edge"],
  narrow: ["narrow", "tooNarrow"],
};

function run(sim, dt = 0.08) {
  sim.play();
  const heard = [sim.cue];
  for (let i = 0; i < Math.ceil(30 / dt) && !sim.terminal; ++i) {
    sim.advance(dt);
    if (sim.cue !== heard[heard.length - 1]) heard.push(sim.cue);
  }
  assert.ok(sim.terminal);
  assert.equal(sim.speed, 0);
  assert.equal(sim.spin, 0);
  const frozen = { ...sim.pose };
  sim.advance(1, -1, 1);
  assert.deepEqual(sim.pose, frozen);
  return heard;
}

for (const chair of [navigator, foldawheel]) {
  for (const route of Object.keys(routes)) {
    test(chair.name + " / " + route, () => {
      for (const dt of [0.017, 0.25]) {
        const sim = new Practice(chair, route, route === "narrow" ? 0.62 : 1.05);
        assert.deepEqual(run(sim, dt), cues[route]);
        if (sim.mode === "arrived") {
          assert.equal(sim.pose.x, sim.destination.x);
          assert.equal(sim.pose.z, sim.destination.z);
        } else {
          assert.equal(sim.mode, "blocked");
          assert.ok(Math.abs(sim.obstacle.distance - 0.12) < 1e-6);
        }
      }
    });
  }
}

test("each named footprint can run and has a distinct name", () => {
  assert.equal(chairs.length, 49);
  assert.equal(chairs.filter((v) => v.source).length, 10);
  assert.equal(new Set(chairs.map((c) => c.name)).size, chairs.length);
  for (const c of chairs) {
    const sim = new Practice(c);
    run(sim, 0.22);
    assert.equal(sim.mode, "arrived", c.name);
  }
});

test("every phrase has offline audio", () => {
  assert.deepEqual(
    readdirSync(new URL("../audio/", import.meta.url))
      .filter((f) => f.endsWith(".mp3"))
      .sort(),
    Object.keys(words)
      .map((key) => key + ".mp3")
      .sort(),
  );
});

test("door pass depends on footprint plus the two simulated margins", () => {
  const large = new Practice(navigator, "living", 0.65);
  const small = new Practice(foldawheel, "living", 0.65);
  const exact = new Practice(foldawheel, "living", 0.64);
  for (const s of [large, small, exact]) run(s);
  assert.equal(large.cue, "tooNarrow");
  assert.equal(small.cue, "arrived");
  assert.equal(exact.cue, "tooNarrow");
});

test("release, pause, manual takeover, reset and hard stop", () => {
  const sim = new Practice(navigator);
  sim.play();
  sim.advance(1);
  sim.pause();
  const paused = { ...sim.pose };
  sim.advance(1);
  assert.deepEqual(sim.pose, paused);
  sim.play();
  sim.advance(0.2, -1);
  assert.ok(sim.pose.x < paused.x);
  sim.advance(0);
  assert.equal(sim.mode, "idle");
  assert.equal(sim.speed, 0);
  sim.play();
  assert.deepEqual(sim.pose, new Practice(navigator).pose);
  sim.halt("stopped");
  sim.advance(0.3, 1);
  assert.equal(sim.speed, 0);
  sim.reset();
  assert.equal(sim.mode, "ready");
});

test("reverse, side clearance, pivot and long-step collision checks", () => {
  const sim = new Practice(navigator);
  sim.advance(0.1, -1);
  assert.equal(sim.cue, "behind");
  assert.ok(sim.travel < 0);
  sim.advance(3, -1);
  assert.equal(sim.mode, "blocked");
  sim.reset();
  sim.pose.z = 0.39;
  sim.pose.x = 5.1;
  sim.advance(0.05, 1);
  assert.equal(sim.cue, "nearLeft");
  sim.advance(1, 0, 1);
  assert.equal(sim.cue, "pivot");
  sim.reset();
  sim.advance(30, 1);
  assert.equal(sim.mode, "blocked");
  const result = sweep(
    { x: 0, z: 0, yaw: Math.PI / 4 },
    navigator,
    [{ x: 1, z: 1, w: 0.1, d: 0.1, kind: "wall" }],
    Math.PI / 4,
  );
  assert.equal(result.kind, "wall");
  assert.ok(result.distance > 0.8 && result.distance < 0.9);
});

const sample = {
  format: "wheelchair-camera-v1",
  camera: "narrow",
  device: "tizi",
  ms: [0, 50, 100, 351],
  skippedIds: 4,
};
test("exact and longer camera timeouts latch, including at end of replay", () => {
  for (const device of ["tizi", "mici"]) {
    for (const ms of [
      [0, 50, 300, 350],
      [0, 50, 311, 361],
      [0, 50],
    ]) {
      const sim = new Practice(navigator, "living", 1.05, readReplay({ ...sample, device, ms }));
      sim.play();
      sim.advance(0.299);
      assert.equal(sim.mode, "demo");
      sim.advance(0.005);
      assert.equal(sim.cue, "lost");
      sim.advance(1, 1);
      assert.equal(sim.mode, "lost");
      assert.equal(sim.speed, 0);
    }
    const good = new Practice(navigator, "living", 1.05, {
      ...sample,
      device,
      ms: [0, 50, 299, 548],
    });
    good.play();
    good.advance(0.75);
    assert.equal(good.mode, "demo");
  }
});

test("reject malformed dimensions, inputs and timing", () => {
  for (const patch of [
    { camera: "all" },
    { device: "unknown" },
    { ms: [0] },
    { ms: [1, 2] },
    { ms: [0, 1, 1] },
    { ms: [0, NaN] },
    { ms: [0, 180001] },
    { ms: [0, -1] },
    { skippedIds: -1 },
    { format: "other" },
  ])
    assert.throws(() => readReplay({ ...sample, ...patch }));
  for (const width of [NaN, Infinity, 0, 2])
    assert.throws(() => new Practice({ ...navigator, width }));
  assert.throws(() => layout("constructor", 0.8));
  assert.throws(() => layout("living", 0));
  for (const args of [
    [0.2, NaN],
    [0.2, 0, 2],
    [-1, 1],
  ]) {
    const sim = new Practice(foldawheel);
    sim.play();
    sim.advance(...args);
    assert.equal(sim.mode, "stopped");
  }
});

test("manual forward movement hears the upcoming turn in each direction", () => {
  for (const route of ["living", "right"]) {
    const sim = new Practice(navigator, route);
    sim.advance(6.5, 1);
    assert.equal(sim.cue, route === "right" ? "nextRight" : "nextLeft");
    sim.advance(2, 1);
    assert.equal(sim.cue, route === "right" ? "right" : "left");
  }
});
