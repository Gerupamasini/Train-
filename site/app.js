// 乗り物 3D モデル ビューア
// models.json（tools/build_site.py が作る）を読み、<model-viewer> の表示を切り替えます。

const $ = (id) => document.getElementById(id);

const viewer = $("viewer");
const DEFAULT_VIEWS = [{ name: "斜め", orbit: "35deg 70deg auto" }];

const state = {
  data: null,
  model: null, // models.json の 1 件
  variant: null, // model.variants の 1 件
  lite: false,
  sky: false,
  night: false,
  light: null, // 灯の点け方（カタログの lights の variant）
  view: 0,
  keepCamera: null, // 塗装・品質の切り替えで視点を保つ
  dims: null, // 読み込んだモデルの外形
  motion: null, // 動かしている部品 {action, t, to, raf}
};

const mb = (bytes) => `${(bytes / 1e6).toFixed(1)} MB`;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) if (c != null) node.append(c);
  return node;
}

// ---- URL（#m=…&v=…&q=lite） ----

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  return { m: p.get("m"), v: p.get("v"), lite: p.get("q") === "lite" };
}

function writeHash() {
  const p = new URLSearchParams({ m: state.model.id });
  if (state.model.variants.length > 1) p.set("v", state.variant.key);
  if (state.lite) p.set("q", "lite");
  history.replaceState(null, "", "#" + p.toString());
}

// ---- 一覧 ----

function renderModelList() {
  const list = $("model-list");
  list.replaceChildren(
    ...state.data.models.map((m) =>
      el(
        "li",
        {},
        el(
          "button",
          { type: "button", class: "model-item", "data-id": m.id, onclick: () => selectModel(m.id) },
          el("span", { class: "name" }, m.name),
          m.kind ? el("span", { class: "kind" }, m.kind) : el("span"),
          m.subtitle ? el("span", { class: "sub" }, m.subtitle) : null,
        ),
      ),
    ),
  );
}

function renderModelPanel() {
  const m = state.model;
  for (const b of document.querySelectorAll(".model-item")) {
    b.setAttribute("aria-current", String(b.dataset.id === m.id));
  }

  $("stage-kind").textContent = m.kind || "";
  $("stage-title").textContent = m.name;
  $("stage-sub").textContent = m.subtitle || "";
  $("description").textContent = m.description || "";
  document.title = `${m.name} – ${state.data.title || "3D モデル"}`;

  $("variant-section").hidden = m.variants.length < 2;
  $("variant-list").replaceChildren(
    ...m.variants.map((v) =>
      el(
        "button",
        { type: "button", class: "variant", "data-key": v.key, onclick: () => selectVariant(v.key) },
        el("span", {}, v.name),
        v.note ? el("small", {}, v.note) : null,
      ),
    ),
  );
}

/** 塗装ごとの設定。layout（編成の長さなど）が違う塗装は、視点と動かす部品も別に持つ */
function setting(key, variant = state.variant) {
  const l = variant && variant.layout && state.model.layouts && state.model.layouts[variant.layout];
  return (l && l[key]) || state.model[key];
}

function modelViews() {
  const views = setting("views");
  return views && views.length ? views : DEFAULT_VIEWS;
}

function renderViews() {
  $("views").replaceChildren(
    ...modelViews().map((v, i) =>
      el("button", { type: "button", class: "chip", "data-view": i, onclick: () => setView(i) }, v.name),
    ),
  );
}

// ---- 動く部品（GLB のアニメーション） ----
// カタログの actions: { clip, open, close, rest, view }
//   clip = アニメーションの名前、open / close = 終わりへ / 始めへ動かすボタンの名前、
//   rest = 動かす前の姿（0 = 始め、1 = 終わり）、view = 動かすときの視点の名前
//   lights = {open, close}: 動かしている間の灯の点け方（終わりへ / 始めへ動かすとき）

function resetMotion() {
  if (state.motion) cancelAnimationFrame(state.motion.raf);
  state.motion = null;
  $("motion").hidden = true;
}

/** 読み込んだモデルにある動きのボタンを並べる */
function renderMotion() {
  resetMotion();
  const has = viewer.availableAnimations || [];
  const list = (setting("actions") || []).filter((a) => has.includes(a.clip));
  $("motion").hidden = !list.length;
  $("motion-list").replaceChildren(
    ...list.map((a) => el("button", { type: "button", class: "chip", "data-clip": a.clip, onclick: () => toggleMotion(a) }, a.rest ? a.close : a.open)),
  );
  $("motion-at").disabled = true;
  $("motion-at").value = 0;
}

