// Local coordinates are metres, +x east and +z south. Positive yaw turns right.
// No device input, motor output, browser or wall clock in the simulation core.
export const routes = {
  living: "Living room",
  box: "Delivery box",
  steps: "Stair landing",
  narrow: "Narrow doorway",
  right: "Right turn",
};

export const words = {
  ready: "Simulation ready.",
  door: "Doorway ahead. Go straight.",
  left: "Turn left.",
  right: "Turn right.",
  straight: "Continue straight.",
  ahead: "Obstacle ahead.",
  behind: "Obstacle behind.",
  blocked: "Stop. Path blocked.",
  edge: "Stop. Steps ahead.",
  narrow: "Narrow doorway.",
  arrived: "You’ve arrived.",
  paused: "Simulation paused.",
  stopped: "Simulation stopped.",
  reset: "Route reset.",
  nearLeft: "Close on your left.",
  nearRight: "Close on your right.",
  pivot: "Stop. Turn blocked.",
  reverse: "Backing up.",
  tooNarrow: "Stop. Doorway too narrow.",
  box: "Box ahead.",
  wall: "Slow down. Wall ahead.",
  lost: "Stop. Camera data lost.",
  steps: "Steps ahead.",
  nextLeft: "Left turn coming up.",
  nextRight: "Right turn coming up.",
  welcome: "Welcome to the simulator.",
  start: "Press Enter to play the demo.",
  escape: "Press Escape to stop.",
};

export const room = { width: 7.6, depth: 4.8, divider: 3.32, turn: 5.69 };
const margin = 0.12;
const skin = 0.025;
const speed = 0.54;
const turnSpeed = 0.88;
const { width: W, depth: D, divider, turn } = room;

export function layout(route, opening) {
  if (
    !Object.prototype.hasOwnProperty.call(routes, route) ||
    !Number.isFinite(opening) ||
    opening < 0.5 ||
    opening > 1.6
  )
    throw Error("Invalid room configuration");
  const mirror = route === "right";
  const z = mirror ? D - 3.28 : 3.28;
  const goal = mirror ? D - 1.25 : 1.25;
  const objects = [];
  function add(kind, x, y, w, d) {
    objects.push({ kind, x, z: mirror ? D - y : y, w, d });
  }
  add("wall", -0.08, D / 2, 0.16, D);
  add("wall", W + 0.08, D / 2, 0.16, D);
  add("wall", W / 2, -0.08, W + 0.32, 0.16);
  add("wall", W / 2, D + 0.08, W + 0.32, 0.16);
  const upper = 3.28 - opening / 2;
  const lower = D - 3.28 - opening / 2;
  add("door", divider, upper / 2, 0.15, upper);
  add("door", divider, D - lower / 2, 0.15, lower);
  add("sofa", 1.43, 0.64, 2.13, 0.93);
  add("table", 1.42, 1.8, 1.26, 0.62);
  add("plant", 2.91, 0.5, 0.49, 0.49);

  add("plant", 7.1, 0.54, 0.53, 0.53);
  add("desk", 4.05, 1.1, 0.74, 1.8);
  add("shelf", 7.29, 2.91, 0.51, 2.1);
  if (route === "box") add("box", 4.71, 3.28, 0.56, 0.62);
  if (route === "steps") add("steps", 5.31, 3.28, 1.45, 1.7);
  return { z, goal, objects, mirror, opening };
}

// Continuous translation test. Intersect the intervals in which the moving
// footprint and a fixed box overlap on all four separating axes.
export function sweep(pose, chair, objects, heading, padding = skin) {
  const dx = Math.cos(heading),
    dz = Math.sin(heading);
  const c = Math.cos(pose.yaw),
    s = Math.sin(pose.yaw);
  const axes = [
    [1, 0],
    [0, 1],
    [c, s],
    [-s, c],
  ];
  let distance = Infinity,
    kind = null;
  for (const box of objects) {
    let enter = 0,
      exit = distance;
    for (const [u, v] of axes) {
      const extent =
        (Math.abs(u) * box.w +
          Math.abs(v) * box.d +
          Math.abs(c * u + s * v) * chair.length +
          Math.abs(c * v - s * u) * chair.width) /
          2 +
        padding;
      const offset = (box.x - pose.x) * u + (box.z - pose.z) * v;
      const rate = dx * u + dz * v;
      if (Math.abs(rate) < 1e-9) {
        if (Math.abs(offset) > extent + 1e-8) {
          exit = -1;
          break;
        }
      } else {
        const a = (offset - extent) / rate,
          b = (offset + extent) / rate;
        enter = Math.max(enter, Math.min(a, b));
        exit = Math.min(exit, Math.max(a, b));
      }
      if (enter > exit) break;
    }
    if (enter <= exit && enter < distance) {
      distance = enter;
      kind = box.kind;
    }
  }
  return { distance, kind };
}

