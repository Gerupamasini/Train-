// カメラ: 運転台・追跡・沿線・客室・自由
import * as THREE from "three";
import { MapControls } from "three/addons/controls/MapControls.js";
import { clamp } from "./curve.js";
import { inTunnel, structureAt } from "./ground.js";

export const MODES = { cab: "運転台", chase: "追跡", side: "沿線", seat: "客室", free: "自由" };

const F = {}, V = new THREE.Vector3(), W = new THREE.Vector3(), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(0, 0, 0, "YXZ");

export class Cameras {
  constructor(world, el) {
    this.world = world;
    this.el = el;
    this.cam = world.camera;
    this.mode = "chase";
    this.look = { cab: [0, -0.02], seat: [-Math.PI / 2, -0.03], chase: [2.55, 0.2] }; // 向き・上下
    this.dist = 38;
    this.fov = { cab: 58, seat: 62, chase: 50, side: 32, free: 50 };
    this.spot = null;
    this.focus = new THREE.Vector3();
    this.shadow = 90;
    this.speed = 0;
    this.prev = new THREE.Vector3();
    this.map = new MapControls(this.cam, el);
    this.map.enableDamping = true;
    this.map.dampingFactor = 0.12;
    this.map.maxPolarAngle = 1.5;
    this.map.minDistance = 4;
    this.map.maxDistance = 4500;
    this.map.enabled = false;
    this.pointers = new Map();
    el.addEventListener("pointerdown", (e) => {
      this.pointers.set(e.pointerId, [e.clientX, e.clientY]);
      if (!this.map.enabled) el.setPointerCapture(e.pointerId);
    });
    const up = (e) => this.pointers.delete(e.pointerId);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
    el.addEventListener("pointermove", (e) => {
      const p = this.pointers.get(e.pointerId);
      if (!p || this.map.enabled) return;
      const dx = e.clientX - p[0], dy = e.clientY - p[1];
      if (this.pointers.size === 2) {
        const o = [...this.pointers.entries()].find(([k]) => k !== e.pointerId)[1];
        const a = Math.hypot(p[0] - o[0], p[1] - o[1]), b = Math.hypot(e.clientX - o[0], e.clientY - o[1]);
        this.zoom(a / Math.max(b, 1));
      } else {
        const l = this.look[this.mode];
        if (l) {
          const k = this.mode === "chase" ? 0.006 : -0.0034;
          l[0] += dx * k;
          l[1] = clamp(l[1] + dy * Math.abs(k), this.mode === "chase" ? -0.05 : -1.1, this.mode === "chase" ? 1.45 : 1.0);
        }
      }
      p[0] = e.clientX;
      p[1] = e.clientY;
    });
    el.addEventListener("wheel", (e) => {
      if (this.map.enabled) return;
      e.preventDefault();
      this.zoom(Math.exp(clamp(e.deltaY, -120, 120) * 0.0012));
    }, { passive: false });
  }

  zoom(k) {
    if (this.mode === "chase") this.dist = clamp(this.dist * k, 7, 900);
    else this.fov[this.mode] = clamp(this.fov[this.mode] * k, 12, 85);
  }

  set(mode, train) {
    const was = this.mode;
    this.mode = mode;
    this.spot = null;
    const free = mode === "free";
    this.map.enabled = free;
    if (free && was !== "free") {
      // いまの見え方を引き継ぐ
      const p = train ? this._lead(train, V) : this.focus;
      this.map.target.copy(p);
      if (was === "cab" || was === "seat") this.cam.position.copy(p).add(W.set(-40, 45, 60));
      this.map.update();
    }
  }

  /** 地図のように見下ろす位置へ動かす */
  overview(p, height = 260) {
    this.map.target.set(p.x, p.y, p.z);
    this.cam.position.set(p.x - height * 0.25, p.y + height, p.z + height * 0.75);
    this.map.update();
  }

  _lead(t, out, back = 8) {
    t.route.frame(t.u + t.heading * (t.half - back), F);
    return out.set(F.x, F.y + 1.8, F.z);
  }

