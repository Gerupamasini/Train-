// シミュレーターのページ本体: 画面の部品と World / Cameras / Editor / Sound を結ぶ
import * as THREE from "three";
import { World } from "./world.js";
import { Cameras, MODES } from "./cameras.js";
import { Editor, escape } from "./editor.js";
import { Sound } from "./sound.js";
import { KINDS, Network } from "./network.js";
import { VEHICLES } from "./vehicles.js";
import { FIRST, ROUTES, openRoute } from "./routes.js";
import { clamp } from "./curve.js";
import { Atlas, Backdrop, MiniMap, callName } from "./map.js";

const $ = (id) => document.getElementById(id);
const PREFS = "train-sim-prefs";
const store = {
  get(k) {
    try {
      return JSON.parse(localStorage.getItem(k));
    } catch {
      return null;
    }
  },
  set(k, v) {
    try {
      localStorage.setItem(k, typeof v === "string" ? v : JSON.stringify(v));
    } catch { /* 保存できない環境では、保存なしで動かす */ }
  },
};

const canvas = $("view");
const prefs = { quality: matchMedia("(pointer: coarse)").matches ? "low" : "mid", volume: 0.7, guard: true, ...store.get(PREFS) };
const savePrefs = () => store.set(PREFS, prefs);
// 路線: URL の ?line= が優先。なければ前に開いていた路線
const asked = new URLSearchParams(location.search).get("line");
const LINE = ROUTES[asked] ? asked : ROUTES[prefs.line] ? prefs.line : FIRST;
const STORE = ROUTES[LINE].store;

let route, world, cams, editor, sound, mini, atlas, train = null, mode = "drive", dirty = false, settling = false;

// ---- 知らせ -----------------------------------------------------------------

let toastTimer;
function toast(text, kind = "") {
  const t = $("toast");
  t.textContent = text;
  t.className = kind;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 3200);
}

function label(html, x, y) {
  const l = $("label");
  l.hidden = !html;
  if (!html) return;
  l.innerHTML = html;
  const w = l.offsetWidth, h = l.offsetHeight;
  l.style.transform = `translate(${Math.min(x + 18, innerWidth - w - 8)}px, ${Math.min(y + 18, innerHeight - h - 8)}px)`;
}

// ---- 起動 -------------------------------------------------------------------

function fail(e) {
  console.error(e);
  $("loading").hidden = false;
  $("load-bar").hidden = true;
  $("load-text").textContent = e?.message?.includes("WebGL") ? "このブラウザでは 3D 表示（WebGL 2）が使えません。" : `読み込めませんでした。${e?.message || e}`;
}

async function boot() {
  world = new World(canvas);
  world.quality = prefs.quality;
  const res = await fetch("../models.json");
  if (!res.ok) throw new Error("models.json がありません（tools/build_site.py で組み立ててください）");
  const catalog = await res.json();
  $("load-text").textContent = `「${ROUTES[LINE].name}」を読み込んでいます`;
  route = await openRoute(LINE);
  await world.load(catalog, "../", (p) => ($("load-bar").value = p), route.land);
  prefs.line = LINE;
  savePrefs();
  world.onError = () => toast("車両のモデルを読み込めませんでした", "bad");
  sound = new Sound();
  sound.volume = prefs.volume;
  cams = new Cameras(world, canvas);
  editor = new Editor(world, cams, canvas, {
    message: toast, label, changed: () => ((dirty = true), refreshLists()), select: (t) => t && select(t),
    kind: (k) => {
      $("kind").value = k;
      kindNote();
    },
  });
  const back = new Backdrop(route.land?.map);
  mini = new MiniMap($("mini-view"), $("mini-strip"), $("mini-text"), back, prefs);
  atlas = new Atlas({ dialog: $("map"), canvas: $("map-view"), profile: $("map-profile"), tip: $("map-tip"), stops: $("map-stops"), trains: $("map-trains") }, back, {
    ride: (t) => {
      if (t === train) return atlas.close();
      atlas.close();
      go(t);
    },
    move,
  });
  setupPanels(catalog);
  const saved = store.get(STORE);
  let ok = false;
  if (saved) {
    try {
      restore(saved);
      ok = true;
    } catch (e) {
      console.warn(e);
      toast("保存された路線を読めなかったので、はじめの路線を開きました", "bad");
    }
  }
  if (!ok) first();
  setCam("chase");
  world.resize();
  await scene("景色を作っています");
  back.load(); // 地図の下地は、走り出してから読む
  requestAnimationFrame(loop);
}

