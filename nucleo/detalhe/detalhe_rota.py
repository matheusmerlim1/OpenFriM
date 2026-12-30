"""Rota das chamadas e setas dos detalhes (29/dez, separado de detalhe_lugar para caber em 400 linhas): a chamada
do rótulo não corre sobre nem rente a uma aresta (sobre_linha, rasante; a coluna de rótulos sobe/desce quando todas
sairiam rentes — _desviar_rasantes), não atravessa a própria peça (_arestas) e a seta da solda termina na 1ª aresta
que encontra vindo do símbolo (aparar_setas)."""
from __future__ import annotations

import numpy as np

RASANTE = 0.26               # sen 15°: a chamada sai da aresta com pelo menos 15° (29/dez: "Item 2" rente ao tubo)


def sobre_linha(p, q, S, tol: float = 0.3, minimo: float = 4.0) -> int:
    """1 se a chamada p→q passa mais de `minimo` mm por cima de uma linha S (a menos de tol mm) — 29/dez: o "Item 1"
    do detalhe D corria 12 mm sobre a aresta de baixo do tubo horizontal."""
    S = np.asarray(S, float).reshape(-1, 2, 2)
    p, q = np.asarray(p, float), np.asarray(q, float)
    L = float(np.hypot(*(q - p)))
    if not len(S) or L < minimo:
        return 0
    lo, hi = np.minimum(p, q) - tol, np.maximum(p, q) + tol
    perto = ~((S.max(axis=1) < lo).any(1) | (S.min(axis=1) > hi).any(1))
    if not perto.any():
        return 0
    S = S[perto]
    a, d = S[:, 0], S[:, 1] - S[:, 0]
    L2 = np.maximum((d * d).sum(1), 1e-12)
    c = p + np.linspace(0.0, 1.0, int(L) + 1)[:, None] * (q - p)           # 1 ponto por mm
    w = np.clip(((c[:, None, :] - a) * d).sum(2) / L2, 0.0, 1.0)
    dist = np.hypot(*(a + w[..., None] * d - c[:, None, :]).transpose(2, 0, 1))
    return int((dist < tol).sum(0).max() >= minimo)          # ao longo da MESMA linha (cruzar várias não conta)


def rasante(p, q, S, tol: float = 2.0) -> int:
    """1 se a chamada p→q corre quase paralela (< 15°) e rente (a menos de tol mm em metade dela) a uma linha S, ou
    sai paralela da linha onde começa — fica rente à peça e não se sabe o que aponta."""
    S = np.asarray(S, float).reshape(-1, 2, 2)
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = q - p
    Lu = float(np.hypot(*u))
    if not len(S) or Lu < 1e-9:
        return 0
    a, d = S[:, 0], S[:, 1] - S[:, 0]
    L2 = np.maximum((d * d).sum(1), 1e-12)
    par = np.abs(d[:, 0] * u[1] - d[:, 1] * u[0]) / (np.sqrt(L2) * Lu) < RASANTE
    if not par.any():
        return 0
    a, d, L2 = a[par], d[par], L2[par]
    n = np.zeros(len(a), int)
    for t in (0.0, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95):
        c = p + t * u
        w = np.clip(((c - a) * d).sum(1) / L2, 0.0, 1.0)
        n += np.hypot(*(a + w[:, None] * d - c).T) < (0.05 if t == 0.0 else tol)
    return int((n >= 4).any())


def _arestas(v, f) -> np.ndarray:
    """Contorno da própria peça f no papel relativo ao centro."""
    k = list(v.geo.barras).index(f)
    c = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(getattr(v.geo, "dono", ()), int)
    c = c[dono == k] if len(dono) == len(c) else c[:0]
    return (c - [v.cx, v.cy]) / v.escala


