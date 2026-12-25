"""Geometria das treliças espaciais do pau de carga (sem modelo): uma linha com N tubos vira banzos paralelos à linha
(1 = tubo simples, 2 = treliça plana, 3 = seção triangular, 4 = seção retangular) com montantes e diagonais entre
eles; um polígono em planta (o quadrado) sobe como torre com um pilar em cada canto, horizontais em cada nível,
contraventamento nas faces e, se pedido, na planta.

Tudo devolve segmentos (a, b, papel) com papel em "banzo", "montante", "diagonal" ou "planta" (mm, coordenadas
globais)."""
from __future__ import annotations

import math

import numpy as np

PADROES = {"x": "X (duas diagonais por painel)", "warren": "Warren (diagonais alternadas, sem montantes)",
           "simples": "Diagonal simples (todas no mesmo sentido, com montantes)",
           "warren_m": "Warren com montantes", "pratt": "Pratt (diagonais descem para o meio, com montantes)",
           "howe": "Howe (diagonais sobem para o meio, com montantes)"}
PLANTA = {"nenhum": "Sem contraventamento em planta", "extremos": "X em planta na base e no topo",
          "todos": "X em planta em todos os níveis", "passo": "X em planta a cada N painéis"}
FACES = {"todas": "Diagonais em todas as faces", "laterais": "Só nas faces laterais (em pé)",
         "horizontais": "Só nas faces de cima e de baixo"}
# opções da Treliça/Torre (17/dez): faces com diagonal, travamento em planta a cada N, recuo (+) / balanço (−) nas
# pontas da linha — padrões neutros (geometria de antes)
# mont_pontas (22/dez): montante na 1ª e na última estação (não = as pontas ficam para a coluna/apoio de fora)
# ref_h (22/dez): a linha do esboço é o eixo da seção ("centro") ou o banzo de baixo/de cima — mudar a altura mexe só
# no outro banzo (o banzo de baixo apoiado nas colunas fica no nível)
REF_H = {"centro": "Centralizada (linha no eixo da treliça)", "baixo": "Alinhada ao banzo inferior (linha embaixo)",
         "cima": "Alinhada ao banzo superior (linha em cima)"}   # 22/dez: vale para qualquer nº de banzos
PADRAO_LINHA = dict(faces_d="todas", planta_n=1.0, recuo0=0.0, recuo1=0.0, mont_pontas=True, ref_h="centro")
NUM = ("planta_n", "recuo0", "recuo1")
TXT = ("faces_d", "ref_h")
SIM: tuple = ("mont_pontas",)
PAPEIS = ("banzo", "montante", "diagonal", "planta")
PONTAS = {"ambas": "Fechadas no eixo nas duas pontas (pino no pé e na cabeça)", "inicio": "Fechada só no início",
          "fim": "Fechada só no fim", "nenhuma": "Abertas (banzos param na seção)"}


