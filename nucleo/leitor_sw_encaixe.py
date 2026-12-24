"""Geometria do encaixe do perfil no corte do sólido (leitor_sw): rotação, espelhamento e posição da linha em
relação ao perfil, pontos cardinais e ponto de inserção. Os nomes continuam importáveis de nucleo.leitor_sw."""
from __future__ import annotations

import math

import numpy as np

def _reamostrar(aneis, passo: float) -> np.ndarray:
    """Pontos igualmente espaçados no contorno (anéis fechados)."""
    out = []
    for a in aneis:
        a = np.asarray(a, float)
        b = np.vstack([a, a[:1]])
        for p, q in zip(b[:-1], b[1:]):
            n = max(1, int(math.ceil(np.linalg.norm(q - p) / passo)))
            out.append(p + (q - p) * (np.arange(n)[:, None] / n))
    return np.vstack(out)


def _distancia_media(A: np.ndarray, B: np.ndarray) -> float:
    """Média (nos dois sentidos) da distância de cada ponto ao mais próximo do outro conjunto."""
    d = np.sqrt(((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
    return float(d.min(axis=1).mean() + d.min(axis=0).mean()) / 2


def _girar(pts: np.ndarray, teta: float) -> np.ndarray:
    """Ponto (x = local 3, y = local 2) do perfil girado de teta (ang do SAP2000) → coordenadas (3, 2) da barra
    sem rotação: e2θ = cos e2 + sen e3, e3θ = −sen e2 + cos e3."""
    c, s = math.cos(teta), math.sin(teta)
    x, y = pts[:, 0], pts[:, 1]
    return np.c_[x * c + y * s, -x * s + y * c]


def _encaixar(contorno, corte2d: np.ndarray, girar: bool = True) -> dict:
    """Melhor rotação (graus) que leva o contorno do perfil (anéis no sistema do programa) ao corte do sólido (pontos
    em coordenadas (3, 2) da barra sem rotação, origem na linha). Devolve {"ang", "erro" (mm, média),
    "linha" (posição da linha no sistema do perfil)}."""
    tam = max(float(np.ptp(np.vstack(contorno), axis=0).max()), 1.0)
    pc = _reamostrar(contorno, tam / 60)
    if len(pc) > 400:
        pc = pc[:: int(math.ceil(len(pc) / 400))]
    S = np.asarray(corte2d, float)
    if len(S) > 400:
        S = S[:: int(math.ceil(len(S) / 400))]
    r = _encaixe_na_linha(contorno, pc, S, tam, girar)
    if r is not None:
        return r
    cc, cs = pc.mean(axis=0), S.mean(axis=0)

    def erro(teta):
        return _distancia_media(_girar(pc - cc, teta) + cs, S)

    passos = np.radians(np.arange(0, 360, 3.0)) if girar else np.zeros(1)
    e = [erro(t) for t in passos]
    t0 = passos[int(np.argmin(e))]
    for h in ((np.radians(1.0), np.radians(0.2), np.radians(0.05)) if girar else ()):
        cand = [t0 + k * h for k in range(-3, 4)]
        ec = [erro(t) for t in cand]
        t0 = cand[int(np.argmin(ec))]
    # deslocamento fino: média do corte menos média do contorno girado (pontos igualmente espaçados nos dois)
    teta = t0
    G = _girar(pc - cc, teta)
    d = np.sqrt(((S[:, None, :] - (G[None, :, :] + cs)) ** 2).sum(-1))
    ajuste = (S - (G[d.argmin(axis=1)] + cs)).mean(axis=0)
    centro = cs + ajuste                                    # onde fica cc (média do contorno) na barra
    # linha (origem da barra) no sistema do perfil: inverso de p → girar(p − cc, θ) + centro
    v = -centro
    c, s = math.cos(teta), math.sin(teta)
    linha = np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c]) + cc
    ang = round(math.degrees(teta) % 360.0, 2)
    for alvo in (0.0, 90.0, 180.0, 270.0, 360.0):          # ruído da malha: 89,97° → 90°
        if abs(ang - alvo) < 0.15:
            ang = alvo % 360.0
    return {"ang": ang, "erro": erro(teta), "linha": linha}


encaixar = _encaixar


def pontos_cardinais(contorno) -> dict:
    """{cardinal: posição no sistema do perfil} — 10 = centroide; 1–9 na caixa envolvente (como perfil_3d)."""
    from .perfil_3d import CAIXA, centroide_secao
    rs = [np.asarray(a, float) for a in contorno]
    allp = np.vstack(rs)
    lo, hi = allp.min(axis=0), allp.max(axis=0)
    centro, meia = (lo + hi) / 2, (hi - lo) / 2
    pontos = {10: centroide_secao(rs)}
    for k, (f3, f2) in CAIXA.items():
        # deslocamento_caixa: centro da caixa − nó = (f3·w, −f2·h) → nó = centro − (f3·w, −f2·h)
        pontos[k] = centro - np.array([f3 * meia[0], -f2 * meia[1]])
    return pontos


def _vertices(contorno, graus: float = 30.0) -> list[np.ndarray]:
    """Cantos dos anéis (mudança de direção > graus; amostras de arco não entram)."""
    out = []
    for r in contorno:
        r = np.asarray(r, float)
        a, b = r - np.roll(r, 1, axis=0), np.roll(r, -1, axis=0) - r
        na, nb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
        ok = (na > 1e-9) & (nb > 1e-9)
        c = np.full(len(r), 1.0)
        c[ok] = (a[ok] * b[ok]).sum(1) / (na[ok] * nb[ok])
        out += [r[i] for i in np.where(c < math.cos(math.radians(graus)))[0]]
    return out


def _encaixe_na_linha(contorno, pc, S, tam, girar) -> dict | None:
    """Encaixe com a linha num ponto cardinal (o caso comum): o contorno inteiro tem de cair sobre o corte (só nesse
    sentido — perfil vizinho encostado no mesmo corpo sólido sobra no corte e não atrapalha). None = não encaixou."""
    from scipy.spatial import cKDTree
    from .sw_encaixe import buscar as _buscar
    arv = cKDTree(S)
    pontos = pontos_cardinais(contorno)
    grade = np.radians(np.arange(0, 360, 3.0)) if girar else np.zeros(1)
    limite = max(0.003 * tam, 0.6)                      # a malha do SOLIDWORKS erra ~0,3 mm

    def buscar(ancoras):                                # grade âncora × ângulo + refino (nucleo.sw_encaixe)
        return _buscar(arv, S, pc, ancoras, grade, girar)

    # 1º os pontos cardinais (o comum); depois os vértices do perfil ("Localizar perfil" do SOLIDWORKS: a linha
    # passa num vértice do esboço) → ponto cardinal mais perto + deslocamento do nó
    e0, pk, t0 = buscar([pontos[10]] + [pontos[c] for c in pontos if c != 10])
    vert = _vertices(contorno) if e0 > limite else []
    if vert:
        e1, pk1, t1 = buscar(vert)
        if e1 < e0:
            e0, pk, t0 = e1, pk1, t1
    if e0 > limite:
        return None
    ang = round(math.degrees(t0) % 360.0, 2)
    for alvo in (0.0, 90.0, 180.0, 270.0, 360.0):
        if abs(ang - alvo) < 0.15:
            ang = alvo % 360.0
    return {"ang": ang, "erro": e0, "linha": np.array(pk, float)}


def insercao(contorno, linha, s: dict) -> tuple[int, np.ndarray]:
    """Ponto cardinal mais próximo da linha e o resto (x = 3, y = 2 no sistema do perfil) = nó − ponto cardinal."""
    pontos = pontos_cardinais(contorno)
    linha = np.asarray(linha, float)
    k = min(pontos, key=lambda c: np.linalg.norm(pontos[c] - linha))
    if np.linalg.norm(pontos[10] - linha) - np.linalg.norm(pontos[k] - linha) < 0.05:
        k = 10                                              # empate (tubo, perfil duplamente simétrico): centroide
    return k, linha - pontos[k]


def _base_barra(a, b):
    from .perfil_3d import eixos_barra
    return eixos_barra(a, b, 0.0)


def corte_2d(barra: dict) -> np.ndarray:
    """Pontos do corte do sólido em coordenadas (3, 2) da barra sem rotação, origem no meio da linha."""
    a, b = np.asarray(barra["a"], float), np.asarray(barra["b"], float)
    _, e2, e3 = _base_barra(a, b)
    q = np.asarray(barra["corte"], float) - (a + b) / 2
    return np.c_[q @ e3, q @ e2]