  update(t, dt) {
    const { cam, world } = this;
    let near = 0.3;
    world.inside = null;
    if (this.mode === "free" || !t) {
      this.map.enabled = true;
      this.map.update();
      const h = world.ground.height(cam.position.x, cam.position.z) + 1.2;
      if (cam.position.y < h) cam.position.y = h;
      this.focus.copy(this.map.target);
      const d = cam.position.distanceTo(this.focus);
      this.shadow = clamp(d * 0.9, 60, 420);
      near = clamp(d * 0.02, 0.2, 20);
      this._fov("free");
    } else if (this.mode === "cab" || this.mode === "seat") {
      const seat = this.mode === "seat", d = t.heading, def = t.def, n = t.cars.length;
      const first = d > 0 ? 0 : n - 1;
      const car = seat ? Math.min(n - 1, def.seatCar ?? Math.floor(n / 2)) : first;
      const c = t.cars[car];
      let eye = def.eye, yaw = 0;
      if (seat) {
        eye = def.seat;
        yaw = 0;
      } else if (c.sgn !== d) {
        // この端に運転台がない車両では、後ろ端から見る
        eye = def.eyeRear || def.eye;
        yaw = Math.PI;
      }
      world.inside = { train: t, car, seat };
      world.views.get(t).place(world.time);
      const m = world.views.get(t).matrixOf(car);
      cam.position.set(...eye).applyMatrix4(m);
      const l = this.look[this.mode];
      E.set(l[1], -(l[0] + yaw) - Math.PI / 2, 0);
      Q.setFromEuler(E);
      cam.quaternion.setFromRotationMatrix(M.extractRotation(m)).multiply(Q);
      this.focus.copy(cam.position).add(V.set(0, 0, -38).applyQuaternion(cam.quaternion));
      this.shadow = 75;
      near = 0.06;
      this._fov(this.mode);
    } else if (this.mode === "side") {
      this._side(t);
      this.focus.copy(this._lead(t, V, 20));
      this.shadow = clamp(cam.position.distanceTo(this.focus) * 0.7, 60, 140);
    } else {
      this._lead(t, this.focus, Math.min(t.half, 22));
      const [a, b] = this.look.chase;
      const th = F.th + (t.heading < 0 ? Math.PI : 0);
      // カメラの方位は列車の向きにゆっくり追従する
      this.th = this.th === undefined || this.last !== t ? th : this.th + Math.atan2(Math.sin(th - this.th), Math.cos(th - this.th)) * Math.min(1, dt * 1.6);
      const y = this.th + a, r = this.dist * Math.cos(b);
      let fore = Math.cos(a) * r, side = Math.sin(a) * r, up = this.dist * Math.sin(b);
      // 上屋のある駅では、屋根や壁の外に出ないよう、線路のすぐ上・列車のわきまで寄る（高く見下ろすときは、そのまま）
      const tube = this._tube(t, Math.abs(fore)), roof = up < 14 && !tube ? this._roof(t) : null;
      // トンネルでは、カメラも中に入る。複線は上下線のあいだの架線より上（すれ違う列車に当たらない）、単線は列車の先で待つ
      this.tube = tube?.wide ? (this.last === t && this.was === "chase" ? clamp((this.tube || 0) + dt, 0, 1) : 1) : clamp((this.tube || 0) - dt, 0, 1);
      if (tube) this.mid = tube.side;
      this.under = clamp((this.under || 0) + (roof ? 1 : -1) * dt * 0.8, 0, 1);
      if (roof) this.away = roof.side;
      if (this.tube) {
        const k = this.tube * this.tube * (3 - 2 * this.tube);
        side += (2.15 * this.mid - side) * k;
        up += (3.5 - up) * k;
        fore += (Math.sign(fore || -1) * clamp(Math.abs(fore), 14, 45) - fore) * k;
      } else if (this.under) {
        const k = this.under * this.under * (3 - 2 * this.under), s = 3.7 * this.away;
        side += (s - side) * k;
        up += (Math.min(up, 2.6) - up) * k;
        if (Math.abs(fore) < 6) fore += ((fore < 0 ? -6 : 6) - fore) * k;
      }
      cam.position.set(this.focus.x + Math.cos(this.th) * fore - Math.sin(this.th) * side, this.focus.y + up, this.focus.z + Math.sin(this.th) * fore + Math.cos(this.th) * side);
      if (tube && !tube.wide) {
        t.route.frame(t.u + t.heading * (t.half + clamp(this.dist * 0.6, 12, 40)), F);
        cam.position.set(F.x, F.y + 2.6, F.z);
      } else if (this.tube < 0.9) {
        const h = world.ground.height(cam.position.x, cam.position.z) + 0.9;
        if (cam.position.y < h) cam.position.y = h;
      }
      cam.lookAt(this.focus);
      this.shadow = clamp(this.dist * 1.3, 55, 260);
      this._fov("chase");
    }
    this.last = t;
    this.was = this.mode;
    if (cam.near !== near) {
      cam.near = near;
      cam.updateProjectionMatrix();
    }
    cam.updateMatrixWorld();
    this.speed = this.prev.distanceTo(cam.position) / Math.max(dt, 1e-3);
    this.prev.copy(cam.position);
  }