const pause = (ms) => new Promise((r) => setTimeout(r, ms));

/** いまの視点のまわりの景色がそろうまで、走行を止めて待つ。通信が遅いときは、limit (ms) で切り上げて走りながら読む */
async function scene(text, limit = 25000) {
  settling = true;
  $("load-text").textContent = text;
  $("load-bar").removeAttribute("value");
  $("loading").hidden = false;
  try {
    const end = performance.now() + limit;
    for (let i = 0; performance.now() < end; i++) {
      cams.update(mode === "drive" ? train : null, 0.016);
      const more = world.prepare(cams.focus, cams.shadow, 0, 40);
      if (!more && i > 2) break;
      if (i % 2 === 0) await pause(world.loading ? 20 : 0);
    }
    const near = train ? [world.views.get(train)] : [...world.views.values()];
    await Promise.race([Promise.all(near.map((v) => v.ready.catch(() => {}))), pause(15000)]);
  } finally {
    settling = false;
    $("loading").hidden = true;
    $("loading").classList.add("over");
    canvas.focus({ preventScroll: true });
    last = performance.now();
  }
}

/** 列車 t に乗る。遠くの列車なら、そこの景色を読んでから見せる */
async function go(t) {
  const from = world.camera.position.clone();
  select(t);
  if (!train || mode !== "drive") return;
  if (cams.mode === "free") setCam("chase");
  cams.update(train, 0.016);
  if (from.distanceTo(world.camera.position) > 2500) await scene(`${callName(train)}の走っている所へ移っています`);
}

/** 乗っている列車を駅 q へ移す */
async function move(q) {
  if (!train) return;
  const r = world.moveTo(train, q.name, q);
  if (typeof r === "string") return note(r);
  atlas.close();
  dirty = true;
  if (mode === "build") setMode("drive");
  cams.last = null; // 向きをゆっくり追わず、すぐに合わせる
  cams.spot = null;
  if (cams.mode === "free") setCam("chase");
  await scene(`${q.name}へ移っています`);
  hud();
  const next = mini.course.ahead(train).stops.find((s) => !s.pass && s.d > 100);
  toast(`${q.name}の${r.turned ? "反対向きの" : ""}ホームに着きました${next ? `。次は ${next.name} です` : ""}`);
}

let noteTimer;
function note(text) {
  $("map-note").textContent = text;
  $("map-note").hidden = false;
  clearTimeout(noteTimer);
  noteTimer = setTimeout(() => ($("map-note").hidden = true), 3500);
}

function openMap() {
  if (settling) return;
  if (atlas.open) atlas.close();
  else atlas.show(world, train);
}

function showMini(on = !prefs.mini) {
  prefs.mini = on;
  $("mini").hidden = !on;
  $("mini-on").checked = on;
  savePrefs();
}

function first() {
  const { net, trains } = route.start();
  world.setNetwork(net);
  for (const t of trains) {
    const r = world.addTrain(t);
    if (typeof r === "string") console.warn(t.model, r);
  }
  select(world.trains[0]);
  editor.undoList = [];
  editor.redoList = [];
  refreshLists();
}

function restore(d) {
  const net = Network.fromJSON(d.net);
  world.setNetwork(net);
  for (const t of d.trains || []) world.addTrain(t);
  select(world.trains[0] || null);
  refreshLists();
}

// ---- ループ -----------------------------------------------------------------

