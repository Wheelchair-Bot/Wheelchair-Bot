import * as T from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { room } from "./engine.js";

const { width: W, depth: D, divider, turn } = room;
const tau = Math.PI * 2;
const oak = 0xc48756,
  birch = 0xe6b483,
  cream = 0xfff5de;
const ink = 0x122139,
  blue = 0x1052fb,
  orange = 0xff6523,
  teal = 0x1d7671;

function group(root, x = 0, y = 0, z = 0) {
  const g = new T.Group();
  root.add(g);
  g.position.set(x, y, z);
  return g;
}
function part(root, geometry, color, x, y, z) {
  const o = new T.Mesh(geometry, new T.MeshLambertMaterial({ color }));
  o.position.set(x, y, z);
  root.add(o);
  return o;
}
function box(g, c, x, y, z, w, h, d, r = 0) {
  const geo = r ? new RoundedBoxGeometry(w, h, d, 2, r) : new T.BoxGeometry(w, h, d);
  return part(g, geo, c, x, y, z);
}
function drum(g, c, x, y, z, r, h, top = r) {
  return part(g, new T.CylinderGeometry(top, r, h, 28), c, x, y, z);
}
function rod(g, c, a, b, r = 0.014) {
  const start = new T.Vector3(...a),
    end = new T.Vector3(...b);
  const mid = start.clone().lerp(end, 0.5);
  const o = drum(g, c, mid.x, mid.y, mid.z, r, start.distanceTo(end));
  o.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), end.sub(start).normalize());
  return o;
}
function ring(g, c, x, y, z, r, thickness) {
  return part(g, new T.TorusGeometry(r, thickness, 8, 40), c, x, y, z);
}

// Collapse opaque, static components to one vertex-coloured draw per assembly.
function bake(g) {
  const pieces = [];
  g.updateWorldMatrix(true, true);
  const inverse = g.matrixWorld.clone().invert();
  g.traverse((o) => {
    if (!o.isMesh) return;
    const geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry;
    geo.applyMatrix4(new T.Matrix4().multiplyMatrices(inverse, o.matrixWorld));
    geo.deleteAttribute("uv");
    const colors = new Float32Array(geo.attributes.position.count * 3);
    for (let i = 0; i < colors.length; i += 3) o.material.color.toArray(colors, i);
    geo.setAttribute("color", new T.BufferAttribute(colors, 3));
    pieces.push(geo);
    o.material.dispose();
  });
  g.clear();
  const mesh = new T.Mesh(
    mergeGeometries(pieces),
    new T.MeshLambertMaterial({ vertexColors: true }),
  );
  mesh.castShadow = mesh.receiveShadow = true;
  g.add(mesh);
  for (const geo of pieces) geo.dispose();
}

function shade(g, x, y, z, w, d, opacity = 0.36) {
  const size = 64,
    data = new Uint8Array(size * size * 4);
  for (let i = 0; i < size * size; i++) {
    const ax = ((i % size) - 31.5) / 32,
      az = (Math.floor(i / size) - 31.5) / 32;
    data.set([255, 255, 255, Math.round(255 * Math.max(0, 1 - ax ** 4 - az ** 4) ** 3)], i * 4);
  }
  const map = new T.DataTexture(data, size, size);
  map.needsUpdate = true;
  map.magFilter = T.LinearFilter;
  const p = new T.Mesh(
    new T.PlaneGeometry(w, d),
    new T.MeshBasicMaterial({
      color: 0x352b32,
      transparent: true,
      map,
      opacity,
      depthWrite: false,
    }),
  );
  p.rotation.x = -Math.PI / 2;
  p.position.set(x, y, z);
  g.add(p);
  return p;
}

