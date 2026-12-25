// 走らせる車両の定義。形は紹介ページと同じ GLB（models.json）を使います。
//
//   [公] 公表値（Wikipedia 日本語版の諸元表で確認）  [推] 裏付けのない推定値
// 座標は GLB と同じ: +x が前、+y が上、+z が右、原点はレール面・車体中心（m）。

const kmhs = (v) => v / 3.6;

/** 速度 (km/h) に対する値の折れ線 */
const curve = (pts) => (v) => {
  if (v <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) {
    const [a, p] = pts[i - 1], [b, q] = pts[i];
    if (v <= b) return p + ((q - p) * (v - a)) / (b - a);
  }
  return pts[pts.length - 1][1];
};

export const VEHICLES = {
  kiha101: {
    name: "キハ 101 形", line: "在来線・気動車", gauge: "narrow", sound: "diesel",
    units: [1, 2, 3, 4], unitName: "両", defaultUnits: 2,
    consist: (n) => ({ length: 17 * n, cars: Array.from({ length: n }, (_, i) => ({ node: null, c: 17 * (n / 2 - i - 0.5), sgn: 1, b: [5.75, -5.75], ends: [8.5, -8.5] })) }),
    eye: [7.3, 2.46, -0.85], eyeRear: [-7.3, 2.46, 0.85], seat: [-1.6, 2.35, -0.95], wheelR: 0.43, body: 1.464,
    mass: 28.0, // t/両 [推]（定員乗車に近い値）
    maxSpeed: 100, // [公]
    powerNotches: 5, brakeNotches: 8, // [公] 力行 5 ノッチ、常用ブレーキ 8 ノッチ
    startAccel: kmhs(2.0), // [推]
    power: 243, // kW/両 [公] 330 PS
    // 液体式: 変速 1 段・直結 2 段 [公]。切り替えの速度は [推]
    gears: [{ name: "変速", to: 45, eff: 0.72, rpm: null }, { name: "直結 1 段", to: 74, eff: 0.88, rpm: 2050 / 78 }, { name: "直結 2 段", to: 999, eff: 0.9, rpm: 2050 / 108 }],
    brake: curve([[0, kmhs(3.5)], [100, kmhs(3.2)]]), emergency: curve([[0, kmhs(4.0)], [100, kmhs(3.8)]]), brakeLag: 0.8, // [推]
    resist: [1.65, 0.0247, 0.028], resistPerCar: 0.0078, // kgf/t, kgf/t/(km/h), kgf/(km/h)²: 在来線の一般式（単位重量・先頭・中間）
    note: "質量・加減速度・変速の切り替え速度は推定値です。",
  },
  n700a: {
    name: "N700A", line: "東海道・山陽新幹線", gauge: "standard", sound: "igbt",
    units: [1, 2], unitName: "両", defaultUnits: 2,
    consist: (n) => ({
      length: 27.35 * n,
      cars: n === 1
        ? [{ node: null, c: 0, sgn: 1, b: [7.615, -9.885], ends: [13.675, -13.675] }]
        : [{ node: null, c: 13.675, sgn: 1, b: [7.615, -9.885], ends: [13.675, -13.675] }, { node: null, c: -13.675, sgn: -1, b: [7.615, -9.885], ends: [13.675, -13.675] }],
    }),
    eye: [8.15, 2.62, 0], eyeRear: [-13.0, 2.6, 0], seat: [-4.0, 2.42, -1.05], wheelR: 0.43, body: 1.68,
    mass: 715 / 16, // t/両。16 両編成の値を 1 両あたりにした [推]
    maxSpeed: 300, // [公] 山陽区間
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(2.6), // [公]
    power: 17080 / 16, // kW/両 [公] 305 kW × 56 台を 16 両で割った値
    brake: curve([[0, kmhs(2.7)], [70, kmhs(2.7)], [300, kmhs(1.15)]]), // [公] 70 km/h 以下は 2.70 km/h/s、高速域は [推]
    emergency: curve([[0, kmhs(3.64)], [120, kmhs(3.64)], [300, kmhs(1.7)]]), brakeLag: 0.5, // [公] 120 km/h 以下
    resist: [1.2, 0.022, 0.0], aero: 0.0033, // [推] aero は空気抵抗（編成の値を 1 両あたりにした。kgf/(km/h)²/両）
    note: "モデルは先頭車だけなので、性能は 16 両編成の値を 1 両あたりに換算しています。",
  },
  e4: {
    name: "E4 系「Max」", line: "東北・上越新幹線", gauge: "standard", sound: "igbt",
    units: [8, 16], unitName: "両", defaultUnits: 8,
    files: { 16: "_16" }, // 16 両は、中央の連結器をつないだ姿の別の GLB
    consist: (n) => {
      const lead = { b: [8.4, -9.1], ends: [12.85, -12.65] }, m = { b: [8.75, -8.75], ends: [12.5, -12.5] };
      // 8 両 1 本。u = 0 は 1〜8 号車、1 は 9〜16 号車。c0 = 編成の中心
      const set = (u, c0) => [
        { node: `Car${8 * u + 8}`, c: c0 + 87.85, sgn: 1, ...lead },
        ...[7, 6, 5, 4, 3, 2].map((no) => ({ node: `Car${8 * u + no}`, c: c0 - 112.5 + 25 * no, sgn: 1, ...m })),
        { node: `Car${8 * u + 1}`, c: c0 - 87.85, sgn: -1, ...lead },
      ];
      // 連結面は先端より 0.35 m 後ろなので、2 本つなぐと 402.1 m [公]
      return n === 16 ? { length: 402.1, cars: [...set(1, 100.35), ...set(0, -100.35)] } : { length: 201.4, cars: set(0, 0) };
    },
    eye: [6.75, 2.86, 0], eyeRear: null, seat: [3.3, 3.45, -1.05], seatCar: 3, wheelR: 0.455, body: 1.69,
    mass: 428 / 8, // t/両 [公] 編成 428.0 t
    maxSpeed: 240, // [公]
    powerNotches: 10, brakeNotches: 7, // [推]
    startAccel: kmhs(1.65), // [公]
    power: 6720 / 8, // kW/両 [公]
    brake: curve([[0, kmhs(2.69)], [70, kmhs(2.69)], [240, kmhs(1.05)]]), // [公]
    emergency: curve([[0, kmhs(4.04)], [70, kmhs(4.04)], [240, kmhs(1.57)]]), brakeLag: 0.6, // [公]
    resist: [1.2, 0.022, 0.0], aero: 0.0046, // [推]
    note: "8 両編成の公表値で走ります。走行抵抗は推定値です。",
  },
};

/** 軌間が合うか（標準軌はバラストとスラブの両方を走れる） */
export const fits = (def, kind) => (def.gauge === "narrow") === (kind === "narrow");
