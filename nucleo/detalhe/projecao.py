"""Projeção das barras do modelo nas vistas do detalhamento (planta, frontal, lateral e isométrica), leve.

Cada barra vira: a linha de eixo (fina) e o contorno do perfil em projeção — as 2 linhas paralelas nas bordas da
seção (largura aparente do perfil naquela vista) fechadas nas pontas; barra vista de topo (pilar na planta) aparece
com o contorno da seção. As linhas ocultas saem depois, por vista (nucleo/detalhe/ocultas).

Vistas (base direita r, cima u; v = de onde se olha):
  superior  — de cima (+Z), X para a direita, Y para cima;
  frontal   — de quem está em −Y, X para a direita, Z para cima;
  lateral   — vista lateral esquerda (de quem está em −X), −Y para a direita, Z para cima (1º diedro: à direita da
              frontal);
  iso       — isométrica de (1, −1, 1), ou a das outras 3 do SOLIDWORKS que mostra o modelo com área bem maior
              (escada que sobe em x fica de topo em (1, −1, 1)) — melhor_iso/usar_iso, escolhida por modelo;
  lateral_dir, inferior, posterior — as demais do 1º diedro (inseridas pelo usuário)."""
from __future__ import annotations

import functools
from dataclasses import dataclass, field

import numpy as np

VISTAS = ("iso", "frontal", "superior", "lateral")
NOMES = {"iso": "VISTA ISOMÉTRICA", "frontal": "VISTA FRONTAL", "superior": "VISTA SUPERIOR",
         "lateral": "VISTA LATERAL ESQUERDA", "lateral_dir": "VISTA LATERAL DIREITA", "inferior": "VISTA INFERIOR",
         "posterior": "VISTA POSTERIOR"}
TIPOS = tuple(NOMES)                        # vistas que o usuário pode inserir
DIRECOES = {"frontal": (0, -1.0, 0), "lateral": (-1.0, 0, 0), "iso": (1.0, -1.0, 1.0), "lateral_dir": (1.0, 0, 0),
            "posterior": (0, 1.0, 0)}


ISO_SW = ((1.0, -1.0, 1.0), (-1.0, -1.0, 1.0), (1.0, 1.0, 1.0), (-1.0, 1.0, 1.0))
GANHO_ISO = 1.3            # outra direção só com área do contorno 30 % maior (a padrão fica nos casos comuns)
_ISO = [ISO_SW[0]]         # direção da isométrica do modelo em uso (folha.gerar → usar_iso)


def usar_iso(d) -> None:
    _ISO[0] = tuple(float(v) for v in d)


def iso_atual() -> tuple:
    return _ISO[0]


