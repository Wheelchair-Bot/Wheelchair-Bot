import { Practice, readReplay, routes, words } from "./engine.js";
import { makeWorld, makePlan } from "./scene.js";
import profiles from "../src/wheelchair/wheelchairs/profiles.json";

const $ = (id) => document.getElementById(id);
const all = (query) => Array.from(document.querySelectorAll(query));
const icons = {
  contrast: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 2v20M15 3v18M18 5v14M21 8v8",
  sound: "M3 9v6h4l5 4V5L7 9zM16 8q4 4 0 8M19 5q7 7 0 14",
  mute: "M3 9v6h4l5 4V5L7 9zM16 9l6 6m0-6-6 6",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9.5 9a2.6 2.6 0 1 1 4.3 2c-1 .8-1.8.9-1.8 2.4M12 17v.1",
  cube: "M12 2l9 5v10l-9 5-9-5V7l9-5M3 7l9 5 9-5M12 12v10",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  focus:
    "M3 9V5q0-2 2-2h4m6 0h4q2 0 2 2v4m0 6v4q0 2-2 2h-4m-6 0H5q-2 0-2-2v-4m13-3a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
  speed: "M3 18a10 10 0 1 1 18 0H3zm9-5 5-5M13 14a1 1 0 1 1-2 0 1 1 0 1 1 2 0",
  distance: "M3 5v14M21 5v14M6 12h12m-9-3-3 3 3 3m6-6 3 3-3 3",
  wave: "M2 11v3m4-7v10m4-14v18m4-14v11m4-13v14m4-9v4",
  repeat: "M3 9a9 9 0 1 1 1 9M3 3v6h6M11 9l5 3-5 3z",
  home: "M3 10l9-8 9 8v10q0 1-1 1h-5v-7H9v7H4q-1 0-1-1z",
  chevron: "M6 9l6 6 6-6",
  next: "M9 6l6 6-6 6",
  sliders:
    "M3 6h10m4 0h4M3 18h4m4 0h10M17 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0",
  seat: "M10 12a5 5 0 1 0 5 6M9 8l2 7h6l3 5 2-1M10 10h6M10 4a1.8 1.8 0 1 1-3.6 0 1.8 1.8 0 0 1 3.6 0",
  play: "M6 4q0-2 2-1l13 8q1.5 1 0 2L8 21q-2 1-2-1z",
  pause: "M5 4h4v16H5zM15 4h4v16h-4z",
  reset: "M3 9a9 9 0 1 1 1 9M3 3v6h6",
  arrow: "M12 20V4M5 11l7-7 7 7",
  stop: "M4 4h16v16H4z",
  camera: "M4 5h11q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2zM17 10l5-3v10l-5-3",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 11v5m0-9v.1",
};
function icon(node, name) {
  const fill = ["play", "pause", "stop"].includes(name) ? "currentColor" : "none";
  node.innerHTML =
    '<svg aria-hidden="true" viewBox="0 0 24 24" fill="' +
    fill +
    '" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.9"><path d="' +
    icons[name] +
    '"/></svg>';
}
all("[data-icon]").forEach((el) => icon(el, el.dataset.icon));
const chairs = profiles.flatMap((row) =>
  row.models
    ? row.models.map((name) => ({
        name,
        width: row.width,
        length: row.length,
        basis: row.name + " example size. Replace with measurements.",
      }))
    : [row],
);
chairs.push({
  name: "Custom chair",
  width: 0.65,
  length: 1.05,
  basis: "Enter your own measurements.",
});
const examplesStart = chairs.findIndex((chair) => !chair.source);
chairs.forEach((item, i) => {
  if ([0, examplesStart, chairs.length - 1].includes(i)) {
    const group = document.createElement("optgroup");
    group.label =
      i === 0
        ? "Published sizes"
        : i === examplesStart
          ? "Example sizes · edit to match"
          : "Your dimensions";
    $("chair").append(group);
  }
  $("chair").lastChild.append(new Option(item.name, i));
});
for (const [id, label] of Object.entries(routes)) $("route").add(new Option(label, id));
const audio = new Audio();
const files = VOICE_FILES;
let voice = true,
  phrase = 0;