let last = 0, hudAt = 0, saveAt = 0, slow = 0;
function loop(now) {
  requestAnimationFrame(loop);
  if (settling) return;
  const dt = Math.min(0.25, (now - last) / 1000);
  last = now;
  for (const t of world.trains) t.guard = prefs.guard;
  world.step(dt);
  events();
  if (atlas.open) atlas.frame(now, train); // 全体マップを開いているあいだは、3D の描画を休む
  else {
    cams.update(mode === "drive" ? train : null, dt);
    if (mode === "build") editor.frame();
    world.prepare(cams.focus, cams.shadow, cams.speed, document.hidden ? 1 : 5);
    world.render();
    if (prefs.mini) mini.frame(now, world, train, mode === "build" || cams.mode === "free" ? cams.focus : null);
  }
  if (train) sound.update(train, world.camera.position.distanceTo(world.views.get(train).cars[0].pos), Boolean(world.inside));
  else sound.update(null);
  if (now - hudAt > 90) {
    hudAt = now;
    if (mode === "drive") hud();
  }
  if ((dirty && now - saveAt > 800) || now - saveAt > 20000) {
    saveAt = now;
    dirty = false;
    store.set(STORE, editor.snapshot());
  }
  // 重いときは、1 回だけ画質を下げる提案をする
  if (dt > 0.07 && !document.hidden) slow++;
  else slow = Math.max(0, slow - 1);
  if (slow > 90 && prefs.quality !== "low" && !prefs.hinted) {
    prefs.hinted = true;
    toast("動きが重いときは「設定」で画質を下げてください");
  }
}

function events() {
  for (const t of world.trains) {
    for (const e of t.events.splice(0)) {
      if (t !== train) continue;
      if (e.type === "arrive") {
        const cm = Math.round(e.error * 100);
        toast(`${e.station.name}に到着　停止位置 ${Math.abs(cm) < 3 ? "ぴったり" : cm > 0 ? `${cm} cm 手前` : `${-cm} cm 行き過ぎ`}`);
        sound.chime();
      } else if (e.type === "depart") sound.chime();
      else if (e.type === "bump") toast(`車止めに ${e.v.toFixed(0)} km/h でぶつかりました`, "bad");
    }
  }
}

// ---- 運転台 -----------------------------------------------------------------

const polar = (a, r) => [100 + Math.sin(a) * r, 104 - Math.cos(a) * r];
const A0 = -2.05, A1 = 2.05;
let gaugeFor = null, gaugeMax = 120;
function drawGauge() {
  gaugeFor = train?.def;
  if (!gaugeFor) return;
  gaugeMax = gaugeFor.maxSpeed <= 120 ? 120 : gaugeFor.maxSpeed <= 260 ? 280 : 340;
  const step = gaugeMax <= 120 ? 20 : 40;
  const ang = (v) => A0 + ((A1 - A0) * v) / gaugeMax;
  let s = "";
  for (let v = 0; v <= gaugeMax; v += step / 2) {
    const big = v % step === 0, [x1, y1] = polar(ang(v), 84), [x2, y2] = polar(ang(v), big ? 75 : 79), [x, y] = polar(ang(v), 62);
    s += `<line class="tick" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>${big ? `<text x="${x}" y="${y}">${v}</text>` : ""}`;
  }
  $("g-ticks").innerHTML = s;
}
function arc(id, a, b) {
  const [x1, y1] = polar(a, 88), [x2, y2] = polar(b, 88);
  $(id).setAttribute("d", b - a < 0.01 ? "" : `M${x1} ${y1} A88 88 0 ${b - a > Math.PI ? 1 : 0} 1 ${x2} ${y2}`);
}

function drawNotches() {
  const l = $("notches");
  l.innerHTML = "";
  if (!train) return;
  const { powerNotches: P, brakeNotches: B } = train.def;
  const add = (n, text, cls) => {
    const li = document.createElement("li");
    li.dataset.n = n;
    li.textContent = text;
    li.className = cls;
    l.append(li);
  };
  add(-B - 1, "非常", "eb");
  for (let i = B; i > 0; i--) add(-i, `B${i}`, "b");
  add(0, "切", "n");
  for (let i = 1; i <= P; i++) add(i, `P${i}`, "p");
}

const dist = (d) => (d >= 1000 ? `${(d / 1000).toFixed(1)} km` : `${Math.max(0, Math.round(d))} m`);

/** 前方で最初に出会う、向かい合わせの分岐器 */
function nextTurnout() {
  if (!train) return null;
  const l = train.route.locate(train.lead());
  let e = l.edge, d = l.dir * train.heading, at = d > 0 ? e.length - l.s : l.s;
  for (let i = 0; i < 12 && at < 1500; i++) {
    const node = world.net.nodes.get(d > 0 ? e.b : e.a), side = -(d > 0 ? e.bSide : e.aSide);
    const list = world.net.at(node, side);
    if (list.length > 1) return { node, side, d: at, to: list.find((q) => q.id === node.sw[side]) || list[0] };
    const n = world.net.next(e, d);
    if (!n) return null;
    e = n.edge;
    d = n.dir;
    at += e.length;
  }
  return null;
}

