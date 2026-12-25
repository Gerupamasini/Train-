// 路線専用の建造物（駅・高架橋・街並み）。Blender で作った GLB を、カメラに近いものだけ読んで置く。
import * as THREE from "three";
import { loadGLTF } from "./kit.js";

const dispose = (m) => {
  for (const v of Object.values(m)) if (v?.isTexture) v.dispose();
  m.dispose();
};

export class Scenery {
  /** items: [{model, key, x, y, z, yaw（向き。省略すると 0）, r（半径 m）, near（詳細版にする距離）, far（見せる距離）}]、url(model, key) → {full, lite} */
  constructor(scene, items, url) {
    this.root = new THREE.Group();
    this.root.name = "scenery";
    scene.add(this.root);
    this.items = items.map((q) => ({ ...q, url: url(q.model, q.key), lod: [null, null], state: [0, 0] }));
    this.mats = new Map(); // 名前が同じ材質は、どの GLB でも同じもの。1 つを使い回して、画像の重複をなくす
    this.pending = 0;
    this.scale = 1;
  }

  _load(q, k) {
    if (this.pending > 3) return;
    q.state[k] = 1;
    this.pending++;
    loadGLTF(k ? q.url.lite : q.url.full).then((g) => {
      const s = g.scene;
      s.position.set(q.x, q.y, q.z);
      s.rotation.y = q.yaw || 0;
      s.traverse((o) => {
        if (!o.isMesh) return;
        const id = `${k}/${o.material.name}`, old = this.mats.get(id);
        if (old && old !== o.material) {
          dispose(o.material);
          o.material = old;
        } else this.mats.set(id, o.material);
        o.castShadow = !k && !o.material.transparent;
        o.receiveShadow = true;
        if (o.material.map) o.material.map.anisotropy = 8;
      });
      s.updateMatrixWorld(true);
      s.traverse((o) => (o.matrixAutoUpdate = false));
      s.visible = false;
      this.root.add(s);
      q.lod[k] = s;
      q.state[k] = 2;
    }).catch((e) => {
      console.error(e);
      q.state[k] = 3;
    }).finally(() => this.pending--);
  }

  _drop(q, k) {
    q.lod[k].traverse((o) => {
      if (!o.isMesh) return;
      o.geometry.dispose();
    });
    q.lod[k].removeFromParent();
    q.lod[k] = null;
    q.state[k] = 0;
  }

  update(cam) {
    let wait = this.pending;
    for (const q of this.items) {
      const d = Math.max(0, Math.hypot(q.x - cam.x, q.y - cam.y, q.z - cam.z) - q.r) / this.scale;
      const want = d < q.near || !q.url.lite ? (d < q.far ? 0 : -1) : d < q.far ? 1 : -1;
      if (want >= 0 && !q.state[want]) {
        this._load(q, want);
        wait++;
      }
      const show = want < 0 ? -1 : q.lod[want] ? want : q.lod[1 - want] ? 1 - want : -1;
      for (const k of [0, 1]) {
        if (!q.lod[k]) continue;
        q.lod[k].visible = k === show;
        if (k !== show && d > (k ? q.far : q.near) * 1.5 + 400) this._drop(q, k);
      }
    }
    return wait;
  }
}