def base_local(d) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Eixos da seção da treliça: e1 ao longo da linha; e3 = "para cima" (projeção de +Z; linha vertical: +X);
    e2 = e3 × e1 (destro)."""
    e1 = np.asarray(d, float) / np.linalg.norm(d)
    cima = np.array([0.0, 0, 1]) if abs(e1[2]) < 0.99 else np.array([1.0, 0, 0])
    e3 = cima - float(cima @ e1) * e1
    e3 /= np.linalg.norm(e3)
    return e1, np.cross(e3, e1), e3


def sobe_ref(n: int, b: float, h: float, rot: float, ref_h: str) -> float:
    """Quanto (mm, na vertical da seção antes do giro) a seção sobe para a linha do esboço ficar no eixo ("centro"),
    no banzo de baixo ("baixo") ou no de cima ("cima") — para qualquer nº de banzos e giro da seção."""
    if ref_h not in ("baixo", "cima") or n < 2:
        return 0.0
    t = math.radians(rot)
    alt = [y * math.sin(t) + z * math.cos(t) for y, z in secao(n, b, h)]
    return -min(alt) if ref_h == "baixo" else -max(alt)


def sobre_pilares(linhas: list[dict], lid, tol: float = 1.0) -> bool:
    """A linha `lid` do esboço é horizontal e cada ponta encontra outra linha que DESCE dali (pilar)? (25/dez: no
    galpão a linha no alto dos pilares é o banzo superior — a treliça vai embaixo dela, ref_h "cima".)"""
    por_id = {ln["id"]: ln for ln in linhas}
    ln = por_id.get(lid)
    if ln is None:
        return False
    a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
    L = float(np.linalg.norm(b - a))
    if L <= tol or abs(b[2] - a[2]) > 1e-3 * L:
        return False

    def desce(p) -> bool:
        for o in linhas:
            if o["id"] == lid:
                continue
            for q, r in ((o["a"], o["b"]), (o["b"], o["a"])):
                q, r = np.asarray(q, float), np.asarray(r, float)
                d = r - q
                if np.linalg.norm(q - p) <= tol and d[2] < -0.7 * float(np.linalg.norm(d)):
                    return True
        return False
    return desce(a) and desce(b)


def secao(n: int, b: float, h: float) -> list[tuple[float, float]]:
    """Posição (y, z) de cada banzo na seção, em relação ao eixo da linha (centroide dos banzos)."""
    if n == 1:
        return [(0.0, 0.0)]
    if n == 2:                                               # treliça plana em pé (vertical), boa para o peso próprio
        return [(0.0, -h / 2), (0.0, h / 2)]
    if n == 3:                                               # triângulo: dois banzos embaixo, um em cima
        return [(-b / 2, -h / 3), (b / 2, -h / 3), (0.0, 2 * h / 3)]
    if n == 4:
        return [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)]
    if n >= 5:                                               # polígono: cantos numa elipse b × h, um embaixo
        return [(b / 2 * math.cos(-math.pi / 2 + 2 * math.pi * k / n), h / 2 * math.sin(-math.pi / 2 + 2 * math.pi * k / n))
                for k in range(n)]
    raise ValueError("número de tubos: 1 ou mais")


def opcoes(t: dict, recuo: bool = True) -> dict:
    """Argumentos extras de trelica_linha/torre a partir da feature (arquivos antigos: padrões neutros)."""
    o = dict(faces=t.get("faces_d", "todas"), planta_n=int(t.get("planta_n", 1) or 1),
             mont_pontas=bool(t.get("mont_pontas", True)))
    if recuo:
        o.update(ref_h=str(t.get("ref_h", "centro") or "centro"))
        o.update(planta=t.get("planta", "nenhum"), recuo0=float(t.get("recuo0", 0) or 0),
                 recuo1=float(t.get("recuo1", 0) or 0))
    return o


def _com_diagonal(c0, c1, i: int, j: int, faces: str) -> bool:
    """A face (i, j) leva diagonais? laterais = em pé (normal quase horizontal); horizontais = em cima/embaixo."""
    if faces == "todas":
        return True
    nrm = np.cross(c1[i] - c0[i], c0[j] - c0[i])
    deitada = abs(float(nrm[2])) > 0.7 * float(np.linalg.norm(nrm))
    return deitada if faces == "horizontais" else not deitada


def _diagonal(P, k: int, m: int, i: int, j: int, padrao: str, fi: int) -> list:
    """Diagonais do painel k da face (i, j) — i é o banzo de baixo na treliça plana."""
    if padrao == "x":
        return [(P[k][i], P[k + 1][j], "diagonal"), (P[k][j], P[k + 1][i], "diagonal")]
    if padrao in ("pratt", "howe"):
        desce = (k < m / 2) == (padrao == "pratt")         # Pratt: de cima, perto do apoio, para baixo no meio
        return [(P[k][j], P[k + 1][i], "diagonal") if desce else (P[k][i], P[k + 1][j], "diagonal")]
    if padrao == "simples" or (k + fi) % 2 == 0:
        return [(P[k][i], P[k + 1][j], "diagonal")]
    return [(P[k][j], P[k + 1][i], "diagonal")]


def estrutura(c0, c1, paineis: int, padrao: str = "x", fechado: bool = True, planta: str = "nenhum",
              faces: str = "todas", planta_n: int = 1, mont_pontas: bool = True) -> list:
    """Banzos de cada canto de c0 até o canto correspondente de c1, divididos em `paineis` estações; montantes e
    diagonais em cada face (par de cantos vizinhos; `faces` escolhe quais levam diagonal); contraventamento em
    planta nas estações pedidas ("passo": a cada planta_n painéis e no fim)."""
    if padrao not in PADROES:
        raise ValueError(f"padrão de diagonais desconhecido: {padrao}")
    if faces not in FACES:
        raise ValueError(f"faces com diagonal desconhecidas: {faces}")
    c0, c1 = np.asarray(c0, float), np.asarray(c1, float)
    n, m = len(c0), max(1, int(paineis))
    P = [c0 + (c1 - c0) * k / m for k in range(m + 1)]
    segs = [(P[k][i], P[k + 1][i], "banzo") for i in range(n) for k in range(m)]
    if n == 1:
        return segs
    pares = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if fechado and n > 2 else [])
    for fi, (i, j) in enumerate(pares):
        diag = _com_diagonal(c0, c1, i, j, faces)
        for k in range(m + 1):
            ponta = k in (0, m)
            if (padrao != "warren" or ponta or not diag) and (mont_pontas or not ponta):
                segs.append((P[k][i], P[k][j], "montante"))
        for k in range(m if diag else 0):
            segs += _diagonal(P, k, m, i, j, padrao, fi)
    if n >= 4 and fechado and planta != "nenhum":
        passo = max(1, int(planta_n))
        niveis = range(m + 1) if planta == "todos" else sorted({*range(0, m + 1, passo), m}) if planta == "passo" \
            else (0, m)
        for k in niveis:
            segs += [(P[k][0], P[k][n // 2], "planta"), (P[k][1], P[k][(1 + n // 2) % n], "planta")]
    return segs


def trelica_linha(a, b, n: int, b0: float, h0: float, b1: float | None = None, h1: float | None = None,
                  painel: float = 1000.0, padrao: str = "x", rot: float = 0.0, pontas: str = "nenhuma",
                  planta: str = "nenhum", faces: str = "todas", planta_n: int = 1, recuo0: float = 0.0,
                  recuo1: float = 0.0, mont_pontas: bool = True, ref_h: str = "centro") -> list:
    """Treliça ao longo da linha a→b com n tubos; seção b0×h0 no início e b1×h1 no fim (afunilada se diferentes);
    rot gira a seção em torno da linha (graus). pontas fechadas: os banzos convergem para o ponto da linha (pino do
    pé/cabeça da lança) — é por ele que a treliça se liga ao resto do modelo. recuo0/recuo1: a 1ª/última seção fica
    recuada (+) ou em balanço (−) em relação às pontas da linha."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    if L < 1e-6:
        raise ValueError("linha sem comprimento")
    e1, e2, e3 = base_local(b - a)
    a0, b0_ = a + e1 * float(recuo0), b - e1 * float(recuo1)
    up = e3                                                                     # "para cima" antes do giro
    L = float((b0_ - a0) @ e1)
    if L < 1.0:
        raise ValueError("recuos maiores que a linha")
    t = math.radians(rot)
    e2, e3 = math.cos(t) * e2 + math.sin(t) * e3, -math.sin(t) * e2 + math.cos(t) * e3
    b1 = b0 if not b1 else b1
    h1 = h0 if not h1 else h1
    s0, s1 = sobe_ref(n, b0, h0, rot, ref_h), sobe_ref(n, b1, h1, rot, ref_h)   # linha no eixo / banzo de baixo / cima
    c0 = [a0 + y * e2 + z * e3 + s0 * up for y, z in secao(n, b0, h0)]
    c1 = [b0_ + y * e2 + z * e3 + s1 * up for y, z in secao(n, b1, h1)]
    segs = estrutura(c0, c1, max(1, round(L / painel)), padrao, fechado=n >= 3, planta=planta, faces=faces,
                     planta_n=planta_n, mont_pontas=mont_pontas)
    if n > 1:
        if pontas in ("ambas", "inicio"):                   # banzo já no ponto da linha (ref_h baixo/cima): sem
            segs += [(a, c, "banzo") for c in c0 if np.linalg.norm(c - a) > 1e-6]      # barra de comprimento zero
        if pontas in ("ambas", "fim"):
            segs += [(c, b, "banzo") for c in c1 if np.linalg.norm(b - c) > 1e-6]
    return segs


