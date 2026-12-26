// 選べる路線。架空の路線は default-line.js、実在の路線は routes/<id>/ のデータ（tools/ のスクリプトが作る）から開く。
import { Network } from "./network.js";
import { defaultLine } from "./default-line.js";
import { RealTerrain, gunzip } from "./terrain.js";
import { setTerrain } from "./ground.js";

export const ROUTES = {
  mizuno: { name: "瑞野盆地（架空）", store: "train-sim-v1" },
  joetsu: {
    name: "上越新幹線 越後湯沢〜浦佐・ガーラ湯沢", store: "train-sim-v1-joetsu", dir: "../routes/joetsu/",
    credit: "地形・写真: 国土地理院（基盤地図情報・地理院タイル）を加工、線路・建物: © OpenStreetMap contributors (ODbL)、土地利用: © ESA WorldCover 2021 (CC BY 4.0)",
  },
};
export const FIRST = "mizuno";

const get = async (url, type) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url} を読み込めません（${r.status}）`);
  return r[type]();
};

/** 路線を開く。{id, land: 地面と景色のデータ（架空の路線では null）, start(): {net, trains}} を返す */
export async function openRoute(id) {
  const R = ROUTES[id];
  if (!R.dir) {
    setTerrain(null);
    return { id, land: null, start: defaultLine };
  }
  const base = new URL(R.dir, import.meta.url).href;
  const [route, land, scenery, height, cover] = await Promise.all([
    get(`${base}route.json`, "json"), get(`${base}land.json`, "json"), get(`${base}scenery.json`, "json"),
    get(`${base}height.bin.gz`, "arrayBuffer").then(gunzip), get(`${base}cover.bin.gz`, "arrayBuffer").then(gunzip),
  ]);
  setTerrain(new RealTerrain(land.height, height, { ...land.cover, data: cover }));
  return { id, land: { photo: land.photo, base: `${base}photo/`, scenery }, start: () => ({ net: Network.fromJSON(route.net), trains: route.trains }) };
}
