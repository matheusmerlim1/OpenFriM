"""Vento pela ABNT NBR 6123:1988 aplicado como força nas barras (arrasto), escolhendo a direção, o plano e os perfis.

Roteiro (4.2): Vk = V0·S1·S2·S3; q = 0,613·Vk² (N/m²); força de arrasto Fa = Ca·q·Ae (6.3.6/7.5.1), com Ae = área de
sombra (projeção da barra num plano perpendicular ao vento). Barras prismáticas (7.1–7.3): F = C·q·K·l·c, K da
Tabela 11 pela relação l/c (comprimento finito), Ca de barra circular pela Tabela 13 (número de Reynolds
Re = 70 000·Vk·d), Cx de barra de faces planas pela Tabela 12 (informado: depende da forma e do ângulo).

S2 = b·Fr·(z/10)^p (5.3.3) com b, p da Tabela 1 e Fr sempre o da categoria II; abaixo de 5 m vale a linha "≤ 5 m" da
Tabela 2; acima de zg, S2(zg). A carga varia com a altura: cada barra recebe trechos trapezoidais (≤ 1 m de altura).

Valores conferidos no texto da norma (Projeto Uva: dados/textos/norma-nbr-6123).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .conversor_sap import CargaBarra, Padrao

# Tabela 1: categoria → (zg m, {classe: (b, p)}); Fr da categoria II por classe
TAB1 = {"I": (250.0, {"A": (1.10, 0.06), "B": (1.11, 0.065), "C": (1.12, 0.07)}),
        "II": (300.0, {"A": (1.00, 0.085), "B": (1.00, 0.09), "C": (1.00, 0.10)}),
        "III": (350.0, {"A": (0.94, 0.10), "B": (0.94, 0.105), "C": (0.93, 0.115)}),
        "IV": (420.0, {"A": (0.86, 0.12), "B": (0.85, 0.125), "C": (0.84, 0.135)}),
        "V": (500.0, {"A": (0.74, 0.15), "B": (0.73, 0.16), "C": (0.71, 0.175)})}
FR = {"A": 1.00, "B": 0.98, "C": 0.95}
# Tabela 2, linha z ≤ 5 m
S2_ATE_5M = {"I": (1.06, 1.04, 1.01), "II": (0.94, 0.92, 0.89), "III": (0.88, 0.86, 0.82), "IV": (0.79, 0.76, 0.73),
             "V": (0.74, 0.72, 0.67)}
CATEGORIAS = {"I": "I — mar calmo, lagos, rios; superfícies lisas extensas",
              "II": "II — campo aberto plano, poucos obstáculos (cota média ≤ 1 m)",
              "III": "III — terreno plano/ondulado com obstáculos (granjas, muros; cota média 3 m)",
              "IV": "IV — obstáculos numerosos e pouco espaçados (subúrbio, zona industrial; 10 m)",
              "V": "V — obstáculos grandes, altos e próximos (centro de cidade; ≥ 25 m)"}
CLASSES = {"A": "A — maior dimensão ≤ 20 m (e vedações)", "B": "B — maior dimensão de 20 a 50 m",
           "C": "C — maior dimensão > 50 m"}
S3_GRUPOS = {"1 — ruína afeta socorro (hospitais, bombeiros, comunicações) — 1,10": 1.10,
             "2 — hotéis, residências, comércio e indústria de alta ocupação — 1,00": 1.00,
             "3 — instalações de baixa ocupação (depósitos, silos) — 0,95": 0.95,
             "4 — vedações (telhas, vidros, painéis) — 0,88": 0.88,
             "5 — temporárias / estruturas em construção — 0,83": 0.83}
# Tabela 11: fator K por l/c
K_RAZOES = (2, 5, 10, 20, 40, 50, 100)
K_TAB = {"circular_sub": (0.58, 0.62, 0.68, 0.74, 0.82, 0.87, 0.98),
         "circular_super": (0.80, 0.80, 0.82, 0.90, 0.98, 0.99, 1.0),
         "planas": (0.62, 0.66, 0.69, 0.81, 0.87, 0.90, 0.95)}
DIRECOES = {"+X": (1.0, 0.0, 0.0), "−X": (-1.0, 0.0, 0.0), "+Y": (0.0, 1.0, 0.0), "−Y": (0.0, -1.0, 0.0)}
MODOS_CA = {"nbr": "NBR 6123: faces planas Tab. 12 (Cx informado) e circulares Tab. 13 (pelo Re)",
            "n2891": "Petrobras N-2891 6.4.2 a) — elementos da ponte de tubulação: Ca = 1,8",
            "unico": "Ca único informado para todas as barras"}
FORMAS_CIRCULARES = ("Pipe", "Circle")


def s2(z: float, categoria: str, classe: str) -> float:
    """S2 na altura z (m) acima do terreno — 5.3.3 / Tabelas 1 e 2."""
    zg, cl = TAB1[categoria]
    b, p = cl[classe]
    zz = min(max(z, 5.0), zg)
    v = b * FR[classe] * (zz / 10.0) ** p
    if z <= 10.0:                                      # Tabela 2: linha "≤ 5 m" (cat. V: 0,74 até 10 m)
        v = max(v, S2_ATE_5M[categoria]["ABC".index(classe)])
    return v


def q_vento(z: float, V0: float, S1: float, categoria: str, classe: str, S3: float) -> tuple[float, float, float]:
    """(S2, Vk m/s, q N/m²) na altura z (m)."""
    S2 = s2(z, categoria, classe)
    Vk = V0 * S1 * S2 * S3
    return S2, Vk, 0.613 * Vk ** 2


def fator_k(l_c: float, tipo: str) -> float:
    """Tabela 11 (interpolação linear; l/c < 2 → valor de 2; l/c > 100 → valor de ∞ = 1,0, a favor da segurança)."""
    vals = K_TAB[tipo]
    if l_c <= K_RAZOES[0]:
        return vals[0]
    if l_c > K_RAZOES[-1]:
        return 1.0
    return float(np.interp(l_c, K_RAZOES, vals))


def ca_circular(Re: float) -> float:
    """Tabela 13 (barra circular, comprimento infinito)."""
    return 1.2 if Re < 4.2e5 else 0.6 if Re < 8.4e5 else 0.7 if Re < 2.3e6 else 0.8


@dataclass
class ParamVento:
    V0: float = 35.0                    # m/s (isopletas, Fig. 1)
    S1: float = 1.0
    categoria: str = "II"
    classe: str = "B"
    S3: float = 1.00
    cota_terreno: float = 0.0           # mm (z do modelo onde fica o terreno)
    modo_ca: str = "nbr"
    ca: float = 2.0                     # Cx das faces planas (Tab. 12) ou Ca único
    usar_k: bool = True


@dataclass
class LinhaVento:
    barra: int
    secao: str
    z: float                            # m, meio da barra acima do terreno
    S2: float
    Vk: float
    q: float                            # N/m²
    Ca: float
    K: float
    c: float                            # mm, largura exposta
    w: float                            # kN/m no meio da barra
    extra: dict = field(default_factory=dict)


def largura_exposta(m, f: int, w: np.ndarray) -> tuple[float, float, str]:
    """(c mm, sen θ, forma): largura da seção vista pelo vento e seno do ângulo entre barra e vento."""
    x1, e2, e3 = m.eixos(f)
    s = m.secoes[m.barras[f]["secao"]]
    cr = np.cross(x1, w)
    sen = float(np.linalg.norm(cr))
    forma = str(s.get("Shape", ""))
    if sen < 1e-6:
        return 0.0, 0.0, forma
    if forma in FORMAS_CIRCULARES:
        return float(s.get("t3", 0.0)), sen, forma
    p = cr / sen
    t3, t2 = float(s.get("t3", 0.0) or 0.0), float(s.get("t2", 0.0) or 0.0)
    return t3 * abs(e2 @ p) + t2 * abs(e3 @ p), sen, forma


def barras_do_plano(m, direcao: str, coord: float | None, secoes=None, tol: float = 1.0) -> list[int]:
    """Barras dos perfis escolhidos; coord = posição do plano perpendicular ao vento (x para ±X, y para ±Y) — só
    as barras contidas nele (as duas pontas). None = todas."""
    k = 0 if "X" in direcao else 1
    out = []
    for f, b in sorted(m.barras.items()):
        if secoes is not None and b["secao"] not in secoes:
            continue
        if coord is not None and not (abs(m.juntas[b["i"]][k] - coord) <= tol and
                                      abs(m.juntas[b["j"]][k] - coord) <= tol):
            continue
        out.append(f)
    return out


def planos(m, direcao: str, secoes=None) -> list[float]:
    """Posições (mm) dos planos perpendiculares ao vento que contêm barras inteiras (fachadas, pórticos…)."""
    k = 0 if "X" in direcao else 1
    vals = set()
    for b in m.barras.values():
        if secoes is not None and b["secao"] not in secoes:
            continue
        a, c = m.juntas[b["i"]][k], m.juntas[b["j"]][k]
        if abs(a - c) <= 1.0:
            vals.add(round(float(a), 1))
    return sorted(vals)


def aplicar(m, padrao: str, barras, direcao: str, par: ParamVento, substituir: bool = False) -> list[LinhaVento]:
    """Cria (ou completa) o padrão de vento com cargas distribuídas trapezoidais nas barras. Devolve o memorial."""
    w = np.array(DIRECOES[direcao], float)
    if padrao not in m.padroes:
        m.padroes[padrao] = Padrao(padrao, 0.0, tipo="Wind")
    pad = m.padroes[padrao]
    if substituir:
        pad.barras = []
    out = []
    for f in barras:
        c, sen, forma = largura_exposta(m, f, w)
        if c <= 0:
            continue
        b = m.barras[f]
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(pj - pi))
        zi, zj = (pi[2] - par.cota_terreno) / 1e3, (pj[2] - par.cota_terreno) / 1e3
        circ = forma in FORMAS_CIRCULARES
        _, Vk_m, _ = q_vento(max((zi + zj) / 2, 0), par.V0, par.S1, par.categoria, par.classe, par.S3)
        Re = 70000 * Vk_m * c / 1e3
        if par.modo_ca == "n2891":
            Ca = 1.8
        elif par.modo_ca == "unico" or not circ:
            Ca = par.ca
        else:
            Ca = ca_circular(Re)
        K = 1.0
        if par.usar_k:
            K = fator_k(L / c, ("circular_sub" if Re < 4.2e5 else "circular_super") if circ else "planas")
        n = max(1, min(10, int(math.ceil(abs(zj - zi) - 1e-9))))
        trechos = []
        for k in range(n):
            a, bb = L * k / n, L * (k + 1) / n
            za, zb = zi + (zj - zi) * k / n, zi + (zj - zi) * (k + 1) / n
            qa = q_vento(max(za, 0), par.V0, par.S1, par.categoria, par.classe, par.S3)[2]
            qb = q_vento(max(zb, 0), par.V0, par.S1, par.categoria, par.classe, par.S3)[2]
            fat = Ca * K * c / 1e3 * sen / 1e3                  # N/m² × m → N/m → N/mm
            trechos.append((a, bb, qa * fat, qb * fat))
        pad.barras.append(CargaBarra(f, w.copy(), trechos))
        zm = max((zi + zj) / 2, 0)
        S2, Vk, q = q_vento(zm, par.V0, par.S1, par.categoria, par.classe, par.S3)
        out.append(LinhaVento(f, b["secao"], zm, S2, Vk, q, Ca, K, c, Ca * K * q * c / 1e3 * sen / 1e3,
                              {"Re": Re, "sen": sen, "L": L}))
    return out


def nome_padrao(direcao: str) -> str:
    """VENTO_NBR6123_Xpos / _Xneg / _Ypos / _Yneg (sem + ou −: a fórmula das combinações usa esses sinais)."""
    return f"VENTO_NBR6123_{direcao[1]}{'pos' if direcao[0] == '+' else 'neg'}"