def torre(cantos, altura: float, painel: float = 1000.0, padrao: str = "x", planta: str = "nenhum",
          inverter: bool = False, faces: str = "todas", planta_n: int = 1, mont_pontas: bool = True) -> list:
    """Torre que sobe do polígono `cantos` (em planta, na ordem do contorno): um pilar em cada canto, na normal do
    plano do polígono (para +Z se possível; `inverter` desce)."""
    c0 = np.asarray(cantos, float)
    if len(c0) < 3:
        raise ValueError("a torre precisa de um contorno fechado com 3 ou mais cantos")
    ctr = c0.mean(axis=0)
    nrm = np.zeros(3)
    for i in range(len(c0)):                                 # normal de Newell (polígono qualquer)
        nrm += np.cross(c0[i] - ctr, c0[(i + 1) % len(c0)] - ctr)
    if np.linalg.norm(nrm) < 1e-9:
        raise ValueError("os cantos da torre estão alinhados")
    nrm /= np.linalg.norm(nrm)
    if nrm[2] < -1e-9 or (abs(nrm[2]) <= 1e-9 and nrm[0] + nrm[1] < 0):
        nrm = -nrm
    if inverter:
        nrm = -nrm
    return estrutura(c0, c0 + nrm * altura, max(1, round(altura / painel)), padrao, fechado=True, planta=planta,
                     faces=faces, planta_n=planta_n, mont_pontas=mont_pontas)


