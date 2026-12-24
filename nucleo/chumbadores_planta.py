"""Planta das bases com os chumbadores (24/dez, pedido "os rótulos se sobrepõem e ficam ilegíveis"): no lugar da
isométrica com um rótulo longo por apoio, a planta (X–Y) do modelo com UM rótulo curto por grupo de apoios no
ressalto comum ou por apoio sozinho — "CT1 (A) — 0,19": nome, letra da configuração (nucleo/chumbadores_croqui) e
razão adotada —, cada rótulo afastado dos outros e dos apoios, ligado ao ponto por uma linha de chamada. O texto
completo de cada letra vai numa tabela ao lado (memória). Geometria pura, em pontos tipográficos (pt, 1/72"); a
pintura é de nucleo/memoria_calculo/secao_chumbador_fig.

layout(m, res, cfgs, medir): {"W", "H", "escala", "linhas" [(p0, p1) pt das barras em planta], "apoios"
[{"p", "e", "cor"}], "rotulos" [{"texto", "ancora", "caixa" (x0, y0, x1, y1), "chamada" (p0, p1), "cor"}]};
medir(texto) = (largura, altura) pt do texto na fonte usada."""
from __future__ import annotations

import math

import numpy as np

LARGURA = 440.0             # pt (≈ 15,5 cm)
ALTURA_MIN, ALTURA_MAX = 220.0, 560.0
MARGEM = 70.0               # pt em volta do modelo para os rótulos
FOLGA = 3.0                 # pt entre caixas
VERDE, VERMELHO = "#2e7d32", "#c62828"


def _br(v: float) -> str:
    return f"{v:.3f}".replace(".", ",")              # como nas tabelas da memória


def itens(res: list[dict], cfgs: list[dict]) -> list[dict]:
    """Um rótulo por grupo ou apoio sozinho: {"texto", "juntas", "razao"}."""
    out = []
    for c in cfgs:
        for u in c["unidades"]:
            nome = u["grupo"] or u["apoios"][0]
            out.append({"texto": f"{nome} ({c['letra']}) — {_br(u['razao'])}", "juntas": u["juntas"],
                        "razao": u["razao"]})
    return out


def _sobrepoe(a, b, folga=FOLGA) -> bool:
    return not (a[2] + folga <= b[0] or b[2] + folga <= a[0] or a[3] + folga <= b[1] or b[3] + folga <= a[1])


