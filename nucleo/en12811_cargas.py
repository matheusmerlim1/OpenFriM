"""Padrões de carga da EN 12811-1:2003 num Andaime (pedido de 16/dez). Unidades do modelo: N, mm (1 kN/m² =
1e-3 N/mm²; kN/m = N/mm). Todos os padrões criados começam com PREFIXO — gerar de novo apaga só esses.

- plataforma (6.2.2.2): q1 do nível vira carga distribuída nas TRAVESSAS do nível (onde a plataforma apoia), com a
  largura de influência até o meio das travessas vizinhas (6.2.2.1: divisa na linha média entre montantes); gaiola
  (6.2.2.6): q1 em até 6 m² em volta do montante central e 0,75 kN/m² no resto; área parcial q2 (6.2.2.4, Fig. 5);
- carga horizontal de trabalho (6.2.3): por vão, max(2,5 % × q × área, 0,3 kN), ¼ em cada montante do vão, no nível;
- vento (6.2.7): cs·cf·q × largura projetada de cada tubo (D·sen θ, n tubos do feixe), na direção do vento, mais a
  faixa nominal (200 mm no máximo, 400 mm em serviço) na longarina/travessa da face de barlavento de cada nível;
- item içado (6.2.8): peso × 1,2 se içado por meio motorizado; 10 % do peso na horizontal se movido;
- guarda-corpo e rodapé (6.2.5): carga concentrada no meio das barras escolhidas;
- imperfeição (10.2.2.2): forças horizontais equivalentes = tan ψn × carga vertical, no mesmo lugar dela."""
from __future__ import annotations

import numpy as np

from nucleo import en12811_dados as D
from nucleo import en12811_geo as G
from nucleo.sap.constantes import DIRECOES as DIRS
from nucleo.sap.modelo_sap import CargaBarra, CargaPonto, Padrao

PREFIXO = "EN_"
BAIXO = np.array([0.0, 0.0, -1.0])
DIRECOES = ("+U", "-U", "+V", "-V")


def _barra(f: int, d, trechos) -> list[CargaBarra]:
    """Carga distribuída na direção d decomposta nos eixos com nome do SAP2000 (Gravity, X, Y, Z)."""
    return [CargaBarra(f, DIRS[k].copy(), [(a, b, c * qa, c * qb) for a, b, qa, qb in trechos]) for k, c in _comp(d)]


def _ponto(f: int, d, dist: float, P: float) -> list[CargaPonto]:
    return [CargaPonto(f, DIRS[k].copy(), dist, c * P) for k, c in _comp(d)]


def _comp(d) -> list[tuple[str, float]]:
    d = np.asarray(d, float)
    if np.allclose(d, BAIXO):
        return [("Gravity", 1.0)]
    return [(k, float(d[i])) for i, k in enumerate("XYZ") if abs(d[i]) > 1e-12]


def _padrao(m, nome: str, tipo: str) -> Padrao:
    from nucleo.linha_tempo import carga
    m.padroes[nome] = Padrao(nome, 0.0, tipo=tipo)
    carga(m, nome)
    return m.padroes[nome]


def apagar(m) -> int:
    """Tira os padrões EN_ e as combinações ENU/ENK geradas antes (as do usuário ficam)."""
    from nucleo.en12811_combos import eh_combo_en
    velhos = [p for p in m.padroes if p.startswith(PREFIXO)]
    for p in velhos:
        del m.padroes[p]
    for c in [c for c in m.combos if eh_combo_en(c)]:
        del m.combos[c]
    return len(velhos)


def vetor(geo: dict, direcao: str) -> np.ndarray:
    """"+U" / "-U" / "+V" / "-V" → vetor unitário global."""
    return (1.0 if direcao[0] == "+" else -1.0) * geo[direcao[1]]


# ---------------------------------------------------------------- plataforma

def _trechos(m, geo: dict, f: int, pedacos: list) -> list:
    """pedacos [(v0, v1, q)] ao longo de V → trechos da barra f (distância a partir do nó I)."""
    b = m.barras[f]
    vi, vj = (G.coord(geo, m.juntas[b[k]])[1] for k in ("i", "j"))
    L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
    lo, hi = min(vi, vj), max(vi, vj)
    out = []
    for v0, v1, q in pedacos:
        a, c = max(v0, lo), min(v1, hi)
        if c - a <= 1e-6 or abs(q) < 1e-12:
            continue
        d0, d1 = sorted((abs(a - vi), abs(c - vi)))
        out.append((max(d0, 0.0), min(d1, L), q, q))
    return out