function hud() {
  if (!train) {
    $("speed").textContent = "0";
    $("next").textContent = "列車がありません";
    return;
  }
  const t = train;
  if (gaugeFor !== t.def) drawGauge();
  const ang = (v) => clamp(A0 + ((A1 - A0) * v) / gaugeMax, A0, A1);
  $("speed").textContent = Math.round(t.kmh);
  $("g-needle").setAttribute("transform", `rotate(${(ang(t.kmh) * 180) / Math.PI} 100 104)`);
  const lim = t.limitNow ?? t.def.maxSpeed;
  $("g-limit").setAttribute("transform", `rotate(${(ang(lim) * 180) / Math.PI} 100 104)`);
  arc("g-back", A0, ang(lim));
  arc("g-over", ang(lim), A1);
  const lamp = (id, text, cls) => {
    $(id).textContent = text;
    $(id).className = cls;
  };
  lamp("l-limit", `制限 ${lim}`, t.kmh > lim + 1 ? "bad" : "");
  lamp("l-ato", "自動", t.auto ? "on" : "");
  lamp("l-guard", "保安", t.guardBrake ? "warn" : t.guard ? "on" : "");
  lamp("l-door", t.doors ? "戸開" : "戸閉", t.doors ? "warn" : "on");
  // 走行計算の見通しより先（駅は 60 km、制限は 5 km）まで調べて表示する
  const far = t.scan(60000), slowdown = far.limits.find((q) => q.v < lim && q.d > 0 && q.d < 5000);
  // 駅: 分岐の開いている向きの先と、路線の順（まだ分岐が開いていない駅）の、近いほう
  const plan = mini.course.sync(world.net, t.route.locate(t.lead()).edge, mini.back.ground).ahead(t).stops.filter((q) => q.d > 100);
  const seen = far.stations.find((q) => !q.pass && (q.visit !== t.skip || q.d > 100)), planned = plan.find((q) => !q.pass);
  const st = seen && !(planned && planned.d < seen.d - 300) ? seen : planned && { st: planned, d: planned.d }, through = plan.find((q) => q.pass && (!st || q.d < st.d));
  $("next").textContent = (st ? `${st.st.name}　${st.d < -0.5 ? `${dist(-st.d)} 行き過ぎ` : dist(st.d)}` : far.end ? `行き止まりまで ${dist(far.end.d)}` : "—") + (through ? `（${through.st.name}は通過）` : "");
  $("ahead").textContent = slowdown ? `${slowdown.v} km/h　${dist(slowdown.d)} 先` : "なし";
  const b = nextTurnout();
  $("branch").textContent = b ? `${b.to.turnout ? "分岐側" : "直進側"}　${dist(b.d)}` : "—";
  $("throw").hidden = !b;
  const f = t.route.frame(t.lead(), {}), g = f.g * t.heading * 1000, k = f.k * t.heading;
  $("track").textContent = `${Math.abs(g) < 0.05 ? "平坦" : `${g > 0 ? "上り" : "下り"} ${Math.abs(g).toFixed(1)}‰`}　${Math.abs(k) < 1e-5 ? "直線" : `${k > 0 ? "右" : "左"} R${Math.round(1 / Math.abs(k))}`}`;
  $("engine-row").hidden = !t.gear;
  if (t.gear) $("engine").textContent = `${t.gear}　${Math.round(t.rpm / 10) * 10} rpm`;
  const n = t.demand !== null ? Math.round(t.demand * (t.demand > 0 ? t.def.powerNotches : t.def.brakeNotches)) : t.power || -t.brake;
  for (const li of $("notches").children) li.classList.toggle("at", Number(li.dataset.n) === n);
  document.querySelector('[data-act="auto"]').setAttribute("aria-pressed", String(t.auto));
  document.querySelector('[data-act="turn"]').disabled = t.v > 0;
}

function manual() {
  if (!train) return false;
  if (train.auto) {
    train.setAuto(false);
    toast("手動運転に切り替えました");
  }
  return true;
}

