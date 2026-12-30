"""Lugar das anotações automáticas da vista de detalhe (nucleo/detalhe/detalhe_auto) sem nada cruzado.

No papel, relativo ao centro da vista:
- ângulo: o arco cresce até o texto não cair sobre as barras nem sobre outro texto;
- rótulo "Item N": a ponta é o ponto da barra (dentro do círculo) que dá a chamada mais curta até a coluna à
  direita, sem passar por cima dos textos; os rótulos seguem a altura da ponta (de cima para baixo) e as linhas que
  ainda se cruzarem trocam de lugar (2-opt dos balões);
- solda: o símbolo fica junto da junta, no maior vão entre as barras que chegam nela (fora delas), com seta curta;
  entre as posições candidatas fica a que não cruza barra, chamada nem texto; soldas iguais e vizinhas viram um
  símbolo só com várias setas ("pontas2")."""
from __future__ import annotations

import math

import numpy as np

from nucleo.detalhe import formatos as F

H_TXT = 2.5
JUNTAR = 15.0              # mm do papel: soldas iguais mais perto que isso = um símbolo com 2 setas
ESP_ROT = 5.0
ESP_LINHA = 4.5                             # mm: linha a mais de um rótulo (chamadas.H_TXT × 1,5)
R_ANG = (7.0, 10.0, 13.0, 17.0, 22.0)
TOL_ROT = 1.0                               # chamada de rótulo quase sobre a linha (mm) também conta
R_EXTRA = (28.0, 34.0, 40.0)                # só no detalhe, se couber no círculo
L_SOLDA = (9.0, 13.0, 18.0, 24.0)


def segs_geo(v) -> np.ndarray:
    """Linhas desenhadas da vista (eixos, contornos e bordas dos blocos de concreto), (n, 2, 2) no papel relativo ao
    centro."""
    e = np.asarray(v.geo.eixos, float).reshape(-1, 2, 2)
    c = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    bl = [np.stack([np.asarray(P, float), np.roll(np.asarray(P, float), -1, axis=0)], axis=1)
          for P in (getattr(v.geo, "blocos", None) or ()) if len(P) >= 2]
    return (np.concatenate([e, c] + bl) - [v.cx, v.cy]) / v.escala


def _lado(o, s, t):
    return (s[..., 0] - o[..., 0]) * (t[..., 1] - o[..., 1]) - (s[..., 1] - o[..., 1]) * (t[..., 0] - o[..., 0])


def cruzamentos(p, q, S) -> np.ndarray:
    """Quais segmentos S (n, 2, 2) o segmento p→q cruza (cruzamento próprio)."""
    S = np.asarray(S, float).reshape(-1, 2, 2)
    if not len(S):
        return np.zeros(0, bool)
    p, q = np.asarray(p, float), np.asarray(q, float)
    a, b = S[:, 0], S[:, 1]
    return (_lado(p, q, a) * _lado(p, q, b) < -1e-9) & (_lado(a, b, p) * _lado(a, b, q) < -1e-9)


def seg_ret(p, q, r: F.Ret) -> bool:
    """O segmento p→q passa pelo retângulo r."""
    if r.contem(F.Ret(min(p[0], q[0]), min(p[1], q[1]), abs(q[0] - p[0]), abs(q[1] - p[1])), tol=0.0):
        return True
    bordas = [[(r.x, r.y), (r.x2, r.y)], [(r.x2, r.y), (r.x2, r.y2)], [(r.x2, r.y2), (r.x, r.y2)],
              [(r.x, r.y2), (r.x, r.y)]]
    return bool(cruzamentos(p, q, bordas).any())


def ret_segs(r: F.Ret, S) -> int:
    """Quantos segmentos S passam pelo retângulo r."""
    if not len(S):
        return 0
    lo, hi = S.min(axis=1), S.max(axis=1)
    perto = ~((hi[:, 0] < r.x) | (lo[:, 0] > r.x2) | (hi[:, 1] < r.y) | (lo[:, 1] > r.y2))
    return sum(1 for s in S[perto] if seg_ret(s[0], s[1], r))


def caixa_texto(x, y, t, al="cb", h=H_TXT) -> F.Ret:
    from nucleo.detalhe.ocupacao import caixa_texto as CT
    return CT(x, y, h, t, al, 0.0)