/** 動かす部品を選ぶ。ほかの部品は、動かす前の姿に戻る */
async function selectMotion(a) {
  if (state.motion && state.motion.action === a) return state.motion;
  if (state.motion) cancelAnimationFrame(state.motion.raf);
  const m = (state.motion = { action: a, t: null, to: a.rest || 0, raf: 0 });
  viewer.animationName = a.clip;
  await viewer.updateComplete;
  if (state.motion !== m) return null;
  viewer.play();
  viewer.pause();
  m.end = viewer.duration;
  seekMotion(m, (a.rest || 0) * m.end);
  for (const o of setting("actions")) labelMotion(o, o.rest || 0);
  return m;
}

const labelMotion = (a, at) => {
  const b = document.querySelector(`#motion-list [data-clip="${a.clip}"]`);
  if (b) b.textContent = at ? a.close : a.open;
};

function seekMotion(m, t) {
  m.t = Math.min(Math.max(t, 0), m.end);
  // ちょうど終わりの時刻は、始めの姿に戻ることがある
  viewer.currentTime = Math.min(m.t, m.end - 1e-3);
  $("motion-at").disabled = false;
  $("motion-at").value = m.t / m.end;
  applyLights();
}

async function toggleMotion(a) {
  const m = await selectMotion(a);
  if (!m) return;
  m.to = m.to ? 0 : 1;
  labelMotion(a, m.to);
  const i = modelViews().findIndex((v) => v.name === a.view);
  if (i >= 0 && state.view !== i) setView(i);
  cancelAnimationFrame(m.raf);
  let last = null;
  const step = (now) => {
    if (state.motion !== m) return;
    const dt = last === null ? 0 : Math.min((now - last) / 1000, 0.1);
    last = now;
    seekMotion(m, m.t + (m.to ? dt : -dt));
    if (m.to ? m.t < m.end : m.t > 0) m.raf = requestAnimationFrame(step);
  };
  m.raf = requestAnimationFrame(step);
}

$("motion-at").addEventListener("input", (e) => {
  const m = state.motion;
  if (!m) return;
  cancelAnimationFrame(m.raf);
  const x = Number(e.target.value);
  m.to = x > 0.5 ? 1 : 0;
  seekMotion(m, x * m.end);
  labelMotion(m.action, m.to);
});

// ---- 灯（GLB の材質の切り替え KHR_materials_variants） ----
// カタログの lights: [{ variant, name, off }]
//   variant = GLB の切り替えの名前、name = ボタンの名前、off = 消灯（動かしている間も灯を点けない）
// 灯の位置と色は、GLB の目印から tools/build_site.py が variants[].lamps に書き出す。

const glows = []; // 光のにじみ {spot, node, slot}

/** 読み込んだモデルにある点け方のボタンを並べる */
function renderLights() {
  const has = viewer.availableVariants || [];
  const list = (setting("lights") || []).filter((l) => has.includes(l.variant));
  $("lights").hidden = !list.length;
  $("lights-list").replaceChildren(
    ...list.map((l) => el("button", { type: "button", class: "chip", "data-light": l.variant, onclick: () => ((state.light = l.variant), applyLights()) }, l.name)),
  );
  if (!list.some((l) => l.variant === state.light)) state.light = list.length ? list[0].variant : null;

  for (const g of glows.splice(0)) g.node.remove();
  const lamps = list.length && state.variant.lamps;
  if (lamps) {
    lamps.spots.forEach((spot, i) => {
      const slot = `hotspot-lamp-${i}`, [r, g, b] = spot.color, red = r > 3 * g;
      const node = el("div", { slot, class: "glow", "data-position": spot.at.join(" "), "data-normal": spot.dir.join(" ") }, el("i", { class: red ? "red" : "" }));
      node.style.setProperty("--c", `${r} ${g} ${b}`);
      viewer.append(node);
      glows.push({ spot, node, slot, red, move: lamps.moves[spot.move] });
    });
  }
  applyLights();
}

/** 動かしている部品の途中では、その動きに合った点け方にする（連結の前と後など） */
function currentLight() {
  const m = state.motion, during = m && m.t !== null && m.action.lights;
  const off = (setting("lights") || []).some((l) => l.variant === state.light && l.off);
  if (!during || off || Math.abs(m.t / m.end - (m.action.rest || 0)) < 1e-3) return state.light;
  return m.to ? during.open : during.close;
}