function plant(g) {
  drum(g, 0xc7653d, 0, 0.2, 0, 0.155, 0.4, 0.213);
  drum(g, 0xf09360, 0, 0.37, 0, 0.225, 0.084);
  drum(g, 0x5d4639, 0, 0.415, 0, 0.193, 0.012);
  for (let i = 0; i < 15; i++) {
    const a = i * 2.4,
      h = 0.97 - i * 0.032,
      d = 0.22 + 0.013 * i;
    const dx = Math.cos(a) * d,
      dz = Math.sin(a) * d;
    rod(g, 0x41613c, [0, 0.37, 0], [dx, h, dz], 0.008);
    const leaf = part(
      g,
      new T.SphereGeometry(1, 10, 8),
      [0x458c56, 0x1e6349, 0x87b74c, 0x2c8059][i % 4],
      dx,
      h + 0.09,
      dz,
    );
    leaf.scale.set(0.112, 0.22, 0.036);
    leaf.rotation.order = "YXZ";
    leaf.rotation.y = Math.PI / 2 - a;
    leaf.rotation.x = 0.7 + i / 25;
  }
}
function sofa(g) {
  for (const s of [-1, 1]) {
    for (const t of [-1, 1]) drum(g, oak, s * 0.92, 0.11, t * 0.34, 0.045, 0.22);
    box(g, 0x29736c, s * 0.96, 0.425, 0, 0.22, 0.55, 0.92, 0.085);
    box(g, 0x51a69e, s * 0.424, 0.41, 0.07, 0.84, 0.23, 0.73, 0.077);
    box(g, 0x3c958b, s * 0.42, 0.653, -0.24, 0.83, 0.52, 0.245, 0.09).rotation.x = -0.13;
    const pillow = box(
      g,
      s > 0 ? 0xe4aa43 : cream,
      s * 0.637,
      0.694,
      -0.012,
      0.4,
      0.4,
      0.19,
      0.075,
    );
    pillow.rotation.set(-0.26, s * 0.44, -s * 0.13);
  }
  box(g, teal, 0, 0.225, 0, 2, 0.19, 0.89, 0.08);
  box(g, teal, 0, 0.557, -0.36, 2, 0.68, 0.2, 0.055);
}
function books(g, x, y, z) {
  for (const [i, c] of [ink, 0xd46847, cream].entries()) {
    box(g, c, x, y + 0.03 + i * 0.06, z, 0.315, 0.058, 0.22, 0.009).rotation.y = 0.18 * i;
  }
}
function table(g) {
  for (const s of [-1, 1])
    for (const t of [-1, 1]) {
      rod(g, oak, [s * 0.54, 0, t * 0.22], [s * 0.42, 0.36, t * 0.16], 0.036);
    }
  box(g, birch, 0, 0.38, 0, 1.26, 0.095, 0.62, 0.044);
  books(g, -0.25, 0.432, -0.02);
  drum(g, cream, 0.32, 0.5, -0.02, 0.078, 0.146);
  drum(g, 0x6c3d22, 0.32, 0.575, -0.02, 0.06, 0.004);
  ring(g, cream, 0.4, 0.51, -0.02, 0.047, 0.013);
}
function desk(g) {
  for (const s of [-1, 1])
    for (const t of [-1, 1]) {
      box(g, oak, s * 0.26, 0.36, t * 0.82, 0.085, 0.72, 0.08);
    }
  box(g, birch, 0, 0.75, 0, 0.74, 0.08, 1.8, 0.018);
  books(g, 0, 0.795, 0.61);
  box(g, ink, -0.16, 1.09, 0, 0.046, 0.39, 0.72, 0.018);
  box(g, 0x598ab8, -0.132, 1.09, 0, 0.016, 0.335, 0.68);
  box(g, ink, -0.16, 0.862, 0, 0.08, 0.16, 0.066);
  box(g, ink, 0.14, 0.812, 0, 0.17, 0.038, 0.49, 0.009);
  drum(g, 0x285565, 0, 0.84, -0.63, 0.125, 0.095);
  rod(g, 0x385261, [0, 0.82, -0.63], [0, 1.36, -0.63], 0.019);
  drum(g, 0xf6ad3e, 0, 1.328, -0.63, 0.18, 0.26, 0.095);
}
function shelf(g) {
  box(g, oak, 0, 0.4, 0, 0.49, 0.76, 2.07, 0.026);
  for (let n = -1; n <= 1; n++) {
    box(g, birch, -0.248, 0.416, n * 0.69, 0.04, 0.685, 0.67, 0.013);
    box(g, ink, -0.28, 0.61, n * 0.69, 0.04, 0.027, 0.18);
  }
  box(g, 0xeabe8f, 0, 0.82, 0, 0.535, 0.08, 2.12, 0.021);
  books(g, 0, 0.866, 0.51);
  drum(g, 0x106c78, 0, 1.02, -0.56, 0.157, 0.32, 0.112);
  drum(g, 0x106c78, 0, 1.208, -0.56, 0.07, 0.12);
  drum(g, 0xf3e8dc, 0, 0.977, -0.24, 0.102, 0.23, 0.072);
}
function parcel(g) {
  box(g, 0xec8335, 0, 0.31, 0, 0.56, 0.62, 0.62, 0.014);
  box(g, 0xffbf69, 0, 0.31, 0, 0.102, 0.628, 0.626);
  box(g, cream, 0.145, 0.625, 0.094, 0.15, 0.012, 0.22);
  for (let i = 0; i < 6; i++) box(g, ink, 0.12, 0.633, 0.05 + i * 0.016, 0.068, 0.006, 0.008);
  for (const s of [-1, 1]) {
    box(g, 0x70391e, -0.283, 0.3, s * 0.135, 0.01, 0.18, 0.04);
    part(g, new T.ConeGeometry(0.065, 0.105, 4), 0x70391e, -0.285, 0.425, s * 0.135);
  }
}
function steps(g) {
  for (let i = 0; i < 5; i++) {
    box(g, 0x56667a, -0.58 + i * 0.29, 0.051 - i * 0.135, 0, 0.29, 0.1, 1.7);
    box(g, 0xffaa23, -0.71 + i * 0.29, 0.105 - i * 0.135, 0, 0.055, 0.01, 1.7);
  }
  for (const s of [-1, 1]) {
    for (const x of [-0.62, 0.62])
      rod(g, ink, [x, -0.55, s * 0.85], [x, 0.71 - x * 0.46, s * 0.85], 0.026);
    rod(g, oak, [-0.7, 1.04, s * 0.85], [0.7, 0.393, s * 0.85], 0.05);
  }
}
function apartment(root, sim) {
  const g = group(root);
  // Individual pale oak planks. Leave an opening in the floor at the stairs.
  for (let i = 0; i < 24; i++) {
    const z = 0.1 + i * 0.2;
    for (let j = -1; j < 4; j++) {
      const x0 = j * 2.5 + ((i * 0.83) % 2.5);
      const sections =
        sim.route === "steps" && z > 2.4 && z < 4.2
          ? [
              [0, 4.585],
              [6.035, W],
            ]
          : [[0, W]];
      for (const [l, r] of sections) {
        const low = Math.max(l, x0),
          high = Math.min(r, x0 + 2.5);
        if (high <= low) continue;
        box(
          g,
          [0xf1d6b4, 0xf1d8bc, 0xedd0ae, 0xf5dbbc, 0xefd5b6][(i * 3 + j + 1) % 5],
          (low + high) / 2,
          -0.061,
          z,
          high - low - 0.004,
          0.122,
          0.197,
        );
      }
    }
  }
  box(g, 0x7992a6, W / 2, -0.208, D / 2, W + 0.3, 0.19, D + 0.3, 0.05);
  const mz = (z) => (sim.map.mirror ? D - z : z);
  box(g, 0xabc5c3, 1.47, 0.012, mz(1.56), 2.49, 0.024, 1.79, 0.012);
  box(g, 0xe4eee1, 1.47, 0.027, mz(1.56), 2.32, 0.012, 1.64);
  box(g, 0xa6c9c9, 1.47, 0.036, mz(1.56), 2.23, 0.009, 1.54);
  for (let j = 0; j < 11; j++) {
    box(g, 0xcfe0d9, 0.52 + j * 0.19, 0.042, mz(1.56), 0.035, 0.004, 1.53);
  }
  for (const o of sim.map.objects) {
    const { kind, x, z, w, d } = o;
    if (kind === "wall" || kind === "door") {
      const h = kind === "door" ? 0.76 : z < 0 ? 1.47 : x > W ? 0.96 : 0.15;
      box(g, kind === "door" ? 0xb7c7ce : 0xd2dfe1, x, h / 2, z, w, h, d);
      box(g, 0xf9fffc, x, h + 0.019, z, w + 0.009, 0.038, d + 0.009, 0.009);
      if (kind === "door") {
        const edge = z > sim.map.z ? z - d / 2 : z + d / 2;
        box(g, 0x41738b, x, h / 2, edge, 0.181, h + 0.02, 0.048, 0.008);
        box(g, blue, x, 0.028, edge, 0.32, 0.036, 0.055);
      }
      continue;
    }
    const entity = group(g, x, kind === "table" ? 0.044 : 0, z);
    if (kind === "sofa" && sim.map.mirror) entity.rotation.y = Math.PI;
    ({ sofa, table, plant, desk, shelf, box: parcel, steps })[kind](entity);
    if (kind !== "steps")
      shade(
        root,
        x,
        kind === "table" || kind === "sofa" ? 0.048 : 0.012,
        z,
        w * 1.57,
        d * 1.6,
        0.24,
      );
  }
  // Sunlit window and a framed, geometric print.
  box(g, 0xffffff, 5.178, 0.949, 0.036, 2.25, 0.92, 0.08);
  box(g, 0x91c9e5, 5.178, 0.955, 0.09, 2.09, 0.777, 0.03);
  box(g, cream, 5.178, 0.95, 0.12, 0.07, 0.86, 0.035);
  box(g, cream, 5.178, 0.96, 0.12, 2.13, 0.045, 0.036);
  box(g, birch, 5.178, 0.49, 0.11, 2.36, 0.07, 0.24);
  box(g, oak, 1.433, 1.14, 0.012, 1.18, 0.59, 0.047);
  box(g, cream, 1.433, 1.14, 0.045, 1.11, 0.536, 0.023);
  drum(g, 0xe5743c, 1.63, 1.199, 0.066, 0.146, 0.008).rotation.x = Math.PI / 2;
  box(g, teal, 1.321, 1.044, 0.078, 0.74, 0.146, 0.014);
  bake(g);
  shade(root, W / 2, -0.32, D / 2 + 0.1, 12.3, 7.9, 0.18);
}

