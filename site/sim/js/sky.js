// 空と太陽。HDRI は紹介ページと同じもの（Poly Haven, CC0）を使う。
import * as THREE from "three";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";

export async function loadSky(renderer, scene, url) {
  const tex = await new HDRLoader().setDataType(THREE.FloatType).loadAsync(url);
  const { data, width: W, height: H } = tex.image;
  // 太陽: いちばん明るい画素の重心
  let best = 0;
  for (let i = 0; i < data.length; i += 4) best = Math.max(best, data[i + 1]);
  const sun = new THREE.Vector3(), v = new THREE.Vector3();
  const dir = (x, y) => {
    // three.js の正距円筒の並び: u = atan2(z, x)/2π + 0.5
    const th = ((x + 0.5) / W - 0.5) * Math.PI * 2, ph = (0.5 - (y + 0.5) / H) * Math.PI;
    return v.set(Math.cos(th) * Math.cos(ph), Math.sin(ph), Math.sin(th) * Math.cos(ph));
  };
  const horizon = [0, 0, 0];
  let hn = 0;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      if (data[i + 1] > best * 0.4) sun.addScaledVector(dir(x, y), data[i + 1]);
      if (y > H * 0.465 && y < H * 0.49) {
        for (let c = 0; c < 3; c++) horizon[c] += Math.min(data[i + c], 4);
        hn++;
      }
      // 太陽は平行光で当てるので、環境光からは抜いておく（二重に明るくなるのを防ぐ）
      const m = Math.max(data[i], data[i + 1], data[i + 2]);
      if (m > 6) for (let c = 0; c < 3; c++) data[i + c] *= 6 / m;
    }
  }
  sun.normalize();
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.needsUpdate = true;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromEquirectangular(tex).texture;
  scene.background = tex;
  pmrem.dispose();
  const haze = new THREE.Color(horizon[0] / hn, horizon[1] / hn, horizon[2] / hn);
  return { sun, haze };
}

/** 平行光と影。注目点のまわりだけに影を落とす */
export class Sun {
  constructor(scene, dir, size = 2048) {
    this.dir = dir.clone();
    const l = (this.light = new THREE.DirectionalLight(0xfff0d8, 4.6));
    l.castShadow = true;
    l.shadow.mapSize.set(size, size);
    l.shadow.bias = -0.0002;
    l.shadow.normalBias = 0.035;
    scene.add(l, l.target);
    this.half = 0;
    // 光から見た座標軸
    this.r = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 1, 0), dir).normalize();
    this.u = new THREE.Vector3().crossVectors(dir, this.r).normalize();
  }

  follow(p, half) {
    const l = this.light, c = l.shadow.camera;
    if (Math.abs(half - this.half) > this.half * 0.12) {
      this.half = half;
      c.left = c.bottom = -half;
      c.right = c.top = half;
      c.near = 1;
      c.far = 900;
      c.updateProjectionMatrix();
    }
    // 影の画素の大きさに合わせて動かし、ちらつきを防ぐ
    const q = (2 * this.half) / l.shadow.mapSize.x;
    const a = p.dot(this.r), b = p.dot(this.u);
    const t = l.target.position.copy(p).addScaledVector(this.r, Math.round(a / q) * q - a).addScaledVector(this.u, Math.round(b / q) * q - b);
    l.position.copy(t).addScaledVector(this.dir, 450);
    l.target.updateMatrixWorld();
  }
}
