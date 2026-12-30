"""Balões numerados da lista de corte (como o Auto Balão do SOLIDWORKS): um por item, apontando uma barra do item.

Posições no papel relativas ao centro da vista (mm): ponta = meio da barra escolhida; o balão vai para fora da vista,
no lado (esquerdo, direito, de cima, de baixo) por onde a barra está mais perto da borda, e os balões de cada lado
são espaçados para não se cobrirem. Para cada item a barra escolhida é a mais de fora (linha de chamada curta e
sem cruzar o desenho), evitando pontas amontoadas no mesmo lugar. Cada lado tem uma faixa (os de cima/baixo param
antes dos cantos) e uma capacidade: lado cheio manda o balão para o seguinte mais perto; os balões ficam sempre na
faixa (nunca se cobrem nem invadem o título). Depois, as linhas de chamada que se cruzam (ou passam por cima de
outro balão) trocam de balão entre si enquanto a troca diminuir os cruzamentos."""
from __future__ import annotations

import numpy as np

D_BALAO = 7.0              # mm: diâmetro
H_TXT = 3.0                # mm: texto do número
AFAST = 8.0                # mm: do contorno da vista até o centro dos balões
ESPACO = D_BALAO + 1.0     # mm entre centros vizinhos no mesmo lado


def _espacar(vals: list[float], passo: float) -> list[float]:
    """Mesma ordem, distância mínima `passo`, deslocando o grupo o mínimo (empurra para frente e recentra)."""
    if not vals:
        return []
    out = [vals[0]]
    for v in vals[1:]:
        out.append(max(v, out[-1] + passo))
    desvio = (sum(out) - sum(vals)) / len(vals)
    return [v - desvio for v in out]


def automaticos(itens, meio_local: dict, hw: float, hh: float, eixos_local: dict | None = None) -> list[dict]:
    """itens: [(número, chave, [barras])]; meio_local: barra → (x, y) no papel, relativo ao centro da vista;
    hw, hh: meia largura/altura da vista no papel; eixos_local (opcional): barra → (ponta i, ponta j) no papel —
    a linha que passaria por cima de outro balão pode apontar outro ponto da barra.
    → [{"chave", "numero", "barra", "ponta", "pos"}]."""
    esc, usados = [], []

    def nota(f):
        x, y = meio_local[f]
        fora = max(abs(x) / max(hw, 1e-9), abs(y) / max(hh, 1e-9))           # 1 = na borda da vista
        perto = sum(1 for u in usados if abs(u[0] - x) + abs(u[1] - y) < 4 * D_BALAO)
        return fora - 0.35 * perto
    for num, chave, barras in sorted(itens, key=lambda it: len(it[2])):     # poucas barras escolhem antes
        bs = [f for f in barras if f in meio_local]
        if not bs:
            continue
        f = max(bs[:400], key=nota)
        usados.append(meio_local[f])
        esc.append((num, chave, f, meio_local[f]))
    cands = {num: [f for f in barras if f in meio_local][:400] for num, _c, barras in itens}
    out = []
    for ld, lst in _repartir(esc, hw, hh).items():
        vert = ld in ("e", "d")
        lo, hi = _faixa(ld, hw, hh)
        lst.sort(key=lambda e: (e[3][1] if vert else e[3][0], e[0]))
        coords = _encaixar(_espacar([e[3][1] if vert else e[3][0] for e in lst], ESPACO), lo, hi)
        for e, c in zip(lst, coords):
            if vert:
                pos = ((hw + AFAST) * (1 if ld == "d" else -1), c)
            else:
                pos = (c, (hh + AFAST) * (1 if ld == "c" else -1))
            out.append({"chave": e[1], "numero": e[0], "barra": e[2], "ponta": tuple(map(float, e[3])),
                        "pos": tuple(map(float, pos))})
    for _ in range(3):
        if not descruzar(out):
            break
        _outra_barra(out, cands, meio_local, eixos_local or {})
    out.sort(key=lambda b: b["numero"])
    return out


def _pontos(f, meio_local: dict, eixos_local: dict):
    """Pontos da barra f que um balão pode apontar: o meio e, com o eixo conhecido, outros pontos ao longo dela."""
    yield meio_local[f]
    if f in eixos_local:
        a, b = np.asarray(eixos_local[f][0], float), np.asarray(eixos_local[f][1], float)
        for t in (0.3, 0.7, 0.15, 0.85):
            yield tuple(a + t * (b - a))


def _ruins(P, Q) -> int:
    return int(sum(_linha(P, Q, i)[i + 1:].sum() for i in range(len(P))))