function applyLights() {
  if (!state.light) return;
  const now = currentLight();
  if (viewer.variantName !== now) viewer.variantName = now;
  for (const b of document.querySelectorAll("#lights .chip")) b.setAttribute("aria-pressed", String(b.dataset.light === state.light));
  const m = state.motion;
  for (const g of glows) {
    g.lit = g.spot.on.includes(now);
    if (!g.move) continue;
    // 灯の載った車両が動いている間は、にじみもいっしょに動かす
    const keys = m && m.t !== null && m.action.clip === g.move.clip ? g.move.keys : null;
    const at = [0, 1, 2].map((i) => g.spot.at[i] + (keys ? between(keys, m.t, i + 1) : 0));
    if (g.at && at.every((v, i) => Math.abs(v - g.at[i]) < 1e-4)) continue;
    g.at = at;
    viewer.updateHotspot({ name: g.slot, position: at.map((v) => `${v}m`).join(" ") });
  }
  drawGlows();
}

function between(keys, t, i) {
  const k = keys.findIndex((q) => q[0] >= t);
  if (k <= 0) return keys[k < 0 ? keys.length - 1 : 0][i];
  const [a, b] = [keys[k - 1], keys[k]];
  return a[i] + ((b[i] - a[i]) * (t - a[0])) / (b[0] - a[0]);
}

/** にじみの大きさと濃さを、カメラとの距離と、光の向きとの角度から決める */
function drawGlows() {
  if (!glows.length) return;
  const o = viewer.getCameraOrbit(), c = viewer.getCameraTarget();
  const th = o.theta - viewer.turntableRotation; // 自動回転ではモデルのほうが回る
  const eye = [c.x + o.radius * Math.sin(o.phi) * Math.sin(th), c.y + o.radius * Math.cos(o.phi), c.z + o.radius * Math.sin(o.phi) * Math.cos(th)];
  const scale = viewer.clientHeight / 2 / Math.tan((viewer.getFieldOfView() * Math.PI) / 360); // 1 m 先の 1 m の画素数
  for (const g of glows) {
    let k = 0, px = 0;
    if (g.lit) {
      const v = eye.map((e, i) => e - (g.at || g.spot.at)[i]), d = Math.hypot(...v);
      const cos = Math.max(0, v.reduce((s, x, i) => s + x * g.spot.dir[i], 0) / d);
      const near = Math.min(1, Math.max(0, (d - 1) / 11)); // 近くでは弱めて、灯の中が見えるようにする
      k = (g.red ? 0.8 * cos ** 1.5 : cos ** 2) * (0.35 + 0.65 * near);
      const r = g.red ? 0.24 : 6.5 * g.spot.r;
      px = Math.max((scale * r * (state.night ? 1.6 : 1)) / d, g.red ? 4 : 7);
    }
    const s = g.node.firstChild.style;
    g.node.hidden = k < 0.02;
    s.opacity = k.toFixed(3);
    s.width = s.height = `${(2 * px).toFixed(1)}px`;
  }
}

viewer.addEventListener("camera-change", drawGlows);
new ResizeObserver(drawGlows).observe(viewer);

function renderVariantState() {
  const v = state.variant;
  for (const b of document.querySelectorAll(".variant")) {
    b.setAttribute("aria-pressed", String(b.dataset.key === v.key));
  }
  const lite = showsLite();
  $("q-full").setAttribute("aria-pressed", String(!lite));
  $("q-lite").setAttribute("aria-pressed", String(lite));
  $("q-full").disabled = !v.full;
  $("q-lite").disabled = !v.lite;
  $("q-full-size").textContent = v.full ? mb(v.full.bytes) : "マージ後";
  $("q-note").textContent = v.full
    ? "軽量版は外装のみで、車内や内部の部品を省いています。"
    : `まだマージしていないモデルなので、軽量版（外装のみ）だけを載せています。詳細版（${mb(v.fullBytes)}）は、既定ブランチにマージすると見られます。`;
  $("q-lite-size").textContent = v.lite ? mb(v.lite.bytes) : "なし";

  // 車内の視点は詳細版でだけ使える
  const views = modelViews();
  for (const b of document.querySelectorAll("#views .chip")) {
    const interior = Boolean(views[Number(b.dataset.view)].interior);
    b.disabled = interior && lite;
    b.title = b.disabled ? "車内は詳細版でだけ表示できます" : "";
  }

  const file = currentFile();
  const dl = $("download");
  dl.href = file.url;
  dl.setAttribute("download", file.url.split("/").pop());
  dl.textContent = `GLB をダウンロード（${mb(file.bytes)}）`;
  renderFacts();
}

