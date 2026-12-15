"""Andaime tubo-braçadeira: o retângulo em planta vira uma grade de vãos (vão máximo no comprimento e na largura) que
sobe em níveis — montantes em cada nó da grade, longarinas (no comprimento) e travessas (na largura) em cada nível,
diagonais nas faces externas e, se pedido, em planta. Tubo padrão Ø48,3 × 3,2 mm; o tamanho do tubo é ajustável e
uma linha pode ter 1, 2 ou 3 tubos juntos (feixe: uma barra com área e inércias somadas).

Segmentos (a, b, papel) com papel em "montante", "longarina", "travessa", "diagonal" ou "planta"."""
from __future__ import annotations

import math

import numpy as np

TUBO_D, TUBO_T = 48.3, 3.2
PAPEIS = ("montante", "longarina", "travessa", "diagonal", "planta")
DIAGONAIS = {"zigue": "Zigue-zague (uma por vão, alternando)", "x": "X (duas por vão)", "nenhum": "Sem diagonais"}
FACES = {"todas": "Todas as faces externas", "longas": "Só as faces compridas (fachada)",
         "pontas": "Só as cabeceiras (faces curtas)"}
PLANTA = {"nenhum": "Sem diagonal em planta", "extremos": "Na base e no topo", "todos": "Em todos os níveis"}
_SOMAR = ("Area", "I33", "I22", "TorsConst", "AS2", "AS3", "S33", "S22", "Z33", "Z22")


def secao_tubo(m, D: float = TUBO_D, t: float = TUBO_T, n: int = 1, material: str | None = None) -> str:
    """Seção do tubo Ø D × t (mm); n > 1 = feixe de n tubos juntos (área e inércias somadas, sem ação conjunta —
    cada tubo flete sozinho). Cria no modelo se preciso e devolve o nome."""
    from nucleo.modelador import garantir_material, material_padrao, secao_parametrica
    if D <= 0 or t <= 0 or 2 * t > D:
        raise ValueError(f"tubo Ø{D:g} × {t:g} mm inválido (parede de 0 até metade do diâmetro)")
    n = max(1, int(n))
    mat = material or material_padrao(m)
    garantir_material(m, mat)
    nome = f"TUBO {D:g}x{t:g}" + (f" x{n}" if n > 1 else "") + (f"-{material}" if material else "")
    if nome not in m.secoes:
        s = secao_parametrica(nome, "Pipe", mat, D, tw=t)
        if n > 1:
            for k in _SOMAR:
                if k in s:
                    s[k] = float(s[k]) * n
            s["Tubos"] = n
        m.secoes[nome] = s
    return nome


def chave(a, b) -> str:
    """Identidade de um tubo pela posição das pontas (mm inteiros, ordem fixa) — sobrevive a refazer a estrutura."""
    pa, pb = (tuple(int(round(float(v))) for v in p) for p in (a, b))
    p, q = sorted((pa, pb))
    return "_".join(map(str, p)) + "/" + "_".join(map(str, q))


def pontas_da_chave(k: str) -> tuple[np.ndarray, np.ndarray]:
    a, b = k.split("/")
    return tuple(np.array([float(x) for x in s.split("_")]) for s in (a, b))


def _normal(c0) -> np.ndarray:
    ctr = c0.mean(axis=0)
    nrm = np.zeros(3)
    for i in range(len(c0)):
        nrm += np.cross(c0[i] - ctr, c0[(i + 1) % len(c0)] - ctr)
    if np.linalg.norm(nrm) < 1e-9:
        raise ValueError("os cantos do andaime estão alinhados")
    nrm /= np.linalg.norm(nrm)
    return -nrm if (nrm[2] < -1e-9 or (abs(nrm[2]) <= 1e-9 and nrm[0] + nrm[1] < 0)) else nrm


def grade(cantos, altura: float, nivel: float = 2000.0, vao_c: float = 2500.0, vao_l: float = 1200.0,
          diagonais: str = "zigue", faces: str = "todas", planta: str = "nenhum", base: bool = True) -> list:
    """Andaime sobre o retângulo `cantos` (4 cantos na ordem do contorno). O lado comprido é dividido em vãos de no
    máximo vao_c, o curto em no máximo vao_l; a altura em níveis de no máximo `nivel`. base: longarinas e travessas
    também no pé (rodapé de travamento)."""
    c0 = np.asarray(cantos, float)
    if len(c0) != 4:
        raise ValueError("o andaime precisa de um RETÂNGULO (contorno fechado de 4 lados)")
    O, U, V = c0[0], c0[1] - c0[0], c0[3] - c0[0]
    if np.linalg.norm(V) > np.linalg.norm(U):                  # U = lado comprido (longarinas)
        U, V = V, U
    N = _normal(c0) * altura
    nl = max(1, math.ceil(np.linalg.norm(U) / vao_c - 1e-9))
    nw = max(1, math.ceil(np.linalg.norm(V) / vao_l - 1e-9))
    nk = max(1, math.ceil(altura / nivel - 1e-9))

    def G(i, j, k):
        return O + U * i / nl + V * j / nw + N * k / nk
    segs = [(G(i, j, k), G(i, j, k + 1), "montante") for i in range(nl + 1) for j in range(nw + 1) for k in range(nk)]
    ks = range(0 if base else 1, nk + 1)
    segs += [(G(i, j, k), G(i + 1, j, k), "longarina") for k in ks for j in range(nw + 1) for i in range(nl)]
    segs += [(G(i, j, k), G(i, j + 1, k), "travessa") for k in ks for i in range(nl + 1) for j in range(nw)]
    if diagonais != "nenhum":
        paineis = []                                            # (canto de baixo 1, canto de baixo 2) de cada vão
        if faces in ("todas", "longas"):
            paineis += [((i, j), (i + 1, j)) for j in (0, nw) for i in range(nl)]
        if faces in ("todas", "pontas"):
            paineis += [((i, j), (i, j + 1)) for i in (0, nl) for j in range(nw)]
        for n_p, ((i1, j1), (i2, j2)) in enumerate(paineis):
            for k in range(nk):
                if diagonais == "x":
                    segs += [(G(i1, j1, k), G(i2, j2, k + 1), "diagonal"), (G(i2, j2, k), G(i1, j1, k + 1), "diagonal")]
                elif (n_p + k) % 2 == 0:
                    segs.append((G(i1, j1, k), G(i2, j2, k + 1), "diagonal"))
                else:
                    segs.append((G(i2, j2, k), G(i1, j1, k + 1), "diagonal"))
    if planta != "nenhum":
        for k in (range(nk + 1) if planta == "todos" else (0, nk)):
            for i in range(nl):                                 # uma diagonal por vão, alternando
                for j in range(nw):
                    segs.append((G(i, j, k), G(i + 1, j + 1, k), "planta") if (i + j) % 2 == 0 else
                                (G(i, j + 1, k), G(i + 1, j, k), "planta"))
    return segs


def pes(segs) -> list[np.ndarray]:
    """Pé de cada montante (início que não é fim de outro montante)."""
    ini = [np.asarray(a) for a, _, p in segs if p == "montante"]
    fim = [np.asarray(b) for _, b, p in segs if p == "montante"]
    return [a for a in ini if not any(np.linalg.norm(a - b) <= 1.0 for b in fim)]