function quiet() {
  phrase++;
  audio.onended = null;
  audio.pause();
}
function say(...sequence) {
  quiet();
  if (!voice) return;
  const ticket = phrase;
  function next() {
    if (ticket !== phrase || !sequence.length) return;
    audio.src = files[sequence.shift()];
    audio.onended = next;
    audio
      .play()
      .then(() => {
        $("audioNotice").hidden = true;
      })
      .catch(() => {
        if (ticket === phrase) $("audioNotice").hidden = false;
      });
  }
  next();
}
function setVoice(on) {
  voice = on;
  const button = $("voice");
  button.setAttribute("aria-pressed", String(on));
  button.querySelector("span").textContent = on ? "Voice on" : "Voice off";
  icon(button.querySelector("i"), on ? "sound" : "mute");
  if (on) say(sim.cue);
  else {
    quiet();
    $("audioNotice").hidden = true;
  }
}

let canvas = document.querySelector("canvas");
let world,
  view = "room",
  sim,
  config,
  opening = 1.05,
  replay = null;
try {
  world = makeWorld(canvas);
} catch {
  const fresh = canvas.cloneNode();
  canvas.replaceWith(fresh);
  canvas = fresh;
  world = makePlan(canvas);
  $("views").hidden = true;
}
let lastCue,
  lastMode,
  dirty = true;