function renderFacts() {
  const m = state.model;
  const src = m.source;
  const facts = $("facts");
  const rows = [];
  const dims = state.dims;
  if (dims) {
    // 水平の 2 辺は長い順、最後が高さ（バウンディングボックス）
    const [a, b] = [dims.x, dims.z].sort((p, q) => q - p);
    rows.push(["外形", `${a.toFixed(2)} × ${b.toFixed(2)} m・高さ ${dims.y.toFixed(2)} m`]);
  }
  rows.push(["ファイル", el("code", {}, currentFile().url.split("/").pop())]);
  const branch = el("span", {}, el("code", {}, src.branch));
  if (!src.default) branch.append(el("span", { class: "badge", title: "既定ブランチにまだマージされていません" }, "未マージ"));
  rows.push(["ブランチ", branch]);
  rows.push(["コミット", el("span", {}, el("code", {}, src.commit.slice(0, 7)), `（${src.date.slice(0, 10)}）`)]);
  facts.replaceChildren(...rows.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));

  const repo = state.data.repository;
  const link = $("source-link");
  link.hidden = !repo;
  if (repo) link.href = `${repo}/tree/${encodeURIComponent(src.branch).replace(/%2F/g, "/")}/models/${m.id}`;
}

/** 軽量版を出しているか。まだマージしていないブランチのモデルには、詳細版（full）がないことがある */
function showsLite() {
  return Boolean(state.variant.lite) && (state.lite || !state.variant.full);
}

function currentFile() {
  return showsLite() ? state.variant.lite : state.variant.full;
}

// ---- 切り替え ----

function selectModel(id, variantKey) {
  const m = state.data.models.find((x) => x.id === id) || state.data.models[0];
  const sameModel = state.model && state.model.id === m.id;
  const layout = state.variant && state.variant.layout;
  state.model = m;
  state.variant =
    m.variants.find((v) => v.key === variantKey) || (sameModel ? state.variant : m.variants[0]);
  if (!sameModel) {
    state.keepCamera = null;
    state.view = 0;
    state.dims = null;
    renderModelPanel();
    state.light = null;
    setExposure(m.exposure || 1);
    renderViews();
  } else if (state.variant.layout !== layout) {
    changeLayout();
  }
  load();
}

/** 編成の長さが変わると座標も変わるので、視点を選び直す。同じ名前の視点があれば、それにする */
function changeLayout(was) {
  state.keepCamera = null;
  renderViews();
  state.view = Math.max(0, modelViews().findIndex((v) => v.name === was));
}

function selectVariant(key) {
  const v = state.model.variants.find((x) => x.key === key);
  if (!v || v === state.variant) return;
  const layout = state.variant.layout, name = (modelViews()[state.view] || {}).name;
  state.variant = v;
  rememberCamera();
  if (v.layout !== layout) changeLayout(name);
  load();
}

function setLite(lite) {
  if (lite === showsLite() || !state.variant[lite ? "lite" : "full"]) return;
  state.lite = lite;
  rememberCamera();
  load();
}

function rememberCamera() {
  state.keepCamera = {
    orbit: viewer.getCameraOrbit().toString(),
    target: viewer.getCameraTarget().toString(),
    fov: `${viewer.getFieldOfView()}deg`,
  };
}

function applyView(i) {
  const views = modelViews();
  const v = views[i] || views[0];
  state.view = i;
  viewer.cameraOrbit = v.orbit || "auto auto auto";
  viewer.cameraTarget = v.target || "auto auto auto";
  // model-viewer caps the field of view at about 30deg unless the maximum is raised too
  viewer.maxFieldOfView = v.fov || "auto";
  viewer.fieldOfView = v.fov || "auto";
  for (const b of document.querySelectorAll("#views .chip")) {
    b.setAttribute("aria-pressed", String(Number(b.dataset.view) === i));
  }
}

function setView(i) {
  applyView(i);
  setRotate(false);
}

function load() {
  const file = currentFile();
  renderVariantState();
  writeHash();
  $("stage-error").hidden = true;
  if (viewer.src === file.url) return;

  resetMotion();
  viewer.animationName = null;
  viewer.variantName = null;
  $("lights").hidden = true;
  for (const g of glows.splice(0)) g.node.remove();
  $("loading-fill").style.width = "0%";
  $("loading-text").textContent = `読み込み中… ${mb(file.bytes)}`;
  $("loading").hidden = false;
  viewer.alt = `${state.model.name}（${state.variant.name}）の 3D モデル`;
  viewer.src = file.url;
}

viewer.addEventListener("progress", (e) => {
  const p = e.detail.totalProgress;
  $("loading-fill").style.width = `${Math.round(p * 100)}%`;
  if (p >= 1) $("loading").hidden = true;
});