const acts = {
  up: () => {
    if (!manual()) return;
    if (train.doors) return toast("戸を閉めてから発車してください", "bad");
    train.step1(1);
  },
  down: () => manual() && train.step1(-1),
  neutral: () => {
    if (!manual()) return;
    train.setBrake(0);
    train.setPower(0);
  },
  eb: () => manual() && train.setBrake(train.EB),
  auto: () => {
    if (!train) return;
    train.setAuto(!train.auto);
    toast(train.auto ? "自動運転を始めます。駅に止まり、20 秒で発車します" : "手動運転に切り替えました");
  },
  door: () => {
    if (!train) return;
    const r = train.toggleDoors();
    if (r === null) toast("止まってから操作してください", "bad");
    else if (r === false) toast("駅の停止位置（前後 15 m）に止まると開けられます", "bad");
  },
  turn: () => {
    if (!train) return;
    if (!train.turnBack()) return toast("止まってから操作してください", "bad");
    train.view = null;
    cams.th = undefined;
    toast("反対側の運転台に移りました");
  },
  horn: () => train && sound.horn(train.def),
  throw: () => {
    const b = nextTurnout();
    if (!b) return;
    if (!world.throwSwitch(b.node, b.side)) return toast("列車が近くにいるので切り替えられません", "bad");
    dirty = true;
    hud();
  },
};

function select(t) {
  train = t && world.trains.includes(t) ? t : world.trains[0] || null;
  cams && (cams.spot = null);
  drawNotches();
  drawGauge();
  refreshLists();
}

function refreshLists() {
  if (train && !world.trains.includes(train)) return select(null);
  const s = $("train");
  s.innerHTML = "";
  world.trains.forEach((t, i) => s.add(new Option(`${i + 1}. ${t.service ? `${t.service}　` : ""}${t.def.name}（${t.variantName}）${t.units} 両`, i)));
  s.disabled = !world.trains.length;
  if (train) s.value = world.trains.indexOf(train);
  const list = train ? world.variantsOf(train.model) : [];
  $("livery").replaceChildren(...list.map((v) => new Option(v.name, v.key)));
  $("livery").disabled = list.length < 2;
  if (train) $("livery").value = (train.want || train).variant;
  const units = train?.def.units || [];
  $("units").replaceChildren(...units.map((n) => new Option(`${n} ${train.def.unitName}`, n)));
  $("units").disabled = units.length < 2;
  if (train) $("units").value = (train.want || train).units;
  $("undo").disabled = !editor?.undoList.length;
  $("redo").disabled = !editor?.redoList.length;
}

// ---- 画面の部品 -------------------------------------------------------------

function setCam(m) {
  cams.set(m, train);
  for (const b of $("cams").children) b.setAttribute("aria-pressed", String(b.dataset.cam === m));
}