export function makeChair(root, spec) {
  const frame = group(root),
    fixed = group(frame);
  const tire = 0x101824,
    trim = 0x303f55,
    metal = 0xaab5bf,
    accent = spec.id === "pw_999ul" ? 0xd76319 : 0x1053d9;
  const wheels = [];
  // Chair faces +X. Wheel axles run across Z.
  function wheel(x, z, r, w, side) {
    const hub = group(frame, x, r, z);
    const spindle = (c, depth, radius, width) => {
      const o = drum(hub, c, 0, 0, side * depth, radius, width);
      o.rotation.x = Math.PI / 2;
    };
    spindle(tire, 0, r, w);
    spindle(trim, w / 2, r * 0.77, 0.008);
    ring(hub, metal, 0, 0, side * (w / 2 + 0.006), r * 0.688, r * 0.031);
    for (let j = 0; j < 6; j++) {
      const a = (j * tau) / 6;
      box(
        hub,
        metal,
        r * 0.37 * Math.cos(a),
        r * 0.37 * Math.sin(a),
        side * (w / 2 + 0.008),
        r * 0.58,
        r * 0.088,
        0.009,
      ).rotation.z = a;
    }
    spindle(ink, w / 2 + 0.014, r * 0.31, 0.018);
    spindle(accent, w / 2 + 0.026, r * 0.19, 0.01);
    bake(hub);
    wheels.push({ hub, r, side });
  }
  for (const s of [-1, 1]) {
    const rear = spec.wheel ? spec.wheel / 2 : 0.16;
    wheel(-0.277, 0.241 * s, rear, 0.075, s);
    wheel(0.183, 0.236 * s, 0.091, 0.048, s);
    const z = s * 0.213;
    for (const [a, b] of [
      [
        [-0.28, rear, z],
        [0.206, 0.417, z],
      ],
      [
        [0.2, 0.2, z],
        [-0.365, 0.916, z],
      ],
      [
        [-0.28, 0.2, z],
        [0.196, 0.205, z],
      ],
      [
        [0.18, 0.485, z],
        [0.322, 0.115, z],
      ],
      [
        [-0.29, 0.466, z],
        [0.194, 0.466, z],
      ],
      [
        [-0.31, 0.715, z],
        [0.143, 0.715, z],
      ],
      [
        [0.129, 0.708, z],
        [0.122, 0.456, z],
      ],
      [
        [0.182, 0.09, z],
        [0.21, 0.25, z],
      ],
    ])
      rod(fixed, accent, a, b, 0.019);
    rod(fixed, ink, [-0.366, 0.92, z], [-0.445, 0.918, z], 0.022);
    box(fixed, tire, -0.045, 0.73, s * 0.245, 0.45, 0.061, 0.079, 0.022);
    box(fixed, trim, -0.047, 0.56, s * 0.222, 0.352, 0.12, 0.022, 0.008);
    box(fixed, metal, -0.065, 0.302, s * 0.154, 0.391, 0.144, 0.083, 0.022);
    rod(fixed, tire, [-0.275, rear, z], [-0.275, rear, z * 0.6], 0.063);
    box(fixed, accent, 0.216, 0.246, z, 0.071, 0.071, 0.062, 0.01);
  }
  box(fixed, ink, -0.052, 0.472, 0, 0.484, 0.105, 0.447, 0.041);
  box(fixed, trim, -0.06, 0.531, 0, 0.446, 0.026, 0.406, 0.012);
  box(fixed, tire, -0.302, 0.719, 0, 0.087, 0.431, 0.423, 0.033).rotation.z = 0.158;
  box(fixed, trim, -0.251, 0.747, 0, 0.043, 0.316, 0.373, 0.019).rotation.z = 0.158;
  box(fixed, accent, -0.361, 0.819, 0, 0.023, 0.035, 0.391).rotation.z = 0.158;
  box(fixed, tire, 0.366, 0.099, 0, 0.223, 0.035, 0.431, 0.013);
  for (let j = -3; j <= 3; j++) box(fixed, trim, 0.366, 0.12, j * 0.052, 0.183, 0.01, 0.017);
  box(fixed, tire, 0.212, 0.731, 0.24, 0.16, 0.062, 0.1, 0.021);
  drum(fixed, ink, 0.24, 0.792, 0.24, 0.014, 0.082);
  drum(fixed, trim, 0.24, 0.835, 0.24, 0.027, 0.025, 0.022);
  drum(fixed, 0x55f9cb, 0.167, 0.764, 0.24, 0.011, 0.005);
  rod(fixed, metal, [-0.295, 0.36, -0.22], [-0.295, 0.36, 0.22], 0.019);
  bake(fixed);
  shade(frame, 0, 0.013, 0, 1.17, 0.83, 0.53);
  frame.scale.set(spec.length / 0.965, 1, spec.width / 0.61);
  return { frame, wheels };
}

