/* Vista 3D em canvas: projeção paralela, Z para cima (eixos do SAP2000). Sem biblioteca. */
export class Vista {
  constructor(tela, aoClicar) {
    this.tela = tela;
    this.g = tela.getContext('2d');
    this.aoClicar = aoClicar;
    this.linhas = []; this.faixas = []; this.textos = []; this.apoios = []; this.nos = [];
    this.orientar('iso');
    this.zoom = 1; this.dx = 0; this.dy = 0; this.centro = [0, 0, 0]; this.raio = 1;
    this._eventos();
    new ResizeObserver(() => this.desenhar()).observe(tela);
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => this.desenhar());
  }

  orientar(nome) {
    [this.giro, this.incl] = { iso: [-55, 25], frente: [-90, 0], direita: [0, 0], cima: [-90, 89.9] }[nome];
    this.zoom = 1; this.dx = this.dy = 0;
    this.desenhar();
  }

  enquadrar(pontos) {
    const mi = [Infinity, Infinity, Infinity], ma = [-Infinity, -Infinity, -Infinity];
    for (const p of pontos) for (let k = 0; k < 3; k++) { mi[k] = Math.min(mi[k], p[k]); ma[k] = Math.max(ma[k], p[k]); }
    this.centro = mi.map((x, k) => (x + ma[k]) / 2);
    this.raio = Math.max(1, ...pontos.map((p) => Math.hypot(...p.map((x, k) => x - this.centro[k]))));
    this.caixa = pontos;
  }

  _base() {
    const a = this.giro * Math.PI / 180, b = this.incl * Math.PI / 180;
    const olho = [Math.cos(b) * Math.cos(a), Math.cos(b) * Math.sin(a), Math.sin(b)];
    const dir = [-Math.sin(a), Math.cos(a), 0];
    const cima = [olho[1] * dir[2] - olho[2] * dir[1], olho[2] * dir[0] - olho[0] * dir[2], olho[0] * dir[1] - olho[1] * dir[0]];
    this.dir = dir; this.cima = cima;
    /* escala que faz o modelo caber nesta orientação */
    const W = this.tela.clientWidth, H = this.tela.clientHeight;
    let mx = 1, my = 1;
    for (const p of this.caixa || []) {
      const q = p.map((x, k) => x - this.centro[k]);
      mx = Math.max(mx, Math.abs(q[0] * dir[0] + q[1] * dir[1]));
      my = Math.max(my, Math.abs(q[0] * cima[0] + q[1] * cima[1] + q[2] * cima[2]));
    }
    this.esc = Math.min((W / 2 - 46) / mx, (H / 2 - 46) / my, 60 * Math.min(W, H) / this.raio) * this.zoom;
    this.W = W; this.H = H;
  }

  px(p) {
    const q = [p[0] - this.centro[0], p[1] - this.centro[1], p[2] - this.centro[2]];
    const { dir, cima, esc } = this;
    return [this.W / 2 + this.dx + (q[0] * dir[0] + q[1] * dir[1]) * esc,
      this.H / 2 + this.dy - (q[0] * cima[0] + q[1] * cima[1] + q[2] * cima[2]) * esc];
  }

  desenhar() {
    const { tela, g } = this, r = devicePixelRatio || 1;
    if (!tela.clientWidth) return;
    tela.width = tela.clientWidth * r; tela.height = tela.clientHeight * r;
    g.setTransform(r, 0, 0, r, 0, 0);
    this._base();
    const css = getComputedStyle(tela), cor = (n) => css.getPropertyValue(n).trim() || n;
    const C = (c) => (c.startsWith('--') ? cor(c) : c);
    g.lineCap = 'round';
    for (const f of this.faixas) {
      g.beginPath();
      f.pontos.forEach((p, k) => g[k ? 'lineTo' : 'moveTo'](...this.px(p)));
      g.closePath();
      g.globalAlpha = 0.45; g.fillStyle = C(f.cor); g.fill();
      g.globalAlpha = 1; g.strokeStyle = C(f.cor); g.lineWidth = 0.8; g.stroke();
    }
    for (const l of this.linhas) {
      g.beginPath();
      l.pontos.forEach((p, k) => g[k ? 'lineTo' : 'moveTo'](...this.px(p)));
      g.strokeStyle = C(l.cor); g.lineWidth = l.larg || 3;
      g.setLineDash(l.traco || []); g.stroke(); g.setLineDash([]);
    }
    g.strokeStyle = cor('--apoio'); g.lineWidth = 1.6;
    for (const a of this.apoios) {
      const [x, y] = this.px(a.p);
      g.beginPath();
      if (a.engaste) { g.rect(x - 7, y, 14, 7); } else { g.moveTo(x, y); g.lineTo(x - 7, y + 11); g.lineTo(x + 7, y + 11); g.closePath(); }
      g.stroke();
    }
    g.fillStyle = cor('--texto');
    for (const p of this.nos) { const [x, y] = this.px(p); g.fillRect(x - 1.5, y - 1.5, 3, 3); }
    g.font = '12px "Segoe UI", system-ui, sans-serif'; g.textAlign = 'center';
    const ocupados = [];
    for (const t of this.textos) {
      const [x, y] = this.px(t.p), w = g.measureText(t.t).width / 2 + 3;
      if (ocupados.some((o) => Math.abs(o[0] - x) < o[2] + w && Math.abs(o[1] - y) < 14)) continue;
      ocupados.push([x, y, w]);
      g.lineWidth = 3; g.strokeStyle = cor('--vista'); g.strokeText(t.t, x, y - 5);
      g.fillStyle = cor('--texto'); g.fillText(t.t, x, y - 5);
    }
    this._eixos(cor);
  }

  _eixos(cor) {
    const g = this.g, o = [34, this.H - 34];
    g.textAlign = 'center'; g.lineWidth = 2;
    for (const [v, c, n] of [[[1, 0, 0], '--eixo-x', 'X'], [[0, 1, 0], '--eixo-y', 'Y'], [[0, 0, 1], '--eixo-z', 'Z']]) {
      const x = v[0] * this.dir[0] + v[1] * this.dir[1], y = -(v[0] * this.cima[0] + v[1] * this.cima[1] + v[2] * this.cima[2]);
      if (Math.hypot(x, y) < 0.05) continue;
      g.strokeStyle = g.fillStyle = cor(c);
      g.beginPath(); g.moveTo(...o); g.lineTo(o[0] + 22 * x, o[1] + 22 * y); g.stroke();
      g.fillText(n, o[0] + 30 * x, o[1] + 30 * y + 4);
    }
  }

  barraEm(x, y) {
    let melhor = null, dmin = 12;
    for (const l of this.linhas) {
      if (l.barra == null) continue;
      for (let k = 1; k < l.pontos.length; k++) {
        const a = this.px(l.pontos[k - 1]), b = this.px(l.pontos[k]);
        const ux = b[0] - a[0], uy = b[1] - a[1], q = ux * ux + uy * uy;
        const t = q ? Math.max(0, Math.min(1, ((x - a[0]) * ux + (y - a[1]) * uy) / q)) : 0;
        const d = Math.hypot(x - a[0] - t * ux, y - a[1] - t * uy);
        if (d < dmin) { dmin = d; melhor = l.barra; }
      }
    }
    return melhor;
  }

  _zoom(f, x = this.W / 2, y = this.H / 2) {
    const z = Math.max(0.2, Math.min(30, this.zoom * f)), k = z / this.zoom;
    this.dx = x - this.W / 2 - (x - this.W / 2 - this.dx) * k;
    this.dy = y - this.H / 2 - (y - this.H / 2 - this.dy) * k;
    this.zoom = z; this.desenhar();
  }

  _girar(dx, dy) {
    this.giro -= dx; this.incl = Math.max(-89.9, Math.min(89.9, this.incl + dy));
    this.desenhar();
  }

  _eventos() {
    const t = this.tela, dedos = new Map();
    let andou = 0;
    t.addEventListener('pointerdown', (e) => { t.setPointerCapture(e.pointerId); dedos.set(e.pointerId, [e.offsetX, e.offsetY]); if (dedos.size === 1) andou = 0; });
    t.addEventListener('pointermove', (e) => {
      const a = dedos.get(e.pointerId);
      if (!a) return;
      const n = [e.offsetX, e.offsetY], dx = n[0] - a[0], dy = n[1] - a[1];
      andou += Math.abs(dx) + Math.abs(dy);
      if (dedos.size === 2) {                                     // pinça: zoom e mover
        const outro = [...dedos].find(([id]) => id !== e.pointerId)[1];
        const d0 = Math.hypot(a[0] - outro[0], a[1] - outro[1]) || 1, d1 = Math.hypot(n[0] - outro[0], n[1] - outro[1]);
        this.dx += dx / 2; this.dy += dy / 2;
        this._zoom(d1 / d0, (n[0] + outro[0]) / 2, (n[1] + outro[1]) / 2);
      } else if (e.ctrlKey || e.shiftKey || e.buttons === 2) { this.dx += dx; this.dy += dy; this.desenhar(); } else if (andou > 4) this._girar(dx * 0.4, dy * 0.4);
      dedos.set(e.pointerId, n);
    });
    const fim = (e) => {
      if (dedos.delete(e.pointerId) && e.type === 'pointerup' && andou <= 4 && !dedos.size) this.aoClicar(this.barraEm(e.offsetX, e.offsetY));
    };
    t.addEventListener('pointerup', fim);
    t.addEventListener('pointercancel', fim);
    t.addEventListener('contextmenu', (e) => e.preventDefault());
    t.addEventListener('wheel', (e) => { e.preventDefault(); this._zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.offsetX, e.offsetY); }, { passive: false });
    t.addEventListener('dblclick', () => { this.zoom = 1; this.dx = this.dy = 0; this.desenhar(); });
    t.addEventListener('keydown', (e) => {
      const f = { ArrowLeft: () => this._girar(-8, 0), ArrowRight: () => this._girar(8, 0), ArrowUp: () => this._girar(0, 8), ArrowDown: () => this._girar(0, -8), '+': () => this._zoom(1.2), '=': () => this._zoom(1.2), '-': () => this._zoom(1 / 1.2), 0: () => this.orientar('iso') }[e.key];
      if (f && !e.ctrlKey) { e.preventDefault(); f(); }
    });
  }
}