def _outra_barra(bs: list, cands: dict, meio_local: dict, eixos_local: dict) -> None:
    """Linha que ainda passa por cima de outro balão (pontas amontoadas): o balão aponta OUTRO ponto da barra ou
    OUTRA barra do mesmo item (como o usuário faria); as melhores tentativas são descruzadas de novo e ficam só se
    os pares ruins da vista toda diminuem."""
    P = np.array([b["ponta"] for b in bs], float)
    Q = np.array([b["pos"] for b in bs], float)
    total = _ruins(P, Q)
    for i in range(len(bs)):
        if not total or not _linha(P, Q, i).any():
            continue
        provas = []
        for f, p in ((f, p) for f in cands.get(bs[i]["numero"], []) for p in _pontos(f, meio_local, eixos_local)):
            P2 = P.copy()
            P2[i] = p
            ruim, cruz = _linha(P2, Q, i), _linha(P2, Q, i, True)
            provas.append((int((ruim & ~cruz).sum()), int(cruz.sum()), len(provas), f, P2))
        for _r, _c, _k, f, P2 in sorted(provas, key=lambda t: t[:3])[:10]:
            Q2 = Q.copy()
            _descruzar_linhas(P2, Q2)
            _trocas_amplas(P2, Q2)
            t = _ruins(P2, Q2)
            if t < total:
                P, Q, total = P2, Q2, t
                bs[i]["barra"] = f
                break
    for b, p, q in zip(bs, P, Q):
        b["ponta"], b["pos"] = (float(p[0]), float(p[1])), (float(q[0]), float(q[1]))


def _faixa(ld: str, hw: float, hh: float) -> tuple[float, float]:
    """Trecho do lado onde cabem centros de balão: os laterais vão de canto a canto; os de cima/baixo param um
    espaço antes dos cantos (nunca cobrem o balão do canto do lado vizinho)."""
    if ld in ("e", "d"):
        return -(hh + AFAST), hh + AFAST
    return -(hw + AFAST - ESPACO), hw + AFAST - ESPACO