function routeEnd(sim) {
  const hazard = sim.route === "steps" || sim.route === "box" || sim.tooWide;
  const end = sim.tooWide
    ? divider - 0.28
    : sim.route === "box"
      ? 4.25
      : sim.route === "steps"
        ? 4.4
        : turn;
  return { hazard, end };
}

function path(root, sim) {
  const g = group(root),
    z = sim.map.z,
    goal = sim.map.goal;
  const { hazard, end } = routeEnd(sim);
  const dash = (x, y, vertical) =>
    box(g, blue, x, 0.027, y, vertical ? 0.063 : 0.16, 0.018, vertical ? 0.16 : 0.063, 0.008);
  for (let x = 1.08; x < end - 0.1; x += 0.278) dash(x, z, false);
  if (!hazard) {
    const sign = sim.map.mirror ? 1 : -1;
    for (let y = 0.23; y < Math.abs(goal - z) - 0.2; y += 0.278) dash(turn, z + y * sign, true);
    drum(g, blue, turn, 0.026, z, 0.09, 0.023);
    drum(g, 0xf9fffe, turn, 0.048, z, 0.045, 0.019);
    for (const x of [2.78, 4.69])
      for (const s of [-1, 1]) {
        rod(g, blue, [x - 0.13, 0.049, z + s * 0.12], [x, 0.049, z], 0.029);
      }
  }
  bake(g);
  const marker = group(root, hazard ? end : turn, 0, hazard ? z : goal);
  const color = hazard ? orange : 0x00845c;
  ring(marker, color, 0, 0.035, 0, 0.245, 0.027).rotation.x = Math.PI / 2;
  drum(marker, color, 0, 0.04, 0, 0.133, 0.03);
  const pin = group(marker);
  const dot = part(pin, new T.SphereGeometry(0.209, 32, 16), color, 0, 0.6, 0);
  dot.scale.y = 1.04;
  part(pin, new T.ConeGeometry(0.173, 0.34, 32), color, 0, 0.335, 0).rotation.x = Math.PI;
  part(pin, new T.SphereGeometry(0.09, 18, 12), 0xffffff, -0.052, 0.72, 0.107);
  return pin;
}