let camBefore = "chase";
function setMode(m) {
  if (m === mode) return;
  mode = m;
  document.body.dataset.mode = m;
  document.querySelectorAll(".topbar .seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === m)));
  label(null);
  if (m === "build") {
    camBefore = cams.mode;
    const p = train ? train.route.frame(train.lead(), {}) : cams.focus;
    cams.set("free", null);
    cams.overview(p);
  } else setCam(train ? camBefore : "free");
  editor.enable(m === "build");
}

function kindNote() {
  const K = KINDS[$("kind").value];
  $("kind-note").textContent = `${K.detail}。最小半径 ${K.rMin} m、最急勾配 ${Math.round(K.gMax * 1000)}‰、最高 ${K.speed} km/h`;
}

function setupPanels(catalog) {
  document.querySelectorAll(".topbar .seg button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  for (const [k, v] of Object.entries(MODES)) {
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.cam = k;
    b.textContent = v;
    b.addEventListener("click", () => setCam(k));
    $("cams").append(b);
  }
  document.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", () => acts[b.dataset.act]()));
  $("throw").addEventListener("click", acts.throw);
  $("notches").addEventListener("click", (e) => {
    const n = Number(e.target.dataset?.n);
    if (Number.isNaN(n) || !manual()) return;
    if (n > 0) train.setPower(n);
    else {
      train.setPower(0);
      train.setBrake(-n);
    }
    hud();
  });
  // 選んだあとは選択欄から離れ、すぐにキーで運転できるようにする
  $("train").addEventListener("change", (e) => {
    e.target.blur();
    go(world.trains[Number(e.target.value)]);
  });
  // 塗装・両数を替える。what は知らせに使う呼び名
  const change = async (e, d, what) => {
    e.target.blur();
    const t = train;
    try {
      const done = world.change(t, d);
      refreshLists();
      if (t.want) toast(`${t.def.name}の${what}を替えています`);
      const r = await done;
      if (typeof r === "string") toast(r, "bad");
      else if (r) {
        toast(`${t.def.name}を「${t.variantName}」${t.units} ${t.def.unitName}にしました`);
        dirty = true;
      }
    } catch (err) {
      console.warn(err);
      toast(`この${what}のモデルを読み込めませんでした`, "bad");
    }
    refreshLists();
  };
  $("livery").addEventListener("change", (e) => change(e, { variant: e.target.value }, "塗装"));
  $("units").addEventListener("change", (e) => change(e, { units: Number(e.target.value) }, "両数"));

  // 編集
  document.querySelectorAll("[data-tool]").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll("[data-tool]").forEach((q) => q.setAttribute("aria-pressed", String(q === b)));
    document.querySelectorAll("fieldset[data-for]").forEach((f) => (f.hidden = f.dataset.for !== b.dataset.tool));
    editor.setTool(b.dataset.tool);
  }));
  for (const [k, v] of Object.entries(KINDS)) $("kind").add(new Option(v.name, k));
  $("kind").addEventListener("change", (e) => {
    editor.opt.kind = e.target.value;
    editor.cancel();
    kindNote();
  });
  kindNote();
  $("lift").addEventListener("input", (e) => {
    editor.opt.lift = Number(e.target.value);
    $("lift-out").textContent = `${e.target.value} m`;
  });
  $("radius").addEventListener("change", (e) => (editor.opt.radius = Number(e.target.value) || null));
  for (const o of $("radius").options) if (o.value) o.textContent = `半径 ${o.value} m で曲げて直線`;
  $("double").addEventListener("change", (e) => (editor.opt.double = e.target.checked));
  const st = editor.opt.station;
  $("st-name").addEventListener("input", (e) => (st.name = e.target.value));
  $("st-len").addEventListener("input", (e) => {
    st.len = Number(e.target.value);
    $("st-len-out").textContent = `${st.len} m`;
  });
  $("st-side").addEventListener("change", (e) => (st.side = Number(e.target.value)));
  const tr = editor.opt.train;
  const fill = () => {
    const def = VEHICLES[tr.model], variants = world.variantsOf(tr.model);
    $("tr-variant").replaceChildren(...variants.map((v) => new Option(v.name, v.key)));
    tr.variant = variants[0].key;
    $("tr-units").replaceChildren(...def.units.map((n) => new Option(`${n} ${def.unitName}`, n)));
    tr.units = def.defaultUnits;
    $("tr-units").value = tr.units;
    $("tr-note").textContent = `${def.line}。${def.gauge === "narrow" ? "在来線" : "新幹線"}の線路に置けます。${def.note}`;
  };
  for (const [k, v] of Object.entries(VEHICLES)) if (catalog.models.some((m) => m.id === k)) $("tr-model").add(new Option(v.name, k));
  $("tr-model").addEventListener("change", (e) => {
    tr.model = e.target.value;
    fill();
  });
  $("tr-variant").addEventListener("change", (e) => (tr.variant = e.target.value));
  $("tr-units").addEventListener("change", (e) => (tr.units = Number(e.target.value)));
  tr.model = $("tr-model").value;
  fill();
  $("undo").addEventListener("click", () => editor.undo());
  $("redo").addEventListener("click", () => editor.redo());
  $("save-file").addEventListener("click", () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([editor.snapshot()], { type: "application/json" }));
    a.download = "train-line.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  $("load-file").addEventListener("click", () => $("file").click());
  $("file").addEventListener("change", async (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    try {
      const d = JSON.parse(await f.text());
      Network.fromJSON(d.net); // 壊れていれば、ここで止まる
      editor._save();
      editor.restore(d);
      const n = world.net.nodes.values().next().value;
      if (n) cams.overview(n, 420);
      toast("路線を読み込みました");
    } catch (err) {
      console.warn(err);
      toast("この路線ファイルは読み込めません", "bad");
    }
  });

  // 路線を替えるときは、いまの路線を保存してからページを開き直す
  $("line").replaceChildren(...Object.entries(ROUTES).map(([k, v]) => new Option(v.name, k)));
  $("line").value = LINE;
  $("line").addEventListener("change", (e) => {
    const u = new URL(location.href);
    u.searchParams.set("line", e.target.value);
    location.href = u.href;
  });
  $("credit").textContent = ROUTES[LINE].credit || "";
  $("credit").hidden = !ROUTES[LINE].credit;

  // 地図
  $("map-credit").textContent = ROUTES[LINE].credit || "";
  $("open-map").addEventListener("click", openMap);
  $("mini-view").addEventListener("click", openMap);
  $("mini-on").addEventListener("change", (e) => showMini(e.target.checked));
  showMini(prefs.mini ?? true);
  const turnMini = () => document.querySelector('[data-mini="up"]').setAttribute("aria-pressed", String(Boolean(prefs.mapUp)));
  turnMini();
  document.querySelectorAll("[data-mini]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.mini === "up") prefs.mapUp = !prefs.mapUp;
    else mini.zoom(b.dataset.mini === "in" ? -1 : 1);
    turnMini();
    savePrefs();
  }));
  const maps = {
    whole: () => atlas.whole(),
    train: () => train && atlas.goto(train.route.frame(train.lead(), {}), Math.min(atlas.view.mpp, 8)),
    in: () => atlas.zoom(0.6),
    out: () => atlas.zoom(1 / 0.6),
    close: () => atlas.close(),
  };
  document.querySelectorAll("[data-map]").forEach((b) => b.addEventListener("click", () => maps[b.dataset.map]()));
  $("map").addEventListener("keydown", (e) => {
    if (e.key.toLowerCase() !== "m" || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    e.stopPropagation();
    atlas.close();
  });

  // 設定
  $("open-help").addEventListener("click", () => $("help").showModal());
  $("open-settings").addEventListener("click", () => $("settings").showModal());
  $("quality").value = prefs.quality;
  $("quality").addEventListener("change", (e) => {
    prefs.quality = e.target.value;
    world.setQuality(prefs.quality);
    savePrefs();
  });
  $("rate").addEventListener("change", (e) => (world.speed = Number(e.target.value)));
  $("volume").value = prefs.volume;
  $("volume").addEventListener("input", (e) => {
    prefs.volume = sound.volume = Number(e.target.value);
    savePrefs();
  });
  $("guard").checked = prefs.guard;
  $("guard").addEventListener("change", (e) => {
    prefs.guard = e.target.checked;
    savePrefs();
  });
  $("reset").addEventListener("click", () => {
    if (!confirm("いまの路線と列車を消して、はじめの路線に戻しますか。")) return;
    first();
    dirty = true;
    $("settings").close();
  });
  const snd = () => {
    if (sound.on) sound.stop();
    else sound.start();
    $("sound").textContent = sound.on ? "音 入" : "音 切";
    $("sound").setAttribute("aria-pressed", String(sound.on));
  };
  $("sound").addEventListener("click", snd);

  // キー
  const keys = { w: "up", arrowup: "up", s: "down", arrowdown: "down", x: "neutral", " ": "eb", t: "auto", d: "door", r: "turn", h: "horn", q: "throw" };
  addEventListener("keydown", (e) => {
    if (document.querySelector("dialog[open]") || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && k === "z") {
      e.preventDefault();
      if (mode === "build") e.shiftKey ? editor.redo() : editor.undo();
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (k === "b") return setMode(mode === "build" ? "drive" : "build");
    if (settling) return;
    if (k === "m") return openMap();
    if (k === "n") return showMini();
    if (k === "v") return snd();
    if (mode === "build") {
      if (k === "escape") editor.cancel();
      return;
    }
    if (k >= "1" && k <= "5") return setCam(Object.keys(MODES)[k - 1]);
    const a = keys[k];
    if (!a || (e.repeat && a !== "up" && a !== "down")) return;
    e.preventDefault();
    // ボタンに焦点があるとき、Space でボタンまで押されないようにする
    if (e.target.tagName === "BUTTON") e.target.blur();
    acts[a]();
    hud();
  });
  addEventListener("resize", () => world.resize());
  addEventListener("pagehide", () => store.set(STORE, editor.snapshot()));
}

boot().catch(fail);

// 動作確認用
window.__sim = { get world() { return world; }, get cams() { return cams; }, get editor() { return editor; }, get train() { return train; }, get atlas() { return atlas; }, get settling() { return settling; }, go, move, setCam, setMode, select, THREE, escape };