export function readReplay(file) {
  if (
    !file ||
    file.format !== "wheelchair-camera-v1" ||
    !["tizi", "mici"].includes(file.device) ||
    !["narrow", "wide"].includes(file.camera) ||
    !Number.isSafeInteger(file.skippedIds) ||
    file.skippedIds < 0 ||
    !Array.isArray(file.ms) ||
    file.ms.length < 2 ||
    file.ms.length > 5000 ||
    file.ms[0] !== 0 ||
    file.ms.some((t, i) => !Number.isFinite(t) || t > 180000 || (i > 0 && t <= file.ms[i - 1]))
  )
    throw Error("Invalid camera timing file");
  return {
    format: file.format,
    device: file.device,
    camera: file.camera,
    ms: [...file.ms],
    skippedIds: file.skippedIds,
  };
}

export const gapLimit = 250; // Synthetic fault experiment, in milliseconds.
export class Practice {
  constructor(chair, route = "living", opening = 1.05, replay = null) {
    const { width, length } = chair;
    if (
      ![width, length].every(Number.isFinite) ||
      width < 0.4 ||
      width > 1.2 ||
      length < 0.6 ||
      length > 1.8
    )
      throw Error("Invalid chair dimensions");
    this.chair = { ...chair };
    this.route = route;
    this.map = layout(route, opening);
    this.replay = replay && readReplay(replay);
    this.reset();
  }
  reset() {
    this.pose = { x: 1.08, z: this.map.z, yaw: 0 };
    this.mode = "ready";
    this.cue = this.instruction();
    this.speed = this.spin = this.travel = this.elapsed = this.frame = 0;
    this.stage = 0;
    this.manual = false;
    this.lastDirection = 0;
  }
  get destination() {
    return { x: turn, z: this.map.goal };
  }
  get obstacle() {
    return sweep(
      this.pose,
      this.chair,
      this.map.objects,
      this.pose.yaw + (this.lastDirection < 0 ? Math.PI : 0),
    );
  }
  get tooWide() {
    return this.chair.width + 2 * skin >= this.map.opening - 1e-8;
  }
  get warning() {
    return ["wall", "box", "narrow", "steps", "ahead", "behind", "nearLeft", "nearRight"].includes(
      this.cue,
    );
  }
  get terminal() {
    return ["arrived", "stopped", "blocked", "lost"].includes(this.mode);
  }

