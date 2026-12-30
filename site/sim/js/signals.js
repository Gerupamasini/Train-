// 信号と進路（描画に依存しない）
//
// 実物の配置ではなく、自動運転の列車どうしが行き違えなくなったり、同じホームに入ろうとしたりしないためのもの。路線データ（net.signals）が持つ。
//   signal = {id, edge, s, dir, routes: [{stop, clear: [[線路, 始め, 終わり], ...], set: [[節点, 側, 線路], ...]}, ...]}
// 列車が信号に近づくと、routes を上から見て、停車・通過が合い（stop: 停まる駅。なければどの列車も使える）、clear の範囲にほかの列車も
// ほかの進路もないものを開く。開くと set のとおりに分岐器を切り替え、列車が着くか、通り抜けるまで、その範囲をほかの列車に渡さない。

const hit = (a, b) => a.some(([e, s0, s1]) => b.some(([f, t0, t1]) => e === f && s0 < t1 && s1 > t0));

export class Signals {
  /** onSwitch(node): 分岐器を切り替えたあとに呼ぶ */
  constructor(onSwitch = () => {}) {
    this.onSwitch = onSwitch;
    this.open = new Map(); // 列車 → [{signal, route, entered}]
    this.now = 0;
  }

  /** 列車 t が信号 g を越えてよいか。開ける進路があれば開く */
  ask(net, trains, t, g) {
    const mine = this.open.get(t) || [];
    if (mine.some((q) => q.signal === g)) return true;
    for (const r of g.routes) {
      if (r.stop ? !t.stopsAt(r.stop) : g.routes.some((q) => q.stop && t.stopsAt(q.stop))) continue;
      if (this._busy(trains, t, r)) continue;
      if (r.set.some(([n, side, e]) => String(net.nodes.get(n).sw[side]) !== e && this._over(net, trains, n, side))) continue;
      let turned = false;
      for (const [n, side, e] of r.set) {
        const node = net.nodes.get(n);
        if (node.sw[side] === e || node.hand > this.now) continue; // 手で切り替えた分岐器は、しばらくそのままにする
        node.sw[side] = e;
        turned = true;
        this.onSwitch(node);
      }
      mine.push({ signal: g, route: r, entered: false });
      this.open.set(t, mine);
      if (turned) for (const o of trains) o.route.trim(o.u - o.half, o.u + o.half);
      return true;
    }
    return false;
  }

  _busy(trains, t, r) {
    for (const o of trains) {
      if (o === t) continue;
      if (hit(r.clear, o.spans())) return true;
      for (const q of this.open.get(o) || []) if (hit(r.clear, q.route.clear)) return true;
    }
    return false;
  }

  /** 範囲 spans が、列車 t のほかの列車のために開いた進路にかかるか */
  taken(spans, t) {
    return [...this.open].some(([o, l]) => o !== t && l.some((q) => hit(q.route.clear, spans)));
  }

  /** 分岐器の上に列車がいるか */
  _over(net, trains, n, side) {
    for (const e of net.at(net.nodes.get(n), side)) {
      const z = e.a === n && e.aSide === side ? [e.id, -1, 40] : [e.id, e.length - 40, e.length + 1];
      if (trains.some((o) => hit([z], o.spans()))) return true;
    }
    return false;
  }

  /** 使い終えた進路を閉じる */
  step(trains) {
    for (const [t, list] of this.open) {
      if (!trains.includes(t)) {
        this.open.delete(t);
        continue;
      }
      const at = t.spans();
      const rest = list.filter((q) => {
        const inside = hit(q.route.clear, at);
        if (inside) q.entered = true;
        // 着いたあとは、列車そのものが範囲をふさいでいる
        return !(q.entered && (!inside || t.v < 0.01));
      });
      if (rest.length) this.open.set(t, rest);
      else this.open.delete(t);
    }
  }

  clear() {
    this.open.clear();
  }
}
