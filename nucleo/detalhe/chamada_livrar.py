"""Lugar final das chamadas dos rótulos do detalhe (rodada 8b, 29/dez; geometria em nucleo/detalhe/chamada_livre):
livrar(v, rots, sols, ocup, angs) tira a seta de perto de nó, canto, arco e outra seta e a chamada de cima de outra
peça (outro ponto do meio da peça, troca com outro rótulo, vaga acima/abaixo da coluna) — só quando a nota melhora.
A mesma vista com as mesmas anotações sai do cache (o empacotamento das folhas refaz o detalhe várias vezes)."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe.chamada_livre import (casco, cascos, cantos, cantos_pernas, cruza_pecas, dentro, dist_segs,
                                          encerrada, nos, outras, perto, por_dentro)


def _caixas_rot(c) -> list:
    """Caixas do texto do rótulo (coluna à direita: texto depois do ponto; à esquerda: antes)."""
    from nucleo.detalhe import detalhe_lugar as DL
    x, y = c["pos"]
    al, dx = ("db", -5.0) if x < 0 else ("eb", 5.0)
    return [DL.caixa_texto(x + dx, y + 1.0 - k * DL.ESP_LINHA, t, al, 2.5)
            for k, t in enumerate(str(c["texto"]).split("\n"))]


class _Ctx:
    """O que não muda enquanto os rótulos trocam de lugar."""

    def __init__(self, v, rots, sols, ocup, angs=()):
        from nucleo.detalhe import detalhe_lugar as DL
        from nucleo.detalhe.detalhe_rota import _arestas
        self.v, self.rots, self.sols = v, rots, sols
        self.S = DL.segs_geo(v)
        self.N, self.K = nos(v), np.concatenate([cantos(v), cantos_pernas(v, angs)])
        self.A = np.asarray(getattr(v, "linhas_ang", None) or (), float).reshape(-1, 2, 2)
        self.ls = [(tuple(s["ponta"]), tuple(s["pos"])) for s in sols if s.get("pos") is not None] + \
            [(tuple(x), tuple(s["pos"])) for s in sols if s.get("pos") is not None for x in s.get("pontas2") or ()]
        meus = [r for c in rots if c.get("pos") is not None for r in _caixas_rot(c)]   # os rótulos mudam de lugar
        self.cx = [r for r in ocup or () if not any(abs(r.x - m.x) + abs(r.y - m.y) < 0.05 for m in meus)]
        self.cx += [DL.caixa_solda(s["pos"][0], s["pos"][1], 1.0 if s["pos"][0] >= s["ponta"][0] else -1.0,
                                   s.get("tip")) for s in sols if s.get("pos") is not None]
        self.cx += list(getattr(v, "caixas_ang", None) or ())       # texto dos ângulos (arco_livre.marcar)
        R = np.asarray([(r.x, r.y, r.x2, r.y2) for r in self.cx], float).reshape(-1, 4)
        self.R = R
        self.RS = np.stack([R[:, [0, 1, 2, 1]], R[:, [2, 1, 2, 3]], R[:, [2, 3, 0, 3]], R[:, [0, 3, 0, 1]]],
                           axis=1).reshape(-1, 2, 2) if len(R) else np.zeros((0, 2, 2))
        rp = float(getattr(v, "circulo", None) or 0.0) / v.escala or max(v.meia)
        self.rp, self.raio = rp, (rp if getattr(v, "circulo", None) else rp * 1e3)
        fs = {f for c in rots if c.get("barra") in v.geo.barras for f in [c["barra"]] + list(c.get("outras") or ())
              if f in v.geo.barras}
        self.O = {f: outras(v, f) for f in fs}
        self.P = {f: casco(v, f) for f in fs}
        self.Q = {f: cascos(v, f) for f in fs}
        self.own = {f: _arestas(v, f) for f in fs}
        self.enc = {f: encerrada(v, f) for f in fs}
        self.pts = {f: self._candidatos(f) for f in fs}
        self._livre: dict = {}
        fixos = [tuple(x) for x in getattr(v, "evitar_pontas", None) or ()] + [tuple(x) for x in self.K] + \
            [tuple(x) for s in sols if s.get("ponta") is not None for x in [s["ponta"]] + list(s.get("pontas2") or ())]
        self.H = {f: np.asarray([tuple(n) for n in self.N if not dentro(n, self.P[f], 0.0)] + fixos,
                                float).reshape(-1, 2) for f in fs}

    def _candidatos(self, f) -> list:
        from nucleo.detalhe import detalhe_lugar as DL
        from nucleo.detalhe.detalhe_rota import _ao_longo
        from nucleo.detalhe.conferir_detalhe import MEIO_TOL, _param
        ps = DL._pontos_barra(self.v, f, self.raio)
        ps = ps + [p for p in _ao_longo(self.own[f], 0.85 * self.raio)
               if MEIO_TOL[0] + 0.02 <= _param(self.v, f, p[0])[0] <= MEIO_TOL[1] - 0.02]
        return ps

    def custo(self, c, p, q=None, teto=None) -> tuple | None:
        """Na ordem de gravidade: (cruza chamada, corre sobre a linha, cruza peça/nó, seta perto — de nó, canto,
        ângulo, outra seta ou sobre a aresta de outra peça —, cruza ângulo/símbolo, rente/cruza a própria). Com teto: None assim que o começo já for pior que ele."""
        from nucleo.detalhe import detalhe_lugar as DL
        from nucleo.detalhe.detalhe_rota import rasante, sobre_linha
        f = c["barra"]
        q = c["pos"] if q is None else q
        outros = self.ls + [(tuple(o["ponta"]), tuple(o["pos"])) for o in self.rots
                            if o is not c and o.get("pos") is not None]

        def termos():
            yield (int(DL.cruzamentos(p, q, outros).sum()) if outros else 0) + self.caixas(p, q)   # nem texto/solda
            yield sobre_linha(p, q, self.S)
            n2 = cruza_pecas(self.v, c, p, q, self.O[f], self.N, self.P[f], self.Q[f])
            H = np.concatenate([self.H[f], np.asarray([tuple(o["ponta"]) for o in self.rots if o is not c
                                                        and o.get("ponta") is not None], float).reshape(-1, 2)])
            n3 = perto(p, (H, self.A)) + int(len(self.O[f]) > 0 and dist_segs(p, self.O[f]).min() < 0.3)
            yield from (n3, n2) if self.enc[f] else (n2, n3)    # peça dentro de outra: cruzar é inevitável
            yield int(DL.cruzamentos(p, q, self.A).any()) if len(self.A) else 0
            yield rasante(p, q, self.S) + DL.corre_sobre(p, q, self.S, DL.TOL_ROT) + \
                int(DL.cruzamentos(p, q, self.own[f]).any())
        k: tuple = ()
        for x in termos():
            k += (x,)
            if teto is not None and k > teto[:len(k)]:
                return None
        return k

    def caixas(self, p, q) -> int:
        """Quantos textos/símbolos (self.cx) a chamada p→q atravessa (= seg_ret em todos, de uma vez)."""
        from nucleo.detalhe import detalhe_lugar as DL
        if not len(self.R):
            return 0
        x = DL.cruzamentos(p, q, self.RS).reshape(-1, 4).any(1)
        for a in (p, q):
            x |= (self.R[:, 0] <= a[0]) & (a[0] <= self.R[:, 2]) & (self.R[:, 1] <= a[1]) & (a[1] <= self.R[:, 3])
        return int(x.sum())

    def texto(self, c) -> int:
        """Outras chamadas passando pelo texto do rótulo c."""
        from nucleo.detalhe import detalhe_lugar as DL
        rs = _caixas_rot(c)
        ls = self.ls + [(tuple(o["ponta"]), tuple(o["pos"])) for o in self.rots if o is not c and o.get("pos")]
        return sum(DL.seg_ret(a, b, r) for a, b in ls for r in rs)

    def nota(self) -> tuple:
        cs = [c for c in self.rots if c.get("barra") in self.pts and c.get("pos") is not None]
        k = [self.custo(c, c["ponta"]) for c in cs]
        t = sum(self.texto(c) for c in cs)
        return (sum(x[0] for x in k) + t,) + tuple(sum(x[i] for x in k) for i in range(1, 5))

    def escolher(self, c) -> None:
        """O melhor ponto da peça: 1 em cada 3 candidatos e, depois, os vizinhos do melhor (o mesmo resultado na
        prática, 3 × menos contas)."""
        q, ps = c["pos"], self.pts[c["barra"]]
        melhor = None

        def ver(ids):
            nonlocal melhor
            for i in ids:
                p, dm = ps[i]
                k = self.custo(c, p, teto=None if melhor is None else melhor[0])
                if k is None:
                    continue
                k += (round(dm, 2), float(np.hypot(q[0] - p[0], q[1] - p[1])))
                if melhor is None or k < melhor[0]:
                    melhor = (k, p, i)
        ver(range(0, len(ps), 3))
        if melhor is not None:
            i = melhor[2]
            ver([j for j in range(i - 2, i + 3) if 0 <= j < len(ps) and j % 3])
            if any(melhor[0][:6]):        # 30/dez (basket E): o ponto limpo podia estar entre os pulados
                ver([j for j in range(len(ps)) if j % 3 and abs(j - i) > 2])
            c["ponta"] = melhor[1]

    def livre(self, c) -> bool:
        """Há rota sem cruzar outra peça (nem passar por dentro dela) da peça de c até a coluna dele: a mesma x, na
        altura da coluna (2 vagas acima e abaixo dela, dentro da faixa)."""
        from nucleo.detalhe import detalhe_lugar as DL
        f, x = c["barra"], float(c["pos"][0])
        ch = (f, x < 0)
        if ch not in self._livre:
            col = [o["pos"][1] for o in self.rots if o.get("pos") is not None and (o["pos"][0] < 0) == (x < 0)]
            y0, y1 = max(-self.rp, min(col) - 2 * DL.ESP_ROT), min(self.rp, max(col) + 2 * DL.ESP_ROT)
            ys = np.arange(y0, y1 + 1e-9, DL.ESP_ROT / 2)
            self._livre[ch] = not self.enc[f] and any(
                not DL.cruzamentos(p, (x, y), self.O[f]).any() and not por_dentro(p, (x, y), self.Q[f])
                for p, _d in self.pts[f][::2] for y in ys)
        return self._livre[ch]


def _chave(v, rots, sols, ocup, angs) -> tuple:
    """A mesma vista com as mesmas anotações (o empacotamento refaz o detalhe várias vezes): o mesmo resultado."""
    def r(x):
        return tuple(round(float(a), 3) for a in np.asarray(x, float).ravel())
    g = v.geo
    return (v.escala, v.cx, v.cy, getattr(v, "circulo", None), r(g.eixos), r(g.contorno), tuple(map(str, g.barras)),
            tuple((str(c.get("barra")), str(c["texto"]), r(c["ponta"]), r(c.get("pos") or ()),
                   tuple(map(str, c.get("outras") or ()))) for c in rots),
            tuple((r(c["ponta"]), r(c.get("pos") or ()), r(c.get("pontas2") or ())) for c in sols),
            tuple((r(c["pts"]), c.get("lado"), str(c.get("txt_fora"))) for c in angs if c.get("tipo") == "dang"),
            tuple((round(q.x, 3), round(q.y, 3), round(q.w, 3), round(q.h, 3)) for q in ocup or ()),
            r(getattr(v, "evitar_pontas", None) or ()), r(getattr(v, "linhas_ang", None) or ()))


_CACHE: dict = {}


def livrar(v, rots: list, sols: list, ocup=None, angs=()) -> None:
    """Último passo dos rótulos do detalhe: a chamada que cruza outra peça/um nó ou tem a seta perto de nó, canto,
    arco de ângulo ou outra seta vai para outro ponto do meio da peça; se não der, troca de lugar com outro rótulo
    (mesma altura de texto) ou vai para uma vaga acima/abaixo da coluna — só quando a nota (cruzamentos de chamadas,
    peças/nós, setas perto, sobre a linha, sobre ângulo/símbolo) melhora."""
    cs = [c for c in rots if c.get("barra") in v.geo.barras and c.get("pos") is not None]
    if not cs:
        return
    k = _chave(v, rots, sols, ocup, angs)
    if k in _CACHE:
        r, sq = _CACHE[k]
        for c, (p, q, f) in zip(rots, r):
            c["ponta"], c["pos"], c["barra"] = p, q, f
        for s, q in zip(sols, sq):
            if q is not None and s.get("pos") is not None and tuple(q) != tuple(s["pos"]):
                _trocar_caixa(ocup, s, q)
        return
    _livrar(v, rots, sols, ocup, angs, cs)
    if len(_CACHE) > 256:
        _CACHE.clear()
    _CACHE[k] = ([(c.get("ponta"), c.get("pos"), c.get("barra")) for c in rots], [s.get("pos") for s in sols])


def _livrar(v, rots, sols, ocup, angs, cs) -> None:
    X = _Ctx(v, rots, sols, ocup, angs)
    atual = X.nota()

    def ruim(c):
        k = X.custo(c, c["ponta"])
        if X.enc[c["barra"]]:
            return k[1] or k[2]
        return k[0] or k[1] or k[3] or (k[2] and X.livre(c))   # nem sobre texto nem cruzando outra chamada (CT H)

    def tenta(mudar, desfazer, aceita=None) -> bool:
        nonlocal atual
        mudar()
        n = X.nota()
        if n[0] <= atual[0] and n < atual and (aceita is None or aceita()):
            atual = n
            return True
        desfazer()
        return False
    for c in cs:
        if ruim(c):
            antes = c["ponta"]
            tenta(lambda: X.escolher(c), lambda: c.__setitem__("ponta", antes))
    for c in cs:                     # 30/dez (basket E): outra peça do mesmo item, do lado livre do nó
        for g in c.get("outras") or () if ruim(c) else ():
            antes = (c["barra"], c["ponta"])

            def outra(g=g):
                c["barra"] = g
                X.escolher(c)
            if tenta(outra, lambda: (c.__setitem__("barra", antes[0]), c.__setitem__("ponta", antes[1]))):
                break
    for c in cs:
        if not ruim(c):
            continue
        for o in cs:
            if o is c or str(o["texto"]).count("\n") != str(c["texto"]).count("\n") \
                    or (o["pos"][0] < 0) != (c["pos"][0] < 0):
                continue
            antes = (c["pos"], o["pos"], c["ponta"], o["ponta"])

            def troca():
                c["pos"], o["pos"] = o["pos"], c["pos"]
                X.escolher(c)
                X.escolher(o)

            def volta():
                c["pos"], o["pos"], c["ponta"], o["ponta"] = antes
            if tenta(troca, volta):
                break
    for c in cs:
        if ruim(c):
            _vaga(X, c, cs, tenta, lambda: not ruim(c)) or _vaga(X, c, cs, tenta) or _empurrar(X, c, cs, tenta)
    if any(X.custo(c, c["ponta"])[0] for c in cs):
        _solda_mais_longe(v, rots, sols, ocup, angs, cs, X)


def _solda_mais_longe(v, rots, sols, ocup, angs, cs, X) -> None:
    """30/dez (CT H: o "Item 29" só chega ao perfil cruzando a seta da solda, que sobe por dentro do vão do nó): o
    símbolo da solda anda ao longo da própria seta (os comprimentos de detalhe_lugar.L_SOLDA) e as chamadas ruins
    escolhem de novo o ponto da peça — fica quando a nota melhora sem o símbolo nem a seta cruzarem peça."""
    from nucleo.detalhe import detalhe_lugar as DL
    S = DL.segs_geo(v)

    def defeitos(s) -> int:
        return DL.ret_segs(DL.caixa_solda(s["pos"][0], s["pos"][1], 1.0 if s["pos"][0] >= s["ponta"][0] else -1.0,
                                          s.get("tip")), S) + int(DL.cruzamentos(s["ponta"], s["pos"], S).sum())
    velhas = [DL.caixa_solda(s["pos"][0], s["pos"][1], 1.0 if s["pos"][0] >= s["ponta"][0] else -1.0, s.get("tip"))
              for s in sols if s.get("pos") is not None]
    oc = [r for r in ocup or () if not any(abs(r.x - q.x) + abs(r.y - q.y) < 0.05 for q in velhas)]
    atual = X.nota()
    for s in [s for s in sols if s.get("pos") is not None and not s.get("pontas2")]:
        p, q0 = np.asarray(s["ponta"], float), tuple(s["pos"])
        u = np.asarray(q0, float) - p
        L0 = float(np.hypot(*u))
        if L0 < 1e-6:
            continue
        d0 = defeitos(s)
        for L in sorted(DL.L_SOLDA, key=lambda L: abs(L - L0)):
            if abs(L - L0) < 0.1:
                continue
            antes = [(o, o["ponta"], o["pos"]) for o in cs]
            s["pos"] = tuple(p + u / L0 * L)
            Y = _Ctx(v, rots, sols, oc, angs)
            for o in cs:
                if any(Y.custo(o, o["ponta"])[:4]):
                    Y.escolher(o)
            nY = [Y.nota()]

            def tentaY(mudar, desfazer, aceita=None, Y=Y, nY=nY) -> bool:
                mudar()
                n = Y.nota()
                if n < nY[0] and (aceita is None or aceita()):
                    nY[0] = n
                    return True
                desfazer()
                return False
            for o in cs:                               # e a chamada que ainda cruza: outra vaga da coluna
                if Y.custo(o, o["ponta"])[0]:
                    _vaga(Y, o, cs, tentaY)
            n = Y.nota()
            if defeitos(s) <= d0 and n[0] <= atual[0] and n < atual:
                novo, s["pos"] = s["pos"], q0
                _trocar_caixa(ocup, s, novo)           # o lugar novo do símbolo no lugar do velho
                return
            s["pos"] = q0
            for o, x, y in antes:
                o["ponta"], o["pos"] = x, y


def _vaga(X, c, cs, tenta, aceita=None) -> bool:
    """Uma vaga acima/abaixo da coluna do rótulo c (dentro da faixa do círculo); com aceita, só a que a satisfaz
    (30/dez, basket C: a 1ª vaga que melhorava ainda deixava a chamada cruzando o montante; a seguinte, limpa)."""
    from nucleo.detalhe import detalhe_lugar as DL
    col = [o for o in cs if (o["pos"][0] < 0) == (c["pos"][0] < 0)]
    ys = [o["pos"][1] for o in col]
    yb = min(o["pos"][1] - str(o["texto"]).count("\n") * DL.ESP_LINHA for o in col)
    nl = str(c["texto"]).count("\n")
    cand = [max(ys) + (k + nl) * DL.ESP_ROT for k in range(1, 7)] + [yb - (k + nl) * DL.ESP_ROT for k in range(1, 7)]
    for y in sorted(cand, key=lambda y: abs(y - c["pos"][1])):
        if abs(y) > X.rp:
            continue
        antes = (c["pos"], c["ponta"])

        def muda():
            c["pos"] = (c["pos"][0], y)
            X.escolher(c)

        def volta():
            c["pos"], c["ponta"] = antes
        if tenta(muda, volta, aceita):
            return True
    return False


def _empurrar(X, c, cs, tenta) -> bool:
    """30/dez (galpão E: os "Itens 8, 10" apontam a aba do U de topo; a chamada, rasa, corria sobre a aresta de cima
    e a vaga acima da coluna cruzava a do "Item 9"): o rótulo c e os da coluna além dele (acima ou abaixo) andam
    juntos k vagas — a ordem da coluna não muda, a chamada fica mais inclinada."""
    from nucleo.detalhe import detalhe_lugar as DL
    for k in range(1, 4):
        for sg in (1.0, -1.0):
            grupo = [o for o in cs if (o["pos"][0] < 0) == (c["pos"][0] < 0)
                     and sg * (o["pos"][1] - c["pos"][1]) >= 0]
            dy = sg * k * DL.ESP_ROT
            if any(abs(o["pos"][1] + dy) > X.rp for o in grupo):
                continue
            antes = [(o, o["pos"], o["ponta"]) for o in grupo]

            def muda():
                for o in grupo:
                    o["pos"] = (o["pos"][0], o["pos"][1] + dy)
                for o in grupo:
                    X.escolher(o)

            def volta():
                for o, q, p in antes:
                    o["pos"], o["ponta"] = q, p
            if tenta(muda, volta):
                return True
    return False


def _trocar_caixa(ocup, s, q) -> None:
    """O símbolo da solda s vai para q; a caixa dele em ocup também."""
    from nucleo.detalhe import detalhe_lugar as DL

    def cx(x):
        return DL.caixa_solda(x[0], x[1], 1.0 if x[0] >= s["ponta"][0] else -1.0, s.get("tip"))
    if ocup is not None:
        v = cx(s["pos"])
        ocup[:] = [r for r in ocup if abs(r.x - v.x) + abs(r.y - v.y) >= 0.05] + [cx(q)]
    s["pos"] = tuple(q)