def contorno_fechado(linhas: list[dict], k0: int, tol: float = 1.0) -> list[np.ndarray] | None:
    """Cantos do contorno fechado (laço de linhas do esboço) que contém a linha k0, na ordem; None se não fecha."""
    def igual(p, q):
        return float(np.linalg.norm(np.asarray(p) - np.asarray(q))) <= tol
    ln0 = linhas[k0]
    cantos, usadas = [np.asarray(ln0["a"], float)], {k0}
    atual = np.asarray(ln0["b"], float)
    while not igual(atual, cantos[0]):
        prox = next(((k, ln) for k, ln in enumerate(linhas) if k not in usadas and not ln.get("construcao")
                     and (igual(ln["a"], atual) or igual(ln["b"], atual))), None)
        if prox is None:
            return None
        k, ln = prox
        usadas.add(k)
        cantos.append(atual)
        atual = np.asarray(ln["b"] if igual(ln["a"], atual) else ln["a"], float)
    return cantos if len(cantos) >= 3 else None


def _encontro(p, d, q, e) -> np.ndarray | None:
    """Ponto de encontro das retas p + s·d e q + t·e (meio do menor segmento entre elas); None se paralelas."""
    w, a, b, c = p - q, d @ d, d @ e, e @ e
    den = a * c - b * b
    if abs(den) <= 1e-9 * a * c:
        return None
    s, t = (b * (e @ w) - c * (d @ w)) / den, (a * (e @ w) - b * (d @ w)) / den
    return (p + s * d + q + t * e) / 2


def retangulo_de_linhas(linhas: list[dict], tol: float = 1.0) -> list[np.ndarray]:
    """Cantos (na ordem do contorno) do retângulo dado por linhas do esboço escolhidas uma a uma (16/dez) — elas não
    precisam se tocar nem fechar: 4 linhas = 2 pares paralelos, os cantos nos encontros das retas; 2 paralelas = os
    lados opostos; 2 que se cruzam = dois lados a partir do canto (o retângulo se completa). ValueError se não der."""
    P = [(np.asarray(ln["a"], float), np.asarray(ln["b"], float)) for ln in linhas]
    D = [b - a for a, b in P]
    if any(np.linalg.norm(d) <= tol for d in D):
        raise ValueError("linha de comprimento zero na seleção")

    def paralelas(i, k):
        return np.linalg.norm(np.cross(D[i] / np.linalg.norm(D[i]), D[k] / np.linalg.norm(D[k]))) < 1e-3
    def perpendiculares(i, k):
        return abs(float(D[i] @ D[k])) / (np.linalg.norm(D[i]) * np.linalg.norm(D[k])) < 1e-3
    if len(P) == 4:
        par = next(((0, k) for k in (1, 2, 3) if paralelas(0, k)), None)
        outros = [k for k in range(4) if par is None or k not in par]
        if par is None or not paralelas(*outros) or not perpendiculares(par[0], outros[0]):
            raise ValueError("as 4 linhas precisam formar um retângulo (dois pares de linhas paralelas, em esquadro)")
        (a0, d0), (a1, d1) = ((P[i][0], D[i]) for i in par)
        (b0, e0), (b1, e1) = ((P[k][0], D[k]) for k in outros)
        cantos = [_encontro(a0, d0, b0, e0), _encontro(a0, d0, b1, e1), _encontro(a1, d1, b1, e1),
                  _encontro(a1, d1, b0, e0)]
    elif len(P) == 2:
        (a0, a1), (b0, b1) = P
        if paralelas(0, 1):
            if np.linalg.norm(np.cross(b0 - a0, D[0] / np.linalg.norm(D[0]))) <= tol:
                raise ValueError("as 2 linhas paralelas estão na mesma reta")
            if np.linalg.norm(b0 - a0) > np.linalg.norm(b1 - a0):
                b0, b1 = b1, b0
            cantos = [a0, a1, b1, b0]
        else:
            if not perpendiculares(0, 1):
                raise ValueError("as 2 linhas de um canto precisam estar em esquadro (90°)")
            c = _encontro(a0, D[0], b0, D[1])
            q1 = a1 if np.linalg.norm(a1 - c) >= np.linalg.norm(a0 - c) else a0
            q2 = b1 if np.linalg.norm(b1 - c) >= np.linalg.norm(b0 - c) else b0
            cantos = [c, q1, q1 + q2 - c, q2]
    else:
        raise ValueError("escolha 2 linhas (lados opostos, ou dois lados a partir de um canto) ou as 4 linhas do "
                         "retângulo")
    if any(c is None for c in cantos) or min(np.linalg.norm(cantos[k] - cantos[k - 1]) for k in range(4)) <= tol:
        raise ValueError("as linhas escolhidas não formam um retângulo")
    return cantos