export function makeWorld(canvas) {
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: true,
  });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-5, 5, 4, -4, 0.1, 80);
  scene.add(new T.HemisphereLight(0xfffbfa, 0xd9e2ff, 1.94));
  const sun = new T.DirectionalLight(0xfff1db, 2.08);
  sun.position.set(0, 8, 0);
  sun.target.position.set(W / 2, 0, D / 2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 0.2, far: 22 });
  sun.shadow.normalBias = 0.012;
  sun.shadow.bias = -0.0007;
  sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  const fill = new T.DirectionalLight(0xe8f5ff, 0.63);
  fill.position.set(5, 3, 6);
  scene.add(fill);
  let content,
    chair,
    fan,
    pin,
    aspect = 1;
  function load(sim) {
    if (content) {
      scene.remove(content);
      content.traverse((o) => {
        if (!o.isMesh) return;
        o.geometry.dispose();
        o.material.map?.dispose();
        o.material.dispose();
      });
    }
    content = group(scene);
    apartment(content, sim);
    pin = path(content, sim);
    chair = makeChair(content, sim.chair);
    fan = new T.Mesh(
      new T.CircleGeometry(1, 30, -0.48, 0.96),
      new T.MeshBasicMaterial({
        color: blue,
        transparent: true,
        opacity: 0.21,
        depthWrite: false,
        side: T.DoubleSide,
      }),
    );
    fan.rotation.x = -Math.PI / 2;
    content.add(fan);
  }
  function resize(w, h, dpr = 1) {
    aspect = w / h;
    renderer.setPixelRatio(dpr);
    renderer.setSize(w, h, false);
  }
  function draw(sim, view = "room", shot = null) {
    const { x, z, yaw } = sim.pose;
    chair.frame.position.set(x, 0, z);
    chair.frame.rotation.y = -yaw;
    for (const wheel of chair.wheels) {
      wheel.hub.rotation.z = -(sim.travel - yaw * 0.24 * wheel.side) / wheel.r;
    }
    const danger = sim.mode === "blocked" || sim.mode === "lost";
    const dir = yaw + (sim.lastDirection < 0 ? Math.PI : 0);
    fan.material.color.set(danger ? 0xd40015 : sim.warning ? orange : blue);
    fan.rotation.set(-Math.PI / 2, -dir, 0, "YXZ");
    fan.position.set(x, 0.052, z);
    fan.scale.setScalar(sim.chair.length / 2 + Math.min(1.04, sim.obstacle.distance));
    fan.visible = !["lost", "stopped", "arrived"].includes(sim.mode);
    pin.position.y = 0.038 * Math.sin(sim.elapsed * 3);
    let target = [W / 2, 0.53, D / 2],
      elevation = 0.73,
      angle = -0.195,
      span = Math.max(6.53, 9.17 / aspect);
    if (view === "plan") {
      elevation = Math.PI / 2 - 0.001;
      angle = 0;
      span = Math.max(6.73, 8.65 / aspect);
      target[1] = 0;
    } else if (view === "follow") {
      angle = -0.24;
      target = [x + Math.cos(yaw) * 0.58, 0.45, z + Math.sin(yaw) * 0.58];
      span = Math.max(3.3, 4.65 / aspect);
      elevation = 0.675;
    }
    if (shot) ({ target, angle, elevation, span } = shot);
    const [tx, ty, tz] = target;
    camera.position.set(
      tx + 18 * Math.sin(angle) * Math.cos(elevation),
      ty + 18 * Math.sin(elevation),
      tz + 18 * Math.cos(angle) * Math.cos(elevation),
    );
    camera.lookAt(tx, ty, tz);
    camera.top = span / 2;
    camera.bottom = -span / 2;
    camera.right = (span * aspect) / 2;
    camera.left = -camera.right;
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
  }
  return { load, draw, resize };
}