  /** 列車の中ほどが、モデルのある駅（own）のホームのあたりにいるか。ホームと反対の側（進む向きから見て +1 右 / -1 左）を返す */
  _roof(t) {
    const l = t.route.locate(t.u + t.heading * (t.half - Math.min(t.half, 22))), st = this.world.net.stationsOn(l.edge).find((q) => q.own && Math.abs(q.s - l.s) < q.len / 2 + 40);
    return st ? { side: -st.side * l.dir * t.heading } : null;
  }

  /** 追跡カメラがトンネルに入る所か。列車の少し先（速さの 1.4 秒分）から、back (m) 後ろのカメラの所までのどこかがトンネルなら {wide: 複線か, side: 相手の線路の側} */
  _tube(t, back) {
    const u = t.u + t.heading * (t.half - Math.min(t.half, 22));
    let out = null;
    for (const d of [t.v * 1.4, 0, -Math.min(back, 45)]) {
      if (!t.route.reach(u + t.heading * d)) continue;
      const l = t.route.locate(u + t.heading * d);
      if (!inTunnel(structureAt(l.edge, l.s).type)) continue;
      out = { wide: Boolean(l.edge.pair), side: (l.edge.pair || 0) * l.dir * t.heading };
      if (!out.wide) break;
    }
    t.route.trim(t.u - t.half, t.u + t.half);
    return out;
  }

  _fov(m) {
    if (this.cam.fov === this.fov[m]) return;
    this.cam.fov = this.fov[m];
    this.cam.updateProjectionMatrix();
  }

  /** 沿線: 列車の先の線路わきに立ち、通り過ぎたら次の場所へ移る */
  _side(t) {
    const { cam, world } = this;
    const lead = this._lead(t, V);
    if (!this.spot || lead.distanceTo(this.spot.p) > this.spot.far) {
      const ahead = clamp(60 + t.v * 5, 70, 420), d = t.heading;
      let best = null, tube = null;
      for (let i = 0; i < 24; i++) {
        const u = t.lead() + d * (ahead + i * 23);
        if (!t.route.reach(u)) break;
        t.route.frame(u, F);
        const loc = t.route.locate(u);
        if (inTunnel(structureAt(F.edge, loc.s).type)) {
          // 外へ出る所がないときは、トンネルの壁ぎわに立つ（複線では、相手の線路の向こう）
          const o = F.edge.pair ? F.edge.pair * loc.dir * 6.6 : 2.4;
          tube ||= { p: new THREE.Vector3(F.x - Math.sin(F.th) * o, F.y + 1.9, F.z + Math.cos(F.th) * o) };
          continue;
        }
        // 複線では、相手の線路がない側に立つ
        const side = F.edge.pair ? -F.edge.pair * loc.dir : i % 2 ? 1 : -1;
        const off = 9 + (i % 5) * 4.5;
        const x = F.x - Math.sin(F.th) * side * off, z = F.z + Math.cos(F.th) * side * off;
        const g = world.ground.height(x, z), y = Math.max(g + 1.7, Math.min(F.y + 2.4, g + 14));
        const score = Math.abs(y - F.y - 1.5) + (g > F.y + 3 ? 30 : 0);
        if (!best || score < best.score) best = { score, p: new THREE.Vector3(x, y, z) };
        if (score < 2) break;
      }
      t.route.trim(t.u - t.half, t.u + t.half);
      best ||= tube;
      if (!best) best = { p: lead.clone().add(W.set(12, 4, 12)) };
      this.spot = { p: best.p, far: Math.max(t.length + 120, ahead * 1.9 + 120) };
      if (lead.distanceTo(best.p) > this.spot.far) this.spot.far = lead.distanceTo(best.p) + 200;
    }
    cam.position.copy(this.spot.p);
    cam.lookAt(lead);
    // 遠いときは望遠に
    const d = lead.distanceTo(cam.position), f = clamp((2 * Math.atan(9 / Math.max(d, 1)) * 180) / Math.PI, 9, this.fov.side * 1.6);
    if (Math.abs(cam.fov - f) > 0.05) {
      cam.fov = f;
      cam.updateProjectionMatrix();
    }
  }
}