canvas.addEventListener("webglcontextlost", (e) => {
  e.preventDefault();
  release();
  sim.pause();
});
canvas.addEventListener("webglcontextrestored", () => {
  dirty = true;
});
const held = new Map();
const controls = all("[data-move]");
const active = () => new Set(held.values());
function release() {
  held.clear();
  controls.forEach((b) => b.classList.remove("pressed"));
}
const stateNames = {
  ready: "Ready",
  manual: "Manual",
  demo: "Demo",
  paused: "Paused",
  idle: "At rest",
  stopped: "Stopped",
  blocked: "Blocked",
  lost: "Data gap",
  arrived: "Arrived",
};
function render(announce = true) {
  if (sim.mode !== lastMode) {
    lastMode = sim.mode;
    $("status").textContent = stateNames[lastMode];
    const live = lastMode === "demo";
    $("play").querySelector("span").textContent = live
      ? "Pause demo"
      : sim.terminal || sim.manual
        ? "Restart demo"
        : lastMode === "paused"
          ? "Resume demo"
          : "Play demo";
    icon($("play").querySelector("i"), live ? "pause" : "play");
    if (sim.terminal) release();
  }
  if (sim.cue !== lastCue) {
    lastCue = sim.cue;
    const stopped = sim.terminal && sim.mode !== "arrived";
    const level = stopped ? "stop" : sim.warning ? "warning" : "";
    if (level) document.body.dataset.level = level;
    else delete document.body.dataset.level;
    $("cue").textContent = words[sim.cue];
    if (announce) say(sim.cue);
  }
  $("cueLabel").textContent =
    document.body.dataset.level === "stop"
      ? "Simulation stopped"
      : sim.warning
        ? "Caution"
        : sim.mode === "idle"
          ? "Last guidance"
          : "Voice guidance";
  $("speed").textContent = Math.abs(sim.speed).toFixed(2);
  $("rangeLabel").textContent = sim.lastDirection < 0 ? "Behind" : "Ahead";
  $("range").textContent = sim.obstacle.distance.toFixed(2);
  world.draw(sim, view);
  dirty = false;
}
function reset(announce = true) {
  release();
  quiet();
  if (!config) config = { ...chairs[$("chair").value] };
  sim = new Practice(config, $("route").value, opening, replay);
  world.load(sim);
  $("dimensions").textContent =
    (config.edited ? "Custom" : config.source ? "Listed" : "Example") +
    " · " +
    +(config.width * 100).toFixed(2) +
    " × " +
    +(config.length * 100).toFixed(2) +
    " cm";
  $("camera").querySelector("span").textContent = replay
    ? (replay.device === "tizi" ? "comma 3X" : "comma four") + " · timing replay"
    : "comma camera replay";
  lastCue = null;
  render(false);
  if (announce) say("reset");
}
function play() {
  release();
  if (sim.mode === "demo") sim.pause();
  else sim.play();
  lastCue = null;
  render();
}
function interrupt(stop = false) {
  release();
  if (stop) sim.halt("stopped");
  else sim.pause();
  render();
}
let size = "";
function resize() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  const key = [w, h, devicePixelRatio].join("/");
  if (!w || !h || key === size) return;
  size = key;
  world.resize(w, h, Math.min(window.devicePixelRatio || 1, 2));
  dirty = true;
}
function openPanel(id) {
  interrupt();
  quiet();
  $(id).showModal();
}
$("contrast").onclick = () => {
  const enabled = document.documentElement.classList.toggle("contrast");
  $("contrast").setAttribute("aria-pressed", String(enabled));
};
$("voice").onclick = () => setVoice(!voice);
$("repeat").onclick = () => setVoice(true);
$("play").onclick = play;
$("reset").onclick = () => reset();
$("stop").onclick = () => interrupt(true);
$("help").onclick = () => openPanel("guide");
if (HOSTED) {
  const previews = all("#guide audio");
  $("guide").addEventListener("close", () => previews.forEach((audio) => audio.pause()));
  previews.forEach((audio) => {
    const panel = audio.closest("details");
    panel.addEventListener("toggle", () => {
      if (!panel.open) audio.pause();
    });
    audio.addEventListener("play", () => {
      for (const other of previews) if (other !== audio) other.pause();
    });
  });
  const movie = $("movie");
  const film = $("film");
  $("watch").onclick = () => {
    openPanel("movie");
    if (film.ended) film.currentTime = 0;
    // Native controls and a direct file link stay available if autoplay is blocked.
    film.play().catch(() => film.focus());
  };
  movie.onclose = () => {
    film.pause();
    $("play").focus({ preventScroll: true });
  };
  $("tryDemo").onclick = () => {
    film.pause();
    movie.close();
    play();
    $("play").scrollIntoView({ block: "nearest" });
  };
}
$("listen").onclick = () => {
  $("guide").close();
  if (!voice) setVoice(true);
  say("welcome", "start", "escape");
};
all("[data-close]").forEach((b) => (b.onclick = () => b.closest("dialog").close()));
all("[data-view]").forEach(
  (b) =>
    (b.onclick = () => {
      view = b.dataset.view;
      all("[data-view]").forEach((v) => v.setAttribute("aria-pressed", String(v === b)));
      dirty = true;
    }),
);
$("route").onchange = () => {
  opening = $("route").value === "narrow" ? 0.62 : 1.05;
  reset();
};
$("chair").onchange = () => {
  config = null;
  reset();
  if (config.name === "Custom chair") $("tune").click();
};
$("tune").onclick = () => {
  $("basis").textContent = config.name + " · " + config.basis;
  for (const [id, v] of Object.entries({
    width: config.width,
    length: config.length,
    gap: opening,
  }))
    $(id).value = +(v * 100).toFixed(3);
  openPanel("settings");
};
$("settingsForm").onsubmit = (e) => {
  e.preventDefault();
  config = {
    ...config,
    edited: true,
    width: $("width").valueAsNumber / 100,
    length: $("length").valueAsNumber / 100,
  };
  opening = $("gap").valueAsNumber / 100;
  $("settings").close();
  reset();
};

let pending = null,
  loadId = 0,
  selected = "";
const deviceName = (id) => (id === "mici" ? "comma four" : "comma 3X");
function inspect(value, detail = "") {
  pending = value;
  $("useTiming").disabled = !pending && !!$("timing").value;
  if (!value) {
    $("result").textContent = detail;
    return;
  }
  const gaps = value.ms.slice(1).map((t, i) => t - value.ms[i]);
  $("result").textContent = [
    deviceName(value.device),
    value.camera,
    value.ms.length + " frames",
    Math.max(...gaps).toFixed(1) + " ms longest gap",
    value.skippedIds + " skipped IDs",
  ].join(" · ");
}
$("camera").onclick = () => {
  $("timing").value = selected;
  $("import").value = "";
  $("importLabel").hidden = selected !== "import";
  inspect(replay);
  openPanel("replay");
};
$("timing").onchange = () => {
  loadId++;
  const id = $("timing").value;
  $("importLabel").hidden = id !== "import";
  $("import").value = "";
  if (!id || id === "import") {
    inspect(null);
    return;
  }
  const ms = Array.from({ length: 101 }, (_, i) => 50 * i).filter((t) => t <= 2750 || t >= 3450);
  inspect(
    readReplay({
      format: "wheelchair-camera-v1",
      device: id,
      camera: "narrow",
      ms,
      skippedIds: 13,
    }),
  );
};
$("import").onchange = async () => {
  const ticket = ++loadId;
  inspect(null);
  const file = $("import").files[0];
  try {
    if (!file || file.size > 256000) throw Error();
    const data = readReplay(JSON.parse(await file.text()));
    if (ticket === loadId) inspect(data);
  } catch {
    if (ticket === loadId) inspect(null, "Choose a valid timing JSON file under 256 KB.");
  }
};
$("replay").onclose = () => {
  loadId++;
};
$("useTiming").onclick = () => {
  selected = $("timing").value;
  replay = pending;
  $("replay").close();
  reset();
};