def _vet(a, b) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def _area_casco(p: np.ndarray) -> float:
    """Área do contorno convexo dos pontos 2D (cadeia monótona)."""
    p = np.unique(np.round(p, 3), axis=0)
    if len(p) < 3:
        return 0.0
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def meia(pts):
        h = []
        for q in pts:
            while len(h) >= 2 and _vet(h[-1] - h[-2], q - h[-2]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    c = np.array(meia(p) + meia(p[::-1]))
    return 0.5 * abs(float(np.dot(c[:, 0], np.roll(c[:, 1], -1)) - np.dot(c[:, 1], np.roll(c[:, 0], -1))))


def melhor_iso(g) -> tuple:
    """Das 4 isométricas do SOLIDWORKS, a de maior área projetada (contorno das pontas das barras); a padrão
    (1, −1, 1) se nenhuma outra passar dela em GANHO_ISO."""
    if not len(g.barras):
        return ISO_SW[0]
    pts = np.concatenate([g.xi, g.xj])
    if len(pts) > 4000:
        pts = pts[np.linspace(0, len(pts) - 1, 4000).astype(int)]
    areas = []
    for d in ISO_SW:
        r, u = _base_dir(d)
        areas.append(_area_casco(pts @ np.stack([r, u], axis=1)))
    if max(areas) <= GANHO_ISO * areas[0]:
        return ISO_SW[0]
    return next(d for d, a in zip(ISO_SW, areas) if a >= 0.98 * max(areas))     # empate: a 1ª na ordem do SW


def _base_dir(v) -> tuple[np.ndarray, np.ndarray]:
    v = np.asarray(v, float) / np.linalg.norm(v)
    r = np.cross([0, 0, 1.0], v)
    r /= np.linalg.norm(r)
    return r, np.cross(v, r)


def base(nome: str) -> tuple[np.ndarray, np.ndarray]:
    """(r, u) unitários no espaço: direita e cima da vista."""
    if nome == "iso":
        return _base_dir(_ISO[0])
    if nome.startswith("lig:"):                     # plano de uma ligação (nucleo/detalhe/ligacoes): normal n
        n = np.array([float(x) for x in nome[4:].split(",")])
        if abs(n[2]) > 0.99:
            return np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
        r, u = _base_dir(n)
        return (r, u) if r[int(np.argmax(np.abs(r[:2])))] > 0 else _base_dir(-n)    # X/Y para a direita
    if nome == "superior":
        return np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    if nome == "inferior":                          # de baixo, X para a direita (1º diedro: em cima da frontal)
        return np.array([1.0, 0, 0]), np.array([0, -1.0, 0])
    return _base_dir(DIRECOES[nome])


@dataclass
class Geo3D:
    """Barras de perfil do modelo prontas para projetar (calculado 1× para as 4 vistas)."""
    barras: list
    xi: np.ndarray                      # (n, 3)
    xj: np.ndarray
    aneis: list                         # contorno externo da seção na ponta i, no espaço (k, 3), ou None
    tampas: list = field(default_factory=list)      # (ponta i, ponta j) fechadas? — False onde a peça continua
    furos: list = field(default_factory=list)       # demais anéis da seção na ponta i (vazio do tubo; hachura)
    quebras: list = field(default_factory=list)     # vista interrompida (nucleo/detalhe/quebra)
    blocos: list = field(default_factory=list)      # blocos de concreto das bases (nucleo/detalhe/blocos)


@dataclass
class VistaGeo:
    nome: str
    eixos: np.ndarray                   # (n, 2, 2) linha de eixo de cada barra (mm do modelo, coordenadas da vista)
    contorno: np.ndarray                # (k, 2, 2) linhas do contorno dos perfis
    barras: list                        # barra de cada linha de eixo
    meio: dict = field(default_factory=dict)          # barra → ponto médio (x, y) da vista
    caixa: tuple = (0.0, 0.0, 1.0, 1.0)               # xmin, ymin, xmax, ymax (eixos e contornos)
    dono: np.ndarray = field(default_factory=lambda: np.zeros(0, int))   # barra (índice) de cada linha do contorno
    # linhas ocultas (nucleo/detalhe/ocultas): trechos de eixo que se desenham (None = eixos), trechos de contorno
    # ocultos (desenhados tracejados) e a geometria 3D de onde a vista saiu quando não é a do modelo (corte)
    eixos_vis: np.ndarray | None = None
    ocultas: np.ndarray = field(default_factory=lambda: np.zeros((0, 2, 2)))
    fonte: object = None
    secoes: list = field(default_factory=list)       # vista em corte: anéis da seção cortada (nucleo/detalhe/hachura)
    quebras: list = field(default_factory=list)      # vista interrompida (nucleo/detalhe/quebra)
    blocos: list = field(default_factory=list)       # polígono (k, 2) de cada bloco de concreto da base
    abertos: tuple = ()                               # índices de blocos que continuam além do detalhe (laje)
    aparadas: list = field(default_factory=list)     # (chega, manda, contorno 2D) — nucleo/detalhe/aparar
    polis: list = field(default_factory=list)        # contorno 2D (convexo) de cada barra, ou None — idem

    @property
    def largura(self) -> float:
        return self.caixa[2] - self.caixa[0]

    @property
    def altura(self) -> float:
        return self.caixa[3] - self.caixa[1]


def geo3d(m, barras=None) -> Geo3D:
    """Barras com seção (as de perfil; lingas e cintas ficam de fora) com o contorno 3D da seção."""
    from nucleo.lista_material import barras_de_perfil
    from nucleo.perfil_3d import solido
    from nucleo.detalhe.auxiliares import desenhadas
    fs = list(barras) if barras is not None else desenhadas(m, barras_de_perfil(m))
    fs = [f for f in fs if f in m.barras]
    xi = np.array([m.juntas[m.barras[f]["i"]] for f in fs], float).reshape(-1, 3)
    xj = np.array([m.juntas[m.barras[f]["j"]] for f in fs], float).reshape(-1, 3)
    locais: dict = {}
    an, fu = [], []
    for f in fs:
        try:
            rs, _ = solido(m, f, locais)
            an.append(np.asarray(rs[0], float) if rs and len(rs[0]) else None)
            fu.append([np.asarray(r, float) for r in rs[1:]] if rs else [])
        except (KeyError, ValueError, IndexError, TypeError, ZeroDivisionError, FloatingPointError):
            an.append(None)
            fu.append([])
    from nucleo.detalhe.blocos import blocos
    return Geo3D(fs, xi, xj, an, _tampas(m, fs), fu, blocos=blocos(m, fs))


def parte(m, g: Geo3D, barras) -> Geo3D:
    """geo3d(m, barras) tirado do g do modelo inteiro (as mesmas linhas: anéis e pontas não dependem das outras
    barras pedidas); barra fora de g = calculado de novo."""
    fs = [f for f in barras if f in m.barras]
    ix = {f: k for k, f in enumerate(g.barras)}
    if any(f not in ix for f in fs) or len(g.tampas) != len(g.barras) or len(g.furos) != len(g.barras):
        return geo3d(m, barras)
    k = np.array([ix[f] for f in fs], int)
    return Geo3D(fs, g.xi[k].reshape(-1, 3), g.xj[k].reshape(-1, 3), [g.aneis[i] for i in k.tolist()],
                 [g.tampas[i] for i in k.tolist()], [g.furos[i] for i in k.tolist()],
                 blocos=[b for b in g.blocos if {m.barras[f][x] for f in fs for x in ("i", "j")} & set(b["js"])])


def _tampas(m, fs) -> list:
    """Ponta de barra que continua na mesma peça (trecho alinhado da mesma seção, lista_material.pecas "continuo")
    não leva o traço de fechamento — a peça aparece inteira, como no SOLIDWORKS."""
    from nucleo.lista_material import pecas
    seg = {}
    for g in pecas(m, "continuo"):
        if len(g) > 1:
            for f in g:
                seg[f] = g
    out = []
    for f in fs:
        g = seg.get(f)
        if g is None:
            out.append((True, True))
            continue
        b = m.barras[f]
        nos = [m.barras[o][k] for o in g if o != f for k in ("i", "j")]
        out.append((b["i"] not in nos, b["j"] not in nos))
    return out


def _contorno(c0, a2, P2, tampas=(True, True)) -> list:
    """Linhas do contorno de UMA barra na vista: 2 bordas + pontas; de topo, o anel da seção."""
    L = float(np.hypot(*a2))
    if P2 is None:
        return []
    if L < 0.5:                                           # vista de topo: o contorno da seção
        return [(P2[k], P2[(k + 1) % len(P2)]) for k in range(len(P2))]
    t = a2 / L
    n = np.array([-t[1], t[0]])
    s = (P2 - c0) @ n
    a, b = float(s.min()), float(s.max())
    if b - a < 0.05:
        return []
    p, q = c0 + a * n, c0 + b * n
    return [(p, p + a2), (q, q + a2)] + ([(p, q)] if tampas[0] else []) + ([(p + a2, q + a2)] if tampas[1] else [])


def projetar(g: Geo3D, nome: str) -> VistaGeo:
    r, u = base(nome)
    R = np.stack([r, u], axis=1)                          # (3, 2)
    i2, j2 = g.xi @ R, g.xj @ R
    eixos = np.stack([i2, j2], axis=1) if len(g.barras) else np.zeros((0, 2, 2))
    linhas, dono = [], []
    for k in range(len(g.barras)):
        P = g.aneis[k]
        ls = _contorno(i2[k], j2[k] - i2[k], None if P is None else P @ R,
                       g.tampas[k] if k < len(g.tampas) else (True, True))
        linhas += ls
        dono += [k] * len(ls)
    cont = np.array(linhas, float).reshape(-1, 2, 2)
    from nucleo.detalhe.blocos import projetar as proj_blocos
    bl = proj_blocos(getattr(g, "blocos", None) or [], R)
    todos = np.concatenate([eixos.reshape(-1, 2), cont.reshape(-1, 2)] + bl) if len(g.barras) else np.zeros((1, 2))
    lo, hi = todos.min(axis=0), todos.max(axis=0)
    meio = {f: tuple((i2[k] + j2[k]) / 2) for k, f in enumerate(g.barras)}
    return VistaGeo(nome, eixos, cont, list(g.barras), meio, (float(lo[0]), float(lo[1]), float(hi[0]),
                                                                float(hi[1])), np.array(dono, int),
                    quebras=list(getattr(g, "quebras", None) or []), blocos=bl)


def vistas(m, barras=None) -> dict[str, VistaGeo]:
    g = geo3d(m, barras)
    return {n: projetar(g, n) for n in VISTAS}


@functools.lru_cache(maxsize=None)
def _base_fixa(nome: str, iso: tuple) -> tuple[np.ndarray, np.ndarray]:
    """base(nome) 1× por vista e direção da iso (só leitura: ponto_vista a pedia a cada ponto)."""
    r, u = _base_dir(iso) if nome == "iso" else base(nome)
    r.flags.writeable = u.flags.writeable = False
    return r, u


def chave_blocos(m) -> str:
    """Parte da chave do modelo (folha.chave_modelo) dos blocos de concreto das bases."""
    from nucleo.detalhe.blocos import chave
    return chave(m)


def ponto_vista(nome: str, p) -> tuple[float, float]:
    """Ponto do espaço → (x, y) da vista (mm do modelo)."""
    r, u = _base_fixa(nome, _ISO[0])
    p = np.asarray(p, float)
    return float(p @ r), float(p @ u)