def plataforma(m, geo: dict, z: float, nome: str, q_fora: float, ret=None, q_dentro: float = 0.0) -> float:
    """Carga de plataforma no nível z: q_fora (kN/m²) em toda a planta e, no retângulo ret = (u0, u1, v0, v1),
    q_dentro no lugar dela. Vai às travessas pela largura de influência. Devolve a resultante (kN)."""
    trav = G.travessas(geo, z)
    if not trav:
        raise ValueError(f"{geo['nome']}: sem travessas no nível z = {z:g} mm")
    pad = m.padroes.get(nome) or _padrao(m, nome, "Live")
    us = [u for u, _ in trav]
    tot = 0.0
    for k, (u, fs) in enumerate(trav):
        a = (u - us[k - 1]) / 2 if k > 0 else 0.0
        b = (us[k + 1] - u) / 2 if k + 1 < len(us) else 0.0
        if ret is None:
            pedacos = [(0.0, geo["Lv"], q_fora * 1e-3 * (a + b))]
        else:
            u0, u1, v0, v1 = ret
            dentro = max(0.0, min(u + b, u1) - max(u - a, u0))
            qd = 1e-3 * (q_dentro * dentro + q_fora * (a + b - dentro))
            qf = 1e-3 * q_fora * (a + b)
            pedacos = [(0.0, max(v0, 0.0), qf), (max(v0, 0.0), min(v1, geo["Lv"]), qd), (min(v1, geo["Lv"]), geo["Lv"], qf)]
        tot += sum((v1 - v0) * q for v0, v1, q in pedacos if v1 > v0) / 1e3
        for f in fs:
            tr = _trechos(m, geo, f, pedacos)
            if tr:
                pad.barras += _barra(f, BAIXO, tr)
    return tot


def horizontal_trabalho(m, geo: dict, z: float, nome: str, q: float, eixo: str) -> tuple[float, int]:
    """6.2.3 no nível z, eixo "U" ou "V" (sentido + ; o − sai do fator da combinação). (total kN, vãos sem nó)."""
    nos = G.nos_montantes(m, geo, z)
    pad = m.padroes.get(nome) or _padrao(m, nome, "Other")
    e = geo[eixo]
    xu, xv = geo["xu"], geo["xv"]
    soma: dict = {}
    tot, faltam = 0.0, 0
    for i in range(len(xu) - 1):
        for j in range(len(xv) - 1):
            cantos = [(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)]
            if any(c not in nos for c in cantos):
                faltam += 1
                continue
            H = D.horizontal_trabalho(q, (xu[i + 1] - xu[i]) * (xv[j + 1] - xv[j]) / 1e6)
            tot += H
            for c in cantos:
                soma[nos[c]] = soma.get(nos[c], 0.0) + H * 1e3 / 4
    for n, F in soma.items():
        pad.nos.append((n, np.r_[e * F, 0.0, 0.0, 0.0]))
    return tot, faltam


# ---------------------------------------------------------------- vento

def barras_vento(m, t: dict) -> list[int]:
    """Tubos do andaime e dos contraventamentos (sem as barras curtas das abraçadeiras)."""
    from nucleo.ligar_tubos import eh_ligacao
    fs = list(t.get("barras", []))
    for c in G.contraventamentos(m):
        fs += c.get("barras", [])
    return [f for f in dict.fromkeys(fs) if f in m.barras and not eh_ligacao(m, f)]


def vento(m, geo: dict, barras, niveis_z, nome: str, direcao: str, q: float, cs: float, faixa: float) -> float:
    """F = cs·cf·q·A (eq. 2): tubos (largura projetada) e faixa nominal de `faixa` mm na face de barlavento de cada
    nível de trabalho. Devolve a resultante (kN)."""
    w = vetor(geo, direcao)
    pad = _padrao(m, nome, "Wind")
    k = cs * D.CF * q * 1e-3                                       # N/mm² por mm de largura
    tot = 0.0
    for f in barras:
        b = m.barras[f]
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(pj - pi))
        s = m.secoes[b["secao"]]
        larg = float(s.get("t3", D_PADRAO) or D_PADRAO) * max(1, int(s.get("Tubos", 1) or 1))
        sen = float(np.linalg.norm(np.cross((pj - pi) / L, w)))
        qf = k * larg * sen
        if qf > 1e-12:
            pad.barras += _barra(f, w, [(0.0, L, qf, qf)])
            tot += qf * L / 1e3
    papel, lado = ("longarina", "v0" if direcao[0] == "+" else "v1") if direcao[1] == "V" else \
        ("travessa", "u0" if direcao[0] == "+" else "u1")
    for z in niveis_z:
        for f in G.face(geo, z, papel, lado):
            b = m.barras[f]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            pad.barras += _barra(f, w, [(0.0, L, k * faixa, k * faixa)])
            tot += k * faixa * L / 1e3
    return tot


D_PADRAO = 48.3


# ---------------------------------------------------------------- item içado, guarda-corpo