def _capacidade(ld, hw, hh) -> int:
    lo, hi = _faixa(ld, hw, hh)
    return 0 if hi < lo else int((hi - lo) // ESPACO) + 1


def _repartir(esc: list, hw: float, hh: float) -> dict:
    """Lado de cada balão: o mais perto da ponta; lado cheio manda para o seguinte mais perto com lugar; sem lugar
    em nenhum, o balão não sai (o usuário põe com o Autobalão) — nunca saem da faixa nem se cobrem."""
    cap = {ld: _capacidade(ld, hw, hh) for ld in "edcb"}
    lados: dict = {ld: [] for ld in "edcb"}

    def notas(e):
        x, y = e[3]
        fx, fy = x / max(hw, 1e-9), y / max(hh, 1e-9)
        return {"d": fx, "e": -fx, "c": fy, "b": -fy}
    for e in sorted(esc, key=lambda e: -max(notas(e).values())):     # os mais de fora escolhem antes
        for ld, _n in sorted(notas(e).items(), key=lambda kv: -kv[1]):
            if len(lados[ld]) < cap[ld]:
                lados[ld].append(e)
                break
    return lados


def _encaixar(vals: list[float], lo: float, hi: float) -> list[float]:
    """Desloca (ou, se não couber, distribui por igual) os valores espaçados para dentro de [lo, hi]."""
    if not vals:
        return []
    if vals[-1] - vals[0] > hi - lo:
        n = len(vals)
        return [lo + (hi - lo) * k / max(n - 1, 1) for k in range(n)] if n > 1 else [(lo + hi) / 2]
    d = max(0.0, lo - vals[0]) - max(0.0, vals[-1] - hi)
    return [v + d for v in vals]


def _dist_seg(P, Q, c):
    """Distância de cada segmento P[k]→Q[k] ao ponto c (vetorizado)."""
    d = Q - P
    t = np.clip(((c - P) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0.0, 1.0)
    return np.hypot(*(P + t[:, None] * d - c).T)


def _linha(P, Q, i, so_cruz: bool = False):
    """Pares ruins do balão i com todos: linhas que se cruzam, a dele por cima de outro balão ou outra por cima dele
    (so_cruz: só as que se cruzam)."""
    a, b = P[i], Q[i]

    def lado(o, s_, t_):
        return (s_[..., 0] - o[..., 0]) * (t_[..., 1] - o[..., 1]) - (s_[..., 1] - o[..., 1]) * (t_[..., 0] - o[..., 0])
    cr = (lado(a, b, P) * lado(a, b, Q) < -1e-9) & (lado(P, Q, a) * lado(P, Q, b) < -1e-9)
    if so_cruz:
        cr[i] = False
        return cr
    r = D_BALAO / 2
    so = np.hypot(*_proj(a, b, Q).T) < r                       # a linha i passa por cima do balão j
    so |= _dist_seg(P, Q, b) < r                                # a linha j passa por cima do balão i
    out = cr | so
    out[i] = False
    return out


def _proj(a, b, C):
    d = b - a
    t = np.clip(((C - a) @ d) / max(float(d @ d), 1e-12), 0.0, 1.0)
    return a + t[:, None] * d - C


def _comp(P, Q, i, j) -> float:
    return float(np.hypot(*(Q[i] - P[i])) + np.hypot(*(Q[j] - P[j])))


def _descruzar_linhas(P, Q) -> None:
    """2-opt: troca os balões de cada par de linhas que se cruzam; cada troca encurta a soma das linhas (desigualdade
    triangular), então termina — e sem nenhum cruzamento."""
    n = len(P)
    for _ in range(n * n + 10):
        par = None
        for i in range(n):
            js = np.nonzero(_linha(P, Q, i, True))[0]
            if len(js):
                par = (i, int(js[0]))
                break
        if par is None:
            return
        Q[list(par)] = Q[list(par[::-1])]


def _trocas_amplas(P, Q) -> None:
    """Linha que ainda passa por cima de um balão: tenta trocar o lugar dela com o de QUALQUER outro balão (não só o
    do par) e aceita a troca que diminui os pares ruins sem criar cruzamento."""
    n = len(P)
    for _ in range(n):
        M = np.array([_linha(P, Q, i) for i in range(n)])
        M = M | M.T
        ruins = [i for i in range(n) if M[i].any()]
        if not ruins:
            return
        melhor = None
        for i in ruins:
            for k in range(n):
                if k == i:
                    continue
                antes = int(M[i].sum() + M[k].sum() - M[i, k])
                Q[[i, k]] = Q[[k, i]]
                ri, rk = _linha(P, Q, i), _linha(P, Q, k)
                ri[k] = rk[i] = ri[k] or rk[i]
                ganho = antes - int(ri.sum() + rk.sum() - ri[k])
                if ganho > 0 and not (_linha(P, Q, i, True).any() or _linha(P, Q, k, True).any()):
                    if melhor is None or ganho > melhor[0]:
                        melhor = (ganho, i, k)
                Q[[i, k]] = Q[[k, i]]
        if melhor is None:
            return
        _g, i, k = melhor
        Q[[i, k]] = Q[[k, i]]


def descruzar(bs: list, voltas: int = 0) -> int:
    """Troca os lugares (pos) de pares de balões com linhas que se cruzam ou passam por cima do outro quando a troca
    diminui os pares ruins em volta deles; → pares ruins que sobraram."""
    n = len(bs)
    if n < 2:
        return 0
    P = np.array([b["ponta"] for b in bs], float)
    Q = np.array([b["pos"] for b in bs], float)
    _descruzar_linhas(P, Q)
    M = np.array([_linha(P, Q, i) for i in range(n)])
    M = M | M.T
    for _ in range(voltas or 4 * n):
        melhorou = False
        for i, j in zip(*np.nonzero(np.triu(M, 1))):
            if not M[i, j]:
                continue
            antes = int(M[i].sum() + M[j].sum() - M[i, j])
            la = _comp(P, Q, i, j)
            Q[[i, j]] = Q[[j, i]]
            ri, rj = _linha(P, Q, i), _linha(P, Q, j)
            ri[j] = rj[i] = ri[j] or rj[i]
            depois = int(ri.sum() + rj.sum() - ri[j])
            cruza = _linha(P, Q, i, True).any() or _linha(P, Q, j, True).any()
            if cruza:
                Q[[i, j]] = Q[[j, i]]
            elif depois < antes or (depois == antes and _comp(P, Q, i, j) < la - 1e-6):   # 2-opt: encurta
                for k, r in ((i, ri), (j, rj)):
                    M[k, :] = r
                    M[:, k] = r
                melhorou = True
            else:
                Q[[i, j]] = Q[[j, i]]
        if not melhorou:
            break
    _descruzar_linhas(P, Q)
    _trocas_amplas(P, Q)
    for b, q in zip(bs, Q):
        b["pos"] = (float(q[0]), float(q[1]))
    return int(sum(_linha(P, Q, i)[i + 1:].sum() for i in range(n)))