// Keep a fully functional plan on devices where WebGL2 is disabled.
export function makePlan(canvas) {
  const ctx = canvas.getContext("2d");
  return {
    load() {},
    resize(w, h, dpr = 1) {
      canvas.width = w * dpr;
      canvas.height = h * dpr;
    },
    draw(sim) {
      const scale = Math.min(canvas.width / (W + 0.95), canvas.height / (D + 1.04));
      ctx.resetTransform();
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.translate((canvas.width - scale * W) / 2, (canvas.height - scale * D) / 2);
      ctx.scale(scale, scale);
      const rect = (c, x, z, w, d) => {
        ctx.fillStyle = c;
        ctx.fillRect(x - w / 2, z - d / 2, w, d);
      };
      rect("#fff3df", W / 2, D / 2, W, D);
      for (const { kind, x, z, w, d } of sim.map.objects) {
        rect(
          {
            box: "#f97422",
            steps: "#eb6115",
            sofa: "#368b7f",
            table: "#c38152",
            plant: "#397956",
            desk: "#c38152",
            shelf: "#c38152",
          }[kind] || "#44536b",
          x,
          z,
          w,
          d,
        );
      }
      const { hazard, end } = routeEnd(sim);
      ctx.beginPath();
      ctx.moveTo(1.08, sim.map.z);
      ctx.lineTo(end, sim.map.z);
      if (!hazard) ctx.lineTo(turn, sim.map.goal);
      ctx.strokeStyle = "#114be4";
      ctx.lineWidth = 0.046;
      ctx.setLineDash([0.15, 0.15]);
      ctx.stroke();
      rect(hazard ? "#b54a00" : "#078461", end, hazard ? sim.map.z : sim.map.goal, 0.38, 0.38);
      ctx.translate(sim.pose.x, sim.pose.z);
      ctx.rotate(sim.pose.yaw);
      rect("#141f3a", 0, 0, sim.chair.length, sim.chair.width);
      rect("#ffffff", 0, 0, 0.35, 0.085);
      rect("#ffffff", 0.17, 0, 0.08, 0.21);
    },
  };
}