def icamento(m, no: int, peso_kn: float, motorizado: bool, horizontal: bool, geo: dict) -> dict:
    """6.2.8: padrões EN_ICAR (vertical) e, se movido na horizontal, EN_ICAR_HU / EN_ICAR_HV (10 % do peso)."""
    if no not in m.juntas:
        raise ValueError(f"nó {no} não existe")
    if peso_kn <= 0:
        raise ValueError("peso do item içado deve ser > 0")
    P = peso_kn * (1.0 + (D.DINAMICO_VERTICAL if motorizado else 0.0)) * 1e3
    _padrao(m, PREFIXO + "ICAR", "Live").nos.append((no, np.r_[0.0, 0.0, -P, 0.0, 0.0, 0.0]))
    out = {"vertical": PREFIXO + "ICAR", "horizontal": {}}
    if horizontal:
        for eixo in ("U", "V"):
            nm = f"{PREFIXO}ICAR_H{eixo}"
            _padrao(m, nm, "Live").nos.append((no, np.r_[geo[eixo] * D.DINAMICO_HORIZONTAL * peso_kn * 1e3, 0, 0, 0]))
            out["horizontal"][eixo] = nm
    return out


def protecao_lateral(m, geo: dict, guarda_corpo, rodape=()) -> dict:
    """6.2.5: no meio de cada barra — EN_GC_BAIXO 1,25 kN (acidental), EN_GC_HOR 0,3 kN horizontal para fora do
    andaime, EN_GC_CIMA 0,3 kN para cima; rodapé EN_RODAPE_HOR 0,15 kN. Devolve {chave: padrão}."""
    out = {}
    centro = geo["O"] + geo["U"] * geo["Lu"] / 2 + geo["V"] * geo["Lv"] / 2

    def fora(f):
        b = m.barras[f]
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        u = (pj - pi) / np.linalg.norm(pj - pi)
        h = np.cross(u, [0.0, 0.0, 1.0])
        if np.linalg.norm(h) < 1e-6:
            return None
        h /= np.linalg.norm(h)
        return h if float(((pi + pj) / 2 - centro) @ h) >= 0 else -h
    casos = [("baixo", "GC_BAIXO", guarda_corpo, D.GC_BAIXO, lambda f: BAIXO), ("hor", "GC_HOR", guarda_corpo,
             D.GC_HORIZ, fora), ("cima", "GC_CIMA", guarda_corpo, D.GC_CIMA, lambda f: -BAIXO),
             ("rodape", "RODAPE_HOR", rodape, D.RODAPE_HORIZ, fora)]
    for chave, nm, fs, P, dir_ in casos:
        fs = [f for f in fs if f in m.barras]
        if not fs:
            continue
        pad = _padrao(m, PREFIXO + nm, "Other")
        for f in fs:
            d = dir_(f)
            if d is None:
                continue
            b = m.barras[f]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            pad.pontos += _ponto(f, d, L / 2, P * 1e3)
        out[chave] = PREFIXO + nm
    return out


# ---------------------------------------------------------------- imperfeição (10.2.2.2)

def _vertical(m, nome: str):
    """Cargas verticais do padrão (para baixo > 0): [("no", j, Fz)], [("barra", f, trechos)], [("ponto", f, d, P)]."""
    p = m.padroes[nome]
    out = []
    for j, F in p.nos:
        if abs(F[2]) > 1e-12:
            out.append(("no", j, -float(F[2])))
    for c in p.barras:
        if abs(c.direcao[2]) > 1e-12:
            out.append(("barra", c.barra, [(a, b, -c.direcao[2] * qa, -c.direcao[2] * qb) for a, b, qa, qb in c.trechos]))
    for c in p.pontos:
        if abs(c.direcao[2]) > 1e-12:
            out.append(("ponto", c.barra, c.dist, -float(c.direcao[2]) * c.P))
    if p.peso_proprio:
        for f, b in m.barras.items():
            s = m.secoes[b["secao"]]
            q = p.peso_proprio * float(m.materiais.get(s.get("Material"), {}).get("gama", 0.0)) * float(s.get("Area", 0.0))
            if q:
                L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
                out.append(("barra", f, [(0.0, L, q, q)]))
    return out


def imperfeicao(m, fontes, nome: str, e: np.ndarray, tan: float) -> tuple[Padrao, int]:
    """Padrão com as forças horizontais equivalentes (tan × carga vertical das fontes) na direção e. Devolve (padrão,
    nº de cargas de área ignoradas)."""
    pad = _padrao(m, nome, "Notional")
    ignoradas = 0
    for f_ in fontes:
        ignoradas += len(m.padroes[f_].areas)
        for c in _vertical(m, f_):
            if c[0] == "no":
                pad.nos.append((c[1], np.r_[e * tan * c[2], 0.0, 0.0, 0.0]))
            elif c[0] == "barra":
                pad.barras += _barra(c[1], e, [(a, b, tan * qa, tan * qb) for a, b, qa, qb in c[2]])
            else:
                pad.pontos += _ponto(c[1], e, c[2], tan * c[3])
    return pad, ignoradas