def _desviar_rasantes(v, cs: list, rp: float, raio: float, S) -> None:
    """Coluna de rótulos na altura das peças horizontais: toda chamada sairia rente a uma linha (29/dez, detalhe B do
    EC: "Item 3" correndo sob a aresta do tubo). Sobe/desce a coluna inteira (passos de ESP_ROT, dentro da faixa
    ±rp) até a menor soma de chamadas rentes."""
    bs = [c for c in cs if c.get("barra") in v.geo.barras]
    if not bs:
        return
    pts = {id(c): [p for p, _d in DL._pontos_barra(v, c["barra"], raio)][::6] for c in bs}

    def ruim(dy):
        return sum(min(2 * sobre_linha(p, (c["pos"][0], c["pos"][1] + dy), S)
                       + rasante(p, (c["pos"][0], c["pos"][1] + dy), S)
                       + DL.corre_sobre(p, (c["pos"][0], c["pos"][1] + dy), S, DL.TOL_ROT) for p in pts[id(c)])
                   for c in bs)
    r0 = ruim(0.0)
    if not r0:
        return
    ys = [c["pos"][1] for c in cs]
    melhor = (r0, 0.0)
    for k in (0.5, -0.5, 1, -1, 1.5, -1.5, 2, -2, 3, -3):
        dy = k * DL.ESP_ROT
        if max(ys) + dy > rp or min(ys) + dy < -rp:
            continue
        r = ruim(dy)
        if r < melhor[0]:
            melhor = (r, dy)
    for c in cs:
        c["pos"] = (c["pos"][0], c["pos"][1] + melhor[1])


def aparar_setas(v, cs: list) -> None:
    """A seta da solda termina na 1ª aresta de peça que encontra vindo do símbolo (29/dez, coordenador: no detalhe B
    a seta atravessava a seção do tubo até o centro do círculo) — a junta, não o nó por dentro da peça."""
    C = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    if not len(C):
        return
    C = (C - [v.cx, v.cy]) / v.escala
    for c in cs:
        q = np.asarray(c["pos"], float)
        c["ponta"] = _primeira(q, c["ponta"], C)
        if c.get("pontas2"):
            c["pontas2"] = [_primeira(q, x, C) for x in c["pontas2"]]