viewer.addEventListener("load", () => {
  $("loading").hidden = true;
  // 塗装や詳細度の切り替えでは見ている位置を保つ。大きさの違う種類に替えたときは合わせ直す
  const dims = viewer.getDimensions();
  const same = state.dims && ["x", "y", "z"].every((k) => Math.abs(dims[k] - state.dims[k]) < 0.1 * Math.max(dims[k], state.dims[k], 0.1));
  if (state.keepCamera && same) {
    viewer.cameraOrbit = state.keepCamera.orbit;
    viewer.cameraTarget = state.keepCamera.target;
    viewer.fieldOfView = state.keepCamera.fov;
    state.keepCamera = null;
  } else {
    state.keepCamera = null;
    applyView(state.view);
  }
  viewer.jumpCameraToGoal();
  state.dims = dims;
  renderFacts();
  renderMotion();
  renderLights();
});

viewer.addEventListener("error", () => {
  $("loading").hidden = true;
  const err = $("stage-error");
  err.textContent = `モデルを読み込めませんでした（${currentFile().url}）。`;
  err.hidden = false;
});

// ユーザーが視点を動かしたら、視点ボタンの選択を外す
viewer.addEventListener("camera-change", (e) => {
  if (e.detail.source === "user-interaction") {
    for (const b of document.querySelectorAll("#views .chip")) b.setAttribute("aria-pressed", "false");
  }
});

// ---- 表示の設定 ----

function setRotate(on) {
  viewer.autoRotate = on;
  $("btn-rotate").setAttribute("aria-pressed", String(on));
  // 自動回転ではカメラが動かないので、にじみは自分で描き直す
  const spin = () => {
    if (!viewer.autoRotate) return;
    drawGlows();
    requestAnimationFrame(spin);
  };
  if (on) spin();
}

function setExposure(x) {
  $("exposure").value = x;
  applyExposure();
}

/** 夜は、まわりの光だけが弱くなったように見せる（灯は明るいので、暗くしても光って見える） */
function applyExposure() {
  viewer.exposure = Number($("exposure").value) * (state.night ? 0.12 : 1);
}

function setNight(on) {
  state.night = on;
  document.querySelector(".stage").classList.toggle("night", on);
  $("btn-night").setAttribute("aria-pressed", String(on));
  applyExposure();
  drawGlows();
}

function setSky(on) {
  state.sky = on;
  const env = state.data && state.data.environment;
  if (on && env) viewer.setAttribute("skybox-image", env);
  else viewer.removeAttribute("skybox-image");
  $("btn-sky").setAttribute("aria-pressed", String(on));
}

$("btn-rotate").addEventListener("click", () => setRotate(!viewer.autoRotate));
$("btn-sky").addEventListener("click", () => setSky(!state.sky));
$("btn-night").addEventListener("click", () => setNight(!state.night));
$("btn-fullscreen").addEventListener("click", () => {
  const stage = document.querySelector(".stage");
  if (document.fullscreenElement) document.exitFullscreen();
  else if (stage.requestFullscreen) stage.requestFullscreen();
});
if (!document.fullscreenEnabled) $("btn-fullscreen").hidden = true;

$("q-full").addEventListener("click", () => setLite(false));
$("q-lite").addEventListener("click", () => setLite(true));
$("exposure").addEventListener("input", applyExposure);

window.addEventListener("hashchange", () => {
  const h = readHash();
  if (!state.model || h.m !== state.model.id || (h.v && h.v !== state.variant.key) || h.lite !== state.lite) {
    if (state.model && h.m === state.model.id) rememberCamera();
    state.lite = h.lite;
    selectModel(h.m, h.v);
  }
});

// ---- 起動 ----

async function main() {
  try {
    const res = await fetch("models.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    state.data = await res.json();
    // シミュレーター用の部品（駅の区画や街並みなど）は並べない
    for (const m of state.data.models) m.variants = m.variants.filter((v) => !v.part);
  } catch (e) {
    $("stage-title").textContent = "モデル一覧を読み込めませんでした";
    return;
  }
  const data = state.data;
  if (!data.models.length) {
    $("stage-title").textContent = "モデルがありません";
    return;
  }
  if (data.title) {
    $("site-title").textContent = data.title;
  }
  if (data.repository) {
    $("repo-link").href = data.repository;
    $("repo-link").hidden = false;
  }
  if (data.environment) viewer.environmentImage = data.environment;
  else $("btn-sky").hidden = true;
  if (data.generated) {
    $("generated").textContent = `更新: ${new Date(data.generated).toLocaleString("ja-JP")}`;
  }

  renderModelList();
  const h = readHash();
  state.lite = h.lite;
  selectModel(h.m, h.v);
}

main();