def angulos(cs: list, S, ocupados: list, rmax: float | None = None, polis=()) -> None:
    """Raio do arco (c["lado"]) de cada ângulo com o texto fora das barras (nem encostado: 0,3 mm) e dos outros
    textos; no detalhe (rmax = raio do círculo no papel) o arco pode ir mais longe — ângulos fechados entre
    diagonais (29/dez, detalhe da mão francesa: "34°" e "19,1°" sobre as barras), se o arco e o texto cabem nele."""
    from nucleo.detalhe import aparar as AP, arco_livre as AL
    for c in cs:
        melhor = None
        for texto, pts in [(c["texto"], c["pts"])] + list(c.pop("alts", None) or ()):   # ou com a outra referência
            o, a, b = (np.asarray(p, float) for p in pts)
            t1, t2 = math.atan2(*(a - o)[::-1]), math.atan2(*(b - o)[::-1])
            tm = t1 + ((t2 - t1 + math.pi) % (2 * math.pi) - math.pi) / 2
            for R in R_ANG + (R_EXTRA if rmax else ()):
                x, y = o[0] + (R + 3.5) * math.cos(tm), o[1] + (R + 3.5) * math.sin(tm) - 1.2
                r = caixa_texto(x, y, texto)
                if R in R_EXTRA and not (R + 8.0 < rmax or AL.no_circulo(o, R, t1, tm, r, rmax)):
                    continue
                nota = 5 * ret_segs(F.Ret(r.x - 0.3, r.y - 0.3, r.w + 0.6, r.h + 0.6), S) + \
                    10 * sum(r.cruza(q, 0.3) for q in ocupados) + 0.01 * R + \
                    AP.pena_angulo(o, R, t1, tm, r, polis)        # sobre linha (5) pior que dentro da peça (4)
                if melhor is None or nota < melhor[0]:
                    melhor = (nota, R, r, texto, pts)
        c["lado"], c["texto"], c["pts"] = melhor[1], melhor[3], melhor[4]
        ocupados.append(melhor[2])


MEIO = (0.3, 0.7)                           # trecho do meio da peça onde a chamada do rótulo aponta


def _pontos_barra(v, f, rp: float) -> list:
    """Pontos do MEIO da barra f (no eixo e nas arestas dela, entre MEIO do comprimento visível) para a ponta da
    chamada, com a distância ao meio: [(ponto, |t − 0,5|)] — a chamada aponta a peça que nomeia, nunca a ponta
    dela nem o nó que ela divide com outras."""
    k = list(v.geo.barras).index(f)
    segs = [(np.asarray(v.geo.eixos[k], float) - [v.cx, v.cy]) / v.escala]
    dono = np.asarray(getattr(v.geo, "dono", ()), int)
    if len(dono) == len(v.geo.contorno):
        cs = (np.asarray(v.geo.contorno, float)[dono == k] - [v.cx, v.cy]) / v.escala
        L0 = min(float(np.hypot(*(segs[0][1] - segs[0][0]))),                  # eixo, ou a maior aresta (peça
                 max([float(np.hypot(*(s[1] - s[0]))) for s in cs] + [0.0]))     # aparada no nó, rodada 8)
        segs += [s for s in cs if L0 < 1e-6 or float(np.hypot(*(s[1] - s[0]))) >= 0.5 * L0]   # bordas, sem tampas
    a, b = segs[0]
    d = b - a
    L2 = max(float(d @ d), 1e-12)
    out = []
    topo = L2 < 1e-6                                    # barra vista de topo: qualquer ponto do contorno da seção
    for p, q in segs[1:] if topo or len(segs) > 1 else segs:   # com contorno: só as arestas (a chamada termina na
        # parede da peça, nunca na linha de centro — 29/dez); t medido no EIXO (a aresta pode passar do trecho visível)
        for u in np.linspace(0.0, 1.0, 21):
            x = p + u * (q - p)
            t = 0.5 if topo else float((x - a) @ d / L2)
            if MEIO[0] <= t <= MEIO[1]:
                out.append((tuple(x), abs(t - 0.5)))
    return [p for p in out if math.hypot(*p[0]) < 0.9 * rp] or [p for p in out if math.hypot(*p[0]) < rp] or \
        [(tuple((p + q) / 2), 0.5) for p, q in segs[1:]] or [(tuple((a + b) / 2), 0.0)]   # aparada: o que sobrou


