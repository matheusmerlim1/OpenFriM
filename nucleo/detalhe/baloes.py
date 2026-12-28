"""Balões numerados da lista de corte (como o Auto Balão do SOLIDWORKS): um por item, apontando uma barra do item.

Posições no papel relativas ao centro da vista (mm): ponta = meio da barra escolhida; o balão vai para fora da vista,
no lado (esquerdo, direito, de cima, de baixo) por onde a barra está mais perto da borda, e os balões de cada lado
são espaçados para não se cobrirem. Para cada item a barra escolhida é a mais de fora (linha de chamada curta e
sem cruzar o desenho), evitando pontas amontoadas no mesmo lugar."""
from __future__ import annotations

D_BALAO = 7.0              # mm: diâmetro
H_TXT = 3.0                # mm: texto do número
AFAST = 8.0                # mm: do contorno da vista até o centro dos balões
ESPACO = D_BALAO + 1.0     # mm entre centros vizinhos no mesmo lado


def _lado(x, y, hw, hh) -> str:
    fx, fy = abs(x) / max(hw, 1e-9), abs(y) / max(hh, 1e-9)
    if fx >= fy:
        return "d" if x >= 0 else "e"
    return "c" if y >= 0 else "b"


def _espacar(vals: list[float], passo: float) -> list[float]:
    """Mesma ordem, distância mínima `passo`, deslocando o grupo o mínimo (empurra para frente e recentra)."""
    if not vals:
        return []
    out = [vals[0]]
    for v in vals[1:]:
        out.append(max(v, out[-1] + passo))
    desvio = (sum(out) - sum(vals)) / len(vals)
    return [v - desvio for v in out]


def automaticos(itens, meio_local: dict, hw: float, hh: float) -> list[dict]:
    """itens: [(número, chave, [barras])]; meio_local: barra → (x, y) no papel, relativo ao centro da vista;
    hw, hh: meia largura/altura da vista no papel. → [{"chave", "numero", "barra", "ponta", "pos"}]."""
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
    lados: dict = {"e": [], "d": [], "c": [], "b": []}
    for e in esc:
        lados[_lado(e[3][0], e[3][1], hw, hh)].append(e)
    out = []
    for ld, lst in lados.items():
        vert = ld in ("e", "d")
        lst.sort(key=lambda e: (e[3][1] if vert else e[3][0], e[0]))
        coords = _espacar([e[3][1] if vert else e[3][0] for e in lst], ESPACO)
        for e, c in zip(lst, coords):
            if vert:
                pos = ((hw + AFAST) * (1 if ld == "d" else -1), c)
            else:
                pos = (c, (hh + AFAST) * (1 if ld == "c" else -1))
            out.append({"chave": e[1], "numero": e[0], "barra": e[2], "ponta": tuple(map(float, e[3])),
                        "pos": tuple(map(float, pos))})
    out.sort(key=lambda b: b["numero"])
    return out