def _primeira(q, p, C) -> tuple:
    p = np.asarray(p, float)
    d = p - q
    a, e = C[:, 0], C[:, 1] - C[:, 0]
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    ok = np.abs(den) > 1e-12
    w = a - q
    t = np.where(ok, (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / np.where(ok, den, 1.0), np.inf)
    u = np.where(ok, (w[:, 0] * d[1] - w[:, 1] * d[0]) / np.where(ok, den, 1.0), -1.0)
    t = t[(u >= -1e-9) & (u <= 1 + 1e-9) & (t > 1e-6) & (t < 1 - 1e-6)]
    return tuple(p) if not len(t) else tuple(q + float(t.min()) * d)


def sair_das_linhas(v, rots: list, soldas: list) -> None:
    """Rótulo cuja chamada ainda corre por cima de uma aresta (29/dez: "Item 1" do detalhe D pela aresta de baixo do
    tubo horizontal, na altura do texto): outro ponto da peça com "sobre a linha" antes de tudo; se não houver,
    troca de lugar com outro rótulo quando a troca tira a chamada da linha sem cruzar mais nada."""
    S = DL.segs_geo(v)
    rp = float(getattr(v, "circulo", None) or 0.0) / v.escala or max(v.meia)
    raio = rp if getattr(v, "circulo", None) else rp * 1e3
    ls = [(tuple(c["ponta"]), tuple(c["pos"])) for c in soldas] + \
        [(tuple(x), tuple(c["pos"])) for c in soldas for x in c.get("pontas2") or ()]
    ang = list(getattr(v, "linhas_ang", None) or ())        # arco, setas e texto do ângulo (29/dez, detalhes H/J/K)
    rs = [c for c in rots if c.get("barra") in v.geo.barras and c.get("pos") is not None]
    evitar = list(getattr(v, "evitar_pontas", None) or ()) + \
        [tuple(x) for c in soldas for x in [c["ponta"]] + list(c.get("pontas2") or ())]   # setas de ângulo e solda

    def ruim(c, p=None):                          # na aresta, perto de outra seta ou sobre outra chamada
        from nucleo.detalhe.conferir_textos import na_chamada
        p = c["ponta"] if p is None else p
        ch = ls + [(tuple(o["ponta"]), tuple(o["pos"])) for o in rots if o is not c and o.get("pos") is not None]
        pts = evitar + [tuple(o["ponta"]) for o in rots if o is not c]    # nem junto da seta de outro rótulo
        return 10 * (sobre_linha(p, c["pos"], S) + _perto(p, pts) + int(any(na_chamada(p, a, b) for a, b in ch))
                     + int(any(na_chamada(a, p, c["pos"]) for a, _b in ch))) \
            + int(bool(len(ang)) and bool(DL.cruzamentos(p, c["pos"], ang).any()))   # cruzar o ângulo: o menor mal

    def escolher(c):
        outros = ls + [(tuple(o["ponta"]), tuple(o["pos"])) for o in rots if o is not c]
        O, A = DL._outras(v, c["barra"]), _arestas(v, c["barra"])
        ps = DL._pontos_barra(v, c["barra"], raio)
        if all(ruim(c, p[0]) >= 10 for p in ps):                                    # o meio visível é curto:
            from nucleo.detalhe.conferir_detalhe import MEIO_TOL, _param                # outro ponto da aresta,
            ps = ps + [p for p in _ao_longo(A, 0.85 * raio)                            # ainda longe das pontas
                       if MEIO_TOL[0] + 0.02 <= _param(v, c["barra"], p[0])[0] <= MEIO_TOL[1] - 0.02]
        c["ponta"] = min(ps,
                         key=lambda p: (ruim(c, p[0]) // 10,                 # erro; cruzar chamada; cruzar
                                        int(DL.cruzamentos(p[0], c["pos"], outros).sum()),   # peça; o ângulo
                                        int(DL.cruzamentos(p[0], c["pos"], O).sum()), ruim(c, p[0]) % 10,
                                        rasante(p[0], c["pos"], S) + int(DL.cruzamentos(p[0], c["pos"], A).any()),
                                        round(p[1], 2)))[0]
    outras = {id(c): DL._outras(v, c["barra"]) for c in rs}
    caixas = [DL.caixa_solda(c["pos"][0], c["pos"][1], 1.0 if c["pos"][0] >= c["ponta"][0] else -1.0, c.get("tip"))
              for c in soldas if c.get("pos") is not None]

    def nota():
        tl = [(tuple(c["ponta"]), tuple(c["pos"])) for c in rots]
        cz = sum(int(DL.cruzamentos(p, q, ls + tl[:k] + tl[k + 1:]).sum()) for k, (p, q) in enumerate(tl))
        pc = sum(int(DL.cruzamentos(c["ponta"], c["pos"], outras[id(c)]).sum()) for c in rs)
        cz += sum(DL.seg_ret(p, q, r) for p, q in tl for r in caixas)          # chamada sobre o símbolo da solda
        return sum(ruim(c) for c in rs), cz, pc
    atual = nota()
    for c in rs:
        if ruim(c):
            antes = c["ponta"]
            escolher(c)
            n = nota()
            if _aceita(n, atual):                              # correr na aresta é pior que cruzar peça
                atual = n
            else:
                c["ponta"] = antes
    for c in rs:
        if not atual[0] or not ruim(c):
            continue
        for o in rs:
            if o is c or str(o["texto"]).count("\n") != str(c["texto"]).count("\n"):   # trocar só de mesma altura
                continue
            antes = (c["pos"], o["pos"], c["ponta"], o["ponta"])
            c["pos"], o["pos"] = o["pos"], c["pos"]
            escolher(c)
            escolher(o)
            n = nota()
            if _aceita(n, atual):                              # correr na aresta é pior que cruzar peça
                atual = n
                break
            c["pos"], o["pos"], c["ponta"], o["ponta"] = antes
    for c in rs:                                     # ainda na linha: um lugar vago acima/abaixo da coluna
        if not atual[0] or not ruim(c):
            continue
        ys = [o["pos"][1] for o in rots if o.get("pos") is not None]
        yb = min(o["pos"][1] - str(o["texto"]).count("\n") * DL.ESP_ROT for o in rots if o.get("pos") is not None)
        nl = str(c["texto"]).count("\n")                 # abaixo da última linha do rótulo de baixo (2 linhas)
        cand = [max(ys) + (k + nl) * DL.ESP_ROT for k in range(1, 7)] + \
            [yb - (k + nl) * DL.ESP_ROT for k in range(1, 7)]
        for y in sorted(cand, key=lambda y: abs(y - c["pos"][1])):
            if abs(y) > rp:
                continue
            antes = (c["pos"], c["ponta"])
            c["pos"] = (c["pos"][0], y)
            escolher(c)
            n = nota()
            if _aceita(n, atual):
                atual = n
                break
            c["pos"], c["ponta"] = antes


def _aceita(n, atual) -> bool:
    """Troca aceita: sem mais cruzamentos de chamadas; para tirar um erro (peso 10: na aresta, sobre outra seta) pode
    cruzar peça, para só sair do arco do ângulo (peso 1) não (29/dez, galpão G: "Item 5" passou a cruzar o tubo)."""
    return n[1] <= atual[1] and (n[0] <= atual[0] - 10 or (n[0] < atual[0] and n[2] <= atual[2]))


def texto_fora_das_linhas(v, cotas: list, linhas: list) -> None:
    """Texto da cota h/v cortado por uma linha de outra anotação (29/dez, EC detalhe B: a linha do "EL +5000" no eixo
    do tubo passava pelo meio do "102" da altura do tubo) ou em cima/encostado (< 0,3 mm) de uma linha da vista —
    peça, linha de centro, círculo do detalhe (rodada 8b: "156" do basket E, "38" do CT I): o texto vai para 1/4 ou
    3/4 da cota (c["tm"]); se ainda cair numa linha, a cota sozinha (sem cadeia no mesmo alinhamento) se afasta da
    peça de 2 em 2 mm (até 8 mm), sem chegar a menos de 6 mm de outra cota paralela."""
    from nucleo.detalhe.conferir_chamadas import linhas_vista, textos_sobre
    L = linhas_vista(v)
    if len(linhas):
        L = np.concatenate([L, np.asarray(linhas, float).reshape(-1, 2, 2)])
    hv = [c for c in cotas if c.get("tipo") in ("h", "v")]
    for c in hv:
        if not textos_sobre(v, c, L):
            continue
        sozinha = not any(o is not c and o["tipo"] == c["tipo"] and o.get("lado") == c.get("lado")
                          and o.get("base") == c.get("base") and o.get("acima") == c.get("acima") for o in hv)
        lado0 = c.get("lado")
        for dl in (0.0, 2.0, 4.0, 6.0, 8.0) if sozinha and lado0 is not None else (0.0,):
            if dl:
                c["lado"] = float(lado0) + dl
                if _paralela_perto(v, c, hv):
                    continue
            for tm in (None, 0.25, 0.75, 0.2, 0.8):
                c["tm"] = tm
                if not textos_sobre(v, c, L):
                    break
            else:
                continue
            break
        else:
            c["tm"] = None
            if lado0 is not None:
                c["lado"] = lado0
        if c.get("tm") is None:
            c.pop("tm", None)


def _paralela_perto(v, c, cotas) -> bool:
    from nucleo.detalhe.conferir_detalhe import _linha, PARALELA_MIN
    a = _linha(c, v)
    for o in cotas:
        b = None if o is c else _linha(o, v)
        if a and b and a[0] == b[0] and abs(a[1] - b[1]) < PARALELA_MIN and \
                min(a[2][1], b[2][1]) - max(a[2][0], b[2][0]) > 1.0:
            return True
    return False


def _perto(p, pts, tol: float = 3.0) -> int:
    """1 se o ponto p fica a menos de tol mm de uma das pontas de seta pts (as setas se amontoam)."""
    return int(any(float(np.hypot(p[0] - q[0], p[1] - q[1])) < tol for q in pts))


def _ao_longo(A, raio: float) -> list:
    """Pontos (a cada ~1 mm) das arestas A dentro do raio, com a distância ao meio 0,5 (fica atrás dos do meio)."""
    out = []
    for a, b in np.asarray(A, float).reshape(-1, 2, 2):
        n = max(2, int(np.hypot(*(b - a))) + 1)
        out += [(tuple(a + t * (b - a)), 0.5) for t in np.linspace(0.0, 1.0, n)
                if np.hypot(*(a + t * (b - a))) < raio]
    return out


from nucleo.detalhe import detalhe_lugar as DL  # noqa: E402 — no fim: detalhe_lugar importa este módulo