def _area(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(w, 0.0) * max(h, 0.0)


def _perto(caixa, p) -> tuple[float, float]:
    """Ponto da caixa mais perto de p (fim da linha de chamada)."""
    return (min(max(p[0], caixa[0]), caixa[2]), min(max(p[1], caixa[1]), caixa[3]))


def posicionar(ancoras: list, tamanhos: list, W: float, H: float, obstaculos: list | None = None) -> list:
    """Caixas (x0, y0, x1, y1) sem sobreposição: para cada rótulo (os de mais vizinhos primeiro), candidatos em 16
    direções e raios crescentes a partir da âncora, preferindo sair para fora do centro do desenho; vale o 1º que não
    cruza nenhuma caixa já posta, nenhum obstáculo (apoios) e fica dentro de W × H; sem nenhum, o de menor área
    sobreposta."""
    obst = list(obstaculos or [])
    n = len(ancoras)
    if not n:
        return []
    A = np.asarray(ancoras, float)
    cen = A.mean(axis=0)
    viz = [int((np.hypot(*(A - a).T) < 60).sum()) for a in A]
    ordem = sorted(range(n), key=lambda i: (-viz[i], i))
    caixas: list = [None] * n
    for i in ordem:
        a, (w, h) = A[i], tamanhos[i]
        sai = math.atan2(a[1] - cen[1], a[0] - cen[0]) if np.hypot(*(a - cen)) > 1 else math.pi / 2
        angs = sorted((2 * math.pi * k / 16 for k in range(16)),
                      key=lambda t: abs(math.remainder(t - sai, 2 * math.pi)))
        melhor, pena = None, math.inf
        for raio in (14, 24, 36, 52, 72, 96, 125, 160, 200, 250):
            for t in angs:
                cx, cy = a[0] + raio * math.cos(t), a[1] + raio * math.sin(t)
                cx += w / 2 * (1 if math.cos(t) > 0.3 else -1 if math.cos(t) < -0.3 else 0) * 0.9
                cy += h / 2 * (1 if math.sin(t) > 0.3 else -1 if math.sin(t) < -0.3 else 0) * 0.9
                cx = min(max(cx, w / 2 + 2), W - w / 2 - 2)
                cy = min(max(cy, h / 2 + 2), H - h / 2 - 2)
                cx_ = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                outros = [c for c in caixas if c is not None] + obst
                p = sum(_area(cx_, c) + (1e-3 if _sobrepoe(cx_, c) else 0) for c in outros)
                if p == 0:
                    melhor, pena = cx_, 0
                    break
                if p < pena:
                    melhor, pena = cx_, p
            if pena == 0:
                break
        caixas[i] = melhor
    return caixas


def _transformar(m, res: list[dict]):
    """(função mm → pt, W, H, escala pt/mm) da planta do modelo inteiro com a margem dos rótulos."""
    xy = np.array([m.juntas[j][:2] for j in m.juntas], float) if m.juntas else np.zeros((1, 2))
    x0, y0 = xy.min(axis=0)
    x1, y1 = xy.max(axis=0)
    dx, dy = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    W = LARGURA
    s = (W - 2 * MARGEM) / dx
    H = dy * s + 2 * MARGEM
    if H > ALTURA_MAX:
        s = (ALTURA_MAX - 2 * MARGEM) / dy
        H = ALTURA_MAX
    H = max(H, ALTURA_MIN)
    ox = (W - dx * s) / 2 - x0 * s
    oy = (H - dy * s) / 2 - y0 * s
    return (lambda p: (float(p[0]) * s + ox, float(p[1]) * s + oy)), W, H, s


def layout(m, res: list[dict], cfgs: list[dict], medir) -> dict:
    """Desenho da planta das bases em pt (ver o cabeçalho do módulo)."""
    T, W, H, s = _transformar(m, res)
    linhas = []
    for b in m.barras.values():
        if b.get("i") in m.juntas and b.get("j") in m.juntas:
            p, q = T(m.juntas[b["i"]]), T(m.juntas[b["j"]])
            if math.hypot(p[0] - q[0], p[1] - q[1]) > 0.5:
                linhas.append((p, q))
    from nucleo import chumbadores_geom as G
    apoios = []
    por_junta = {r["junta"]: r for r in res}
    for j, r in por_junta.items():
        if j in m.juntas:
            ch = r["ch"]
            e = "ressalto" if G.ressalto(ch) else "laje" if G.laje(ch) else "placa"
            apoios.append({"p": T(m.juntas[j]), "e": e, "cor": VERDE if r["razao"] <= 1.0 else VERMELHO})
    its = [it for it in itens(res, cfgs) if all(j in m.juntas for j in it["juntas"])]
    anc = [tuple(np.mean([T(m.juntas[j]) for j in it["juntas"]], axis=0)) for it in its]
    tams = [tuple(v + 2 * 2.5 for v in medir(it["texto"])) for it in its]
    obst = [(a["p"][0] - 4, a["p"][1] - 4, a["p"][0] + 4, a["p"][1] + 4) for a in apoios]
    caixas = posicionar(anc, tams, W, H, obst)
    rot = [{"texto": it["texto"], "ancora": a, "caixa": c, "chamada": (a, _perto(c, a)),
            "cor": VERDE if it["razao"] <= 1.0 else VERMELHO} for it, a, c in zip(its, anc, caixas)]
    return {"W": W, "H": H, "escala": s, "linhas": linhas, "apoios": apoios, "rotulos": rot}