def _outras(v, f) -> np.ndarray:
    """Linhas (eixos e contornos) das OUTRAS peças da vista, no papel relativo ao centro."""
    k = list(v.geo.barras).index(f) if f in v.geo.barras else -1
    e = np.asarray(v.geo.eixos, float).reshape(-1, 2, 2)
    c = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(getattr(v.geo, "dono", ()), int)
    c = c[dono != k] if len(dono) == len(c) else c
    return (np.concatenate([np.delete(e, k, axis=0) if k >= 0 else e, c]) - [v.cx, v.cy]) / v.escala


def _nos_perto(p, q, juntas, tol: float = 0.8) -> int:
    """Quantas juntas (pontas de solda) a chamada p→q toca (a menos de tol mm) — também na própria ponta: o
    rótulo aponta o meio da peça, não a junta onde a seta da solda chega."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    return sum(1 for j in juntas if _dist(np.asarray(j, float), p, q) < tol)


def rotulos(v, cs: list, ocupados: list, chamadas: list, x: float | None = None, juntas=()) -> None:
    """Ponta, ordem e lugar dos rótulos (coluna à direita, em x; padrão: 8 mm além do círculo). A ponta fica no
    meio da peça (MEIO), no ponto cuja chamada não passa sobre texto nem cruza outra peça quando há rota livre."""
    from nucleo.detalhe import baloes as B
    rp = float(getattr(v, "circulo", None) or 0.0) / v.escala or max(v.meia)
    x = rp + 8.0 if x is None else x
    S = segs_geo(v)                                       # a chamada não corre sobre eixo/aresta
    raio = rp if getattr(v, "circulo", None) else rp * 1e3
    outras = {c.get("barra"): _outras(v, c["barra"]) for c in cs if c.get("barra") in v.geo.barras}
    proprias = {c.get("barra"): _arestas(v, c["barra"]) for c in cs if c.get("barra") in v.geo.barras}
    for c in cs:
        if c.get("barra") not in v.geo.barras:
            continue
        ps, O = _pontos_barra(v, c["barra"], raio), outras[c["barra"]]
        c["ponta"] = min(ps, key=lambda p: (_horiz_rets(p[0], x, ocupados),
                                             int(cruzamentos(p[0], (x, p[0][1]), O).sum())
                                             + _nos_perto(p[0], (x, p[0][1]), juntas),
                                             corre_sobre(p[0], (x, p[0][1]), S, TOL_ROT), round(p[1], 2),
                                             x - p[0][0]))[0]
    cs.sort(key=lambda c: -c["ponta"][1])
    _empilhar(cs, x, rp)
    B.descruzar(cs)
    cs.sort(key=lambda c: -c["pos"][1])                   # rótulo de 2 linhas trocado de lugar: reempilha na ordem
    _empilhar(cs, x, rp)
    _desviar_rasantes(v, cs, rp, raio, S)
    for c in cs:                                          # a linha final: sem cruzar outro rótulo nem outra peça
        if c.get("barra") not in v.geo.barras:
            continue
        ps, O = _pontos_barra(v, c["barra"], raio), outras[c["barra"]]
        ls = [[o["ponta"], o["pos"]] for o in cs if o is not c]
        c["ponta"] = min(ps, key=lambda p: ((int(cruzamentos(p[0], c["pos"], ls).sum()) if ls else 0)
                                            + _nos_perto(p[0], c["pos"], juntas),
                                            sum(seg_ret(p[0], c["pos"], r) for r in ocupados),
                                            sobre_linha(p[0], c["pos"], S),              # correr NA aresta é
                                            int(cruzamentos(p[0], c["pos"], O).sum()),   # pior que cruzar
                                            corre_sobre(p[0], c["pos"], S, TOL_ROT)      # nem rente a uma linha
                                            + rasante(p[0], c["pos"], S)                 # nem atravessa a própria
                                            + int(cruzamentos(p[0], c["pos"], proprias[c["barra"]]).any()),
                                            round(p[1], 2),
                                            math.hypot(c["pos"][0] - p[0][0], c["pos"][1] - p[0][1])))[0]
    for c in cs:
        chamadas.append((tuple(c["ponta"]), tuple(c["pos"])))
        for k, t in enumerate(str(c["texto"]).split("\n")):
            ocupados.append(caixa_texto(c["pos"][0] + 5.0, c["pos"][1] + 1.0 - k * ESP_LINHA, t, "eb", 2.5))


def _empilhar(cs: list, x: float, rp: float) -> None:
    """Posição (x, y) de cada rótulo, de cima para baixo, perto da altura média das pontas e dentro da faixa; o
    rótulo de várias linhas ocupa ESP_LINHA a mais por linha."""
    ys, y = [], 0.0
    for c in cs:
        ys.append(y)
        y -= ESP_ROT + ESP_LINHA * (len(str(c["texto"]).split("\n")) - 1)
    if cs:
        d = float(np.mean([c["ponta"][1] for c in cs]) - np.mean(ys))
        d = max(-rp - ys[-1], min(rp - ys[0], d))
        ys = [v + d for v in ys]
    for c, v in zip(cs, ys):
        c["pos"] = (x, v)


def _horiz_rets(p, x: float, rets: list) -> int:
    """Quantos retângulos a linha horizontal de p até x atravessa (= seg_ret para linha horizontal, mais rápido)."""
    a, b = min(p[0], x), max(p[0], x)
    return sum(1 for r in rets if r.y <= p[1] <= r.y2 and a <= r.x2 and r.x <= b)


def recruzar(v, rots: list, soldas: list) -> None:
    _recruzar(v, rots, soldas)
    sair_das_linhas(v, rots, soldas)                     # por último: nenhuma chamada corre sobre uma aresta
    from nucleo.detalhe.chamada_livrar import livrar
    livrar(v, rots, soldas)                              # nem cruza peça/nó, nem tem a seta junto de nó/arco/seta


def _recruzar(v, rots: list, soldas: list) -> None:
    """Rótulos cujas chamadas cruzam a seta de uma solda (posta depois deles) ou outra chamada: outro ponto do meio
    da peça e, se ainda cruzar, troca de lugar com outro rótulo (o menor nº de cruzamentos). Também troca quando
    a chamada passa sobre outra peça (29/dez: nota de inclinação na coluna empurrou o "Item 136" do skid)."""
    ls = [(tuple(c["ponta"]), tuple(c["pos"])) for c in soldas] + \
        [(tuple(x), tuple(c["pos"])) for c in soldas for x in c.get("pontas2") or ()]
    if not rots:
        return
    rp = float(getattr(v, "circulo", None) or 0.0) / v.escala or max(v.meia)
    raio = rp if getattr(v, "circulo", None) else rp * 1e3
    pts = {id(c): _pontos_barra(v, c["barra"], raio) for c in rots if c.get("barra") in v.geo.barras}
    outras = {id(c): _outras(v, c["barra"]) for c in rots if id(c) in pts}
    proprias = {id(c): _arestas(v, c["barra"]) for c in rots if id(c) in pts}
    S = segs_geo(v)

    def escolher(c):
        if id(c) not in pts:
            return
        outros = ls + [(tuple(o["ponta"]), tuple(o["pos"])) for o in rots if o is not c]
        O = outras[id(c)]
        c["ponta"] = min(pts[id(c)], key=lambda p: (int(cruzamentos(p[0], c["pos"], outros).sum()),
                                                    sobre_linha(p[0], c["pos"], S),
                                                    int(cruzamentos(p[0], c["pos"], O).sum()),
                                                    corre_sobre(p[0], c["pos"], S, TOL_ROT)
                                                    + rasante(p[0], c["pos"], S)
                                                    + int(cruzamentos(p[0], c["pos"], proprias[id(c)]).any()),
                                                    round(p[1], 2)))[0]

    def ruins():
        """Por rótulo: (cruza chamada/solda, cruza peça)."""
        tl = [(tuple(c["ponta"]), tuple(c["pos"])) for c in rots]
        return [(int(cruzamentos(p, q, ls + tl[:k] + tl[k + 1:]).sum()),
                 int(cruzamentos(p, q, outras[id(c)]).sum()) if id(c) in outras else 0)
                for k, (c, (p, q)) in enumerate(zip(rots, tl))]

    def total(r):
        return sum(a for a, _b in r), sum(b for _a, b in r)
    for c in rots:
        if cruzamentos(c["ponta"], c["pos"], ls).any():
            escolher(c)
    r = ruins()
    atual = total(r)
    for i in range(len(rots)):
        for j in range(i + 1, len(rots)):
            if not any(atual):
                return
            if not any(r[i]) and not any(r[j]) or _nlin(rots[i]) != _nlin(rots[j]):   # só quem cruza; mesma altura
                continue
            a, b = rots[i], rots[j]
            antes = (a["pos"], b["pos"], a["ponta"], b["ponta"])
            a["pos"], b["pos"] = b["pos"], a["pos"]
            escolher(a)
            escolher(b)
            rn = ruins()
            if total(rn) < atual:
                r, atual = rn, total(rn)
            else:
                a["pos"], b["pos"], a["ponta"], b["ponta"] = antes


def _nlin(c) -> int:
    return str(c.get("texto") or "").count("\n")


def _vaos(ds: list) -> list:
    """Direções dentro dos vãos entre as barras (maior vão primeiro)."""
    if not ds:
        return [np.array([0.0, 1.0]), np.array([1.0, 0.0]), np.array([-1.0, 0.0]), np.array([0.0, -1.0])]
    ts = sorted(math.atan2(d[1], d[0]) for d in ds)
    vs = []
    for k, t in enumerate(ts):
        u = ts[(k + 1) % len(ts)] + (2 * math.pi if k == len(ts) - 1 else 0.0)
        vs.append((u - t, (t + u) / 2))
    out = []
    for gap, m in sorted(vs, reverse=True):
        out += [np.array([math.cos(m + s * gap / 4), math.sin(m + s * gap / 4)]) for s in (0, 1, -1)]
    return out


def caixa_solda(x, y, s, tip: bool = False) -> F.Ret:
    """Caixa do símbolo; com "TÍP." depois da referência (29/dez: o "100 (hef)" caía sobre o "TÍP.")."""
    from nucleo.detalhe.anotacoes import REF, TRI, I
    from nucleo.detalhe.largura import largura
    w = REF + (1.0 + largura(I.t("TÍP."), 2.5) if tip else 0.0)
    return F.Ret(x if s > 0 else x - w, y - TRI - 1.0, w, TRI + 2.5)


def juntar(cs: list) -> list:
    """Soldas iguais e vizinhas: um símbolo, as outras pontas em "pontas2"."""
    out: list = []
    for c in cs:
        o = next((o for o in out if o["texto"] == c["texto"] and o.get("contorno") == c.get("contorno")
                  and math.hypot(o["ponta"][0] - c["ponta"][0], o["ponta"][1] - c["ponta"][1]) < JUNTAR), None)
        if o is None:
            out.append(c)
        else:
            o.setdefault("pontas2", []).append(tuple(c["ponta"]))
    return out


def soldas(cs: list, dirs: dict, S, ocupados: list, chamadas: list, polis=()) -> None:
    """Lugar de cada símbolo de solda junto da sua junta (dirs: id → direções das barras na junta); a seta chega
    na junta por fora das peças (polis, rodada 8), de preferência pelo vão da junta (c["lado_n"]); com c["alts"]
    (os 2 cantos da junta na face, aparar.junta) fica o canto de melhor lugar (CT K: o vão do ângulo)."""
    for c in cs:
        melhor = None
        for alt in c.pop("alts", None) or [None]:
            if alt is not None:
                c["ponta"], c["lado_n"], c["lado_c"] = alt["ponta"], alt["lado_n"], alt["lado_c"]
            n = _lugar_solda(c, alt["dirs"] if alt else dirs.get(c["id"], []), S, ocupados, chamadas, polis)
            if melhor is None or n[0] < melhor[0][0]:
                melhor = (n, alt)
        (_n, q, r), alt = melhor
        if alt is not None:
            c["ponta"], c["lado_n"], c["lado_c"] = alt["ponta"], alt["lado_n"], alt["lado_c"]
        c["pos"] = (float(q[0]), float(q[1]))
        ocupados.append(r)
        chamadas += [(tuple(c["ponta"]), c["pos"])] + [(tuple(x), c["pos"]) for x in c.get("pontas2", ())]


def _lugar_solda(c, ds, S, ocupados, chamadas, polis) -> tuple:
    """(nota, ponto do símbolo, caixa) do melhor lugar do símbolo da solda c."""
    from nucleo.detalhe import aparar as AP
    pts = [np.asarray(c["ponta"], float)] + [np.asarray(x, float) for x in c.get("pontas2", ())]
    longe = [k for k, (a, b) in enumerate(S) if min(_dist(x, a, b) for x in pts) > 1.2] if len(S) else []
    S2 = S[longe] if len(longe) else np.zeros((0, 2, 2))
    melhor = None                                        # junta na face: a outra metade da face também
    for u in _vaos(ds + ([tuple(-np.asarray(ds[1], float))] if c.get("lado_n") and len(ds) > 1 else [])):
        for L in L_SOLDA:
            q = pts[0] + u * L
            s = 1.0 if q[0] >= pts[0][0] else -1.0           # o mesmo lado de anotacoes.prims_solda
            r = caixa_solda(q[0], q[1], s, c.get("tip"))
            ruim = sum(int(cruzamentos(x, q, S2).sum()) for x in pts) + ret_segs(r, S if polis else S2)
            ruim += 10 * sum(r.cruza(o, 0.3) for o in ocupados)
            ruim += 10 * sum(seg_ret(a, b, r) for a, b in chamadas)          # símbolo sobre outra chamada
            ruim += 10 * sum(seg_ret(x, q, o) for x in pts for o in ocupados)
            ruim += 10 * sum(bool(cruzamentos(x, q, [[a, b]])[0]) or _toca(x, q, a, b)
                             for x in pts for a, b in chamadas)
            ruim += 10 * sum(corre_sobre(x, q, S) + sobre_linha(x, q, S) for x in pts)   # seta sobre aresta
            ruim += 10 * AP.seta_dentro(pts[0], q, polis) + 3 * (u @ c.get("lado_n", u) < c.get("lado_c", -1))
            if melhor is None or ruim + 0.02 * L < melhor[0]:
                melhor = (ruim + 0.02 * L, q, r)
    return melhor


def _toca(p, q, a, b, tol: float = 0.3) -> bool:
    """A seta p→q passa a menos de tol mm da chamada a→b (cruzamento quase na ponta)."""
    p, q, a, b = (np.asarray(x, float) for x in (p, q, a, b))
    if np.hypot(*(a - p)) < 1e-6:                        # a mesma junta: as chamadas saem do mesmo ponto
        return False
    return any(_dist(x, c, d) < tol for x, c, d in ((p, a, b), (q, a, b), (a, p, q), (b, p, q)))


def corre_sobre(p, q, S, tol: float = 0.4) -> int:
    """Quantas linhas S a chamada p→q acompanha por cima (no meio dela, a menos de tol mm em 3 de 4 pontos) — a
    seta da solda não corre sobre a linha de centro nem sobre a aresta de uma peça."""
    S = np.asarray(S, float).reshape(-1, 2, 2)
    if not len(S):
        return 0
    p, q = np.asarray(p, float), np.asarray(q, float)
    a, d = S[:, 0], S[:, 1] - S[:, 0]
    L2 = np.maximum((d * d).sum(1), 1e-12)
    n = np.zeros(len(S), int)
    for t in (0.3, 0.5, 0.7, 0.9):
        c = p + t * (q - p)
        u = np.clip(((c - a) * d).sum(1) / L2, 0.0, 1.0)
        n += np.hypot(*(a + u[:, None] * d - c).T) < tol
    return int((n >= 3).sum())


def _dist(c, a, b) -> float:
    d = b - a
    t = float(np.clip(((c - a) @ d) / max(float(d @ d), 1e-12), 0.0, 1.0))
    return float(np.hypot(*(a + t * d - c)))


from nucleo.detalhe.detalhe_rota import (_arestas, _desviar_rasantes, rasante, sair_das_linhas,  # noqa: E402
                                         sobre_linha)