const directions = {
  ArrowUp: "up",
  ArrowDown: "down",
  ArrowLeft: "left",
  ArrowRight: "right",
  KeyW: "up",
  KeyS: "down",
  KeyA: "left",
  KeyD: "right",
};
function hold(id, name) {
  if (sim.terminal) return;
  held.set(id, name);
  controls.forEach((b) => b.classList.toggle("pressed", active().has(b.dataset.move)));
}
function letGo(id) {
  if (!held.delete(id)) return;
  controls.forEach((b) => b.classList.toggle("pressed", active().has(b.dataset.move)));
  if (!held.size && sim.mode === "manual") {
    sim.advance(0);
    render();
  }
}
controls.forEach((button) => {
  button.onpointerdown = (e) => {
    if (e.button !== 0) return;
    button.setPointerCapture(e.pointerId);
    hold(e.pointerId, button.dataset.move);
  };
  button.onpointerup =
    button.onpointercancel =
    button.onlostpointercapture =
      (e) => letGo(e.pointerId);
  button.oncontextmenu = (e) => e.preventDefault();
  // Keyboard or assistive technology activation gives one bounded step.
  button.onclick = (e) => {
    if (e.detail) return;
    const d = button.dataset.move;
    sim.advance(
      0.22,
      Number(d === "up") - Number(d === "down"),
      Number(d === "right") - Number(d === "left"),
    );
    sim.advance(0);
    render();
  };
});
window.addEventListener("keydown", (e) => {
  if (document.querySelector("dialog[open]") || e.altKey || e.metaKey || e.ctrlKey) return;
  const k = e.code;
  if (k === "Escape") {
    e.preventDefault();
    if (!e.repeat) interrupt(true);
    return;
  }
  if (["SELECT", "INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
  if (directions[k]) {
    e.preventDefault();
    if (!e.repeat) hold(k, directions[k]);
    return;
  }
  if (e.repeat) return;
  if (/^Digit[1-5]$/.test(k)) {
    $("route").selectedIndex = Number(k.slice(-1)) - 1;
    $("route").onchange();
  }
  if (HOSTED && k === "KeyP") $("watch").click();
  if (k === "KeyR") setVoice(true);
  if (k === "KeyV") setVoice(!voice);
  if (k === "Home") {
    e.preventDefault();
    reset();
  }
  if (k === "Enter" && e.target.tagName !== "BUTTON") {
    e.preventDefault();
    play();
  }
  if (k === "Space" && e.target.tagName !== "BUTTON") {
    e.preventDefault();
    interrupt(true);
  }
});
window.addEventListener("keyup", (e) => letGo(e.code));
window.addEventListener("blur", () => interrupt());
document.addEventListener("visibilitychange", () => {
  if (document.hidden) interrupt();
});
resize();
reset(false);
new ResizeObserver(resize).observe(canvas);
let last = performance.now();
function tick(t) {
  const dt = Math.max(0, (t - last) / 1000);
  last = t;
  if (held.size || sim.mode === "demo" || sim.mode === "manual") {
    if (dt > 0.45 && (held.size || sim.manual)) interrupt();
    else {
      const keys = active();
      const forward = Number(keys.has("up")) - Number(keys.has("down"));
      const turn = Number(keys.has("right")) - Number(keys.has("left"));
      if (keys.size && !forward && !turn) interrupt();
      else {
        sim.advance(Math.min(dt, 0.25), forward, turn);
        render();
      }
    }
  } else if (dirty) render(false);
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);