  halt(mode, cue = mode) {
    this.speed = this.spin = 0;
    this.mode = mode;
    this.cue = cue;
  }
  play() {
    if (this.terminal || this.manual) this.reset();
    this.mode = "demo";
    this.cue = this.instruction();
  }
  pause() {
    if (["demo", "manual"].includes(this.mode)) this.halt("paused");
  }
  instruction() {
    const right = this.map.mirror;
    if (this.stage === 1) return right ? "right" : "left";
    if (this.stage === 2) return "straight";
    if (this.pose.x > turn - 1.39) return right ? "nextRight" : "nextLeft";
    if (
      !["steps", "box"].includes(this.route) &&
      this.pose.x + this.chair.length / 2 > divider - 0.56
    )
      return "straight";
    return this.route === "narrow" || this.tooWide ? "narrow" : "door";
  }
  // A frame interval is simulated time, independent of the host frame rate.
  advance(dt, direction = 0, steering = 0) {
    if (this.terminal) return;
    if (
      ![dt, direction, steering].every(Number.isFinite) ||
      dt < 0 ||
      Math.abs(direction) > 1 ||
      Math.abs(steering) > 1
    ) {
      this.halt("stopped");
      return;
    }
    if (direction || steering) {
      this.manual = true;
      this.mode = "manual";
    } else if (this.mode !== "demo") {
      if (this.mode === "manual") this.halt("idle", this.cue);
      return;
    }
    // Keep the swept angle below one degree and test the full envelope.
    while (dt > 1e-9 && !this.terminal) {
      const slice = Math.min(dt, 1 / 90);
      dt -= slice;
      this.elapsed += slice;
      if (this.replay) {
        const ms = this.replay.ms;
        // Check the interval before consuming a frame. A time step can straddle
        // both the timeout and the next frame, including an exact 250 ms gap.
        while (
          ms[this.frame + 1] <= this.elapsed * 1000 &&
          ms[this.frame + 1] - ms[this.frame] < gapLimit
        )
          this.frame++;
        if (this.elapsed * 1000 - ms[this.frame] >= gapLimit - 1e-8) {
          this.halt("lost");
          break;
        }
      }
      if (this.mode === "demo") this.follow(slice);
      else this.move(slice, direction, steering);
    }
  }
  follow(dt) {
    const sign = this.map.mirror ? 1 : -1;
    const p = this.pose;
    if (this.stage === 0 && turn - p.x < 1e-6) this.stage++;
    if (this.stage === 1 && Math.abs(p.yaw - (sign * Math.PI) / 2) < 1e-6) this.stage++;
    if (this.stage === 1) {
      this.move(dt, 0, sign, Math.abs((sign * Math.PI) / 2 - p.yaw));
    } else {
      const left = this.stage ? Math.abs(this.map.goal - p.z) : turn - p.x;
      if (left < 1e-6) this.halt("arrived");
      else this.move(dt, 1, 0, left);
    }
  }
  move(dt, direction, steering, limit = Infinity) {
    const p = this.pose;
    const demo = this.mode === "demo";
    this.lastDirection = direction;
    this.spin = this.speed = 0;
    if (steering) {
      const step = Math.sign(steering) * Math.min(limit, Math.abs(steering) * turnSpeed * dt);
      const rotated = { ...p, yaw: p.yaw + step };
      if (sweep(rotated, this.chair, this.map.objects, rotated.yaw).distance === 0) {
        this.halt("blocked", "pivot");
        return;
      }
      p.yaw = rotated.yaw;
      this.spin = step / dt;
    }
    this.cue = demo
      ? this.instruction()
      : steering
        ? steering < 0
          ? "left"
          : "right"
        : direction < 0
          ? "reverse"
          : "straight";
    if (!direction) return;
    const { distance, kind } = this.obstacle;
    const reverse = direction < 0;
    const tight = kind === "door" && this.tooWide;
    if (distance <= margin + 1e-7) {
      this.halt("blocked", kind === "steps" ? "edge" : tight ? "tooNarrow" : "blocked");
      return;
    }
    const slow = distance < 1.06 && distance - margin <= limit;
    // The shelf lies beyond the turn. Keep the reduced speed while announcing
    // the turn on approach. An overshoot or a closer obstruction takes priority.
    const onPath = Math.cos(p.yaw) > 0.97 && Math.abs(p.z - this.map.z) < 0.09;
    const atTurn =
      !demo &&
      !reverse &&
      !steering &&
      onPath &&
      kind === "shelf" &&
      p.x >= turn - 0.35 &&
      p.x <= turn + 0.15 &&
      distance > 0.6;
    if (slow && !atTurn) {
      this.cue =
        kind === "steps"
          ? "steps"
          : reverse
            ? "behind"
            : kind === "box"
              ? "box"
              : tight
                ? "narrow"
                : kind === "wall"
                  ? "wall"
                  : "ahead";
    } else if (!demo && !reverse && !steering) {
      const side = (offset) => sweep(p, this.chair, this.map.objects, p.yaw + offset).distance;
      if (side(-Math.PI / 2) < 0.1) this.cue = "nearLeft";
      else if (side(Math.PI / 2) < 0.1) this.cue = "nearRight";
      else if (onPath) {
        if (p.x < divider) this.cue = "door";
        else if (p.x >= turn - 0.22 && p.x <= turn + 0.15)
          this.cue = this.map.mirror ? "right" : "left";
        else if (p.x > turn - 1.39 && p.x < turn)
          this.cue = this.map.mirror ? "nextRight" : "nextLeft";
      }
    }
    const target = (reverse ? 0.3 : speed) * Math.abs(direction);
    const delta = Math.min(dt * (slow ? Math.min(0.27, target) : target), limit, distance - margin);
    const signed = reverse ? -delta : delta;
    this.speed = signed / dt;
    p.x += Math.cos(p.yaw) * signed;
    p.z += Math.sin(p.yaw) * signed;
    this.travel += signed;
    if (!demo && Math.hypot(p.x - turn, p.z - this.map.goal) < 0.18) this.halt("arrived");
  }
}
