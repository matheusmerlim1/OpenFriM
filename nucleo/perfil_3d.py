"""Forma real do perfil em 3D (como o Membro estrutural do SOLIDWORKS): contorno da seção no plano dos eixos locais
2–3 da barra, posicionado pelo ponto de inserção (cardinal point do SAP2000) e girado pelo ângulo da barra.

Coordenadas da seção: (a3, a2) — a2 ao longo do eixo local 2 (altura d = t3), a3 ao longo do eixo local 3
(largura b = t2), com a origem no centro da caixa envolvente. Convenções iguais às da análise
(nucleo.conversor_sap._offset_cardinal): U com as abas para +3 (dorso em −3); cantoneira com o talão em (−2, +3).
"""
from __future__ import annotations

import math

import numpy as np

# posição do nó na caixa envolvente para os pontos 1–9 (fração de b/2 em 3 e de d/2 em 2), como no SAP2000:
# 1 base-esquerda … 5 centro … 9 topo-direita (sinais conferidos contra o SAP2000 em conversor_sap)
CAIXA = {1: (-1, -1), 2: (0, -1), 3: (1, -1), 4: (-1, 0), 5: (0, 0), 6: (1, 0), 7: (-1, 1), 8: (0, 1), 9: (1, 1)}


def _circulo(r, n=24):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[r * np.cos(t), r * np.sin(t)]


def _contorno_catalogo(s: dict):
    """Contorno real do perfil editado ou do catálogo (biblioteca do SOLIDWORKS, com raios), no centro da caixa."""
    if s.get("Editado"):                             # perfil editado à mão (com os raios)
        from .perfil_editavel import aneis as aneis_ed
        e = dict(s["Editado"])
        try:
            rs = aneis_ed(e.pop("forma"), e)
        except (ValueError, KeyError):
            return None
        if abs(float(s.get("t3", 0) or 0) - e.get("d", 0)) <= 0.01 * max(e.get("d", 0), 1):
            return rs
        return None
    if s.get("Contorno"):                            # perfil lido do SOLIDWORKS (esboço do membro)
        try:
            return [np.asarray(a, float).reshape(-1, 2) for a in s["Contorno"]]
        except (ValueError, TypeError):
            return None
    from .edicao.secoes import entrada                # catálogo inteiro só se já lido (abrir logo ao iniciar)
    c = entrada(s.get("Perfil") or s.get("SectionName"))
    if not c or "contorno" not in c:
        return None
    d, b = float(s.get("t3", 0) or 0), float(s.get("t2", 0) or 0)
    if (d and abs(d - c["d"]) > 0.01 * c["d"]) or (b and abs(b - c["bf"]) > 0.01 * c["bf"]):
        return None                                  # seção editada à mão: vale a forma pelas dimensões
    return [np.asarray(a, float) for a in c["contorno"]]


def aneis(s: dict) -> list[np.ndarray]:
    """Contorno(s) da seção [(a3, a2), …]; o 1º é o externo, os demais são furos (tubo, caixão)."""
    c = _contorno_catalogo(s)
    if c is not None:
        return c
    sh = str(s.get("Shape", ""))
    d = float(s.get("t3", 0) or 0)
    b = float(s.get("t2", 0) or 0)
    if sh in ("Pipe", "Circle") and b <= 0:                   # seção redonda: largura = diâmetro
        b = d
    tf = float(s.get("tf", 0) or 0) or max(d, b) * 0.08
    tw = float(s.get("tw", 0) or 0) or max(d, b) * 0.06
    if d <= 0 or b <= 0:                                      # seção só com propriedades: quadrado equivalente
        a = math.sqrt(max(float(s.get("Area", 0) or 0), 1.0))
        return [np.array([[-a / 2, -a / 2], [a / 2, -a / 2], [a / 2, a / 2], [-a / 2, a / 2]])]
    h, w = d / 2, b / 2
    if sh in ("Pipe", "Circle"):
        out = [_circulo(h)]
        if sh == "Pipe" and 0 < tw < h:
            out.append(_circulo(h - tw))
        return out
    if sh == "Box/Tube":
        ext = np.array([[-w, -h], [w, -h], [w, h], [-w, h]])
        if tw < w and tf < h:
            return [ext, np.array([[-w + tw, -h + tf], [w - tw, -h + tf], [w - tw, h - tf], [-w + tw, h - tf]])]
        return [ext]
    if sh == "I/Wide Flange":
        return [np.array([[-w, -h], [w, -h], [w, -h + tf], [tw / 2, -h + tf], [tw / 2, h - tf], [w, h - tf],
                          [w, h], [-w, h], [-w, h - tf], [-tw / 2, h - tf], [-tw / 2, -h + tf], [-w, -h + tf]])]
    if sh == "Channel":                                       # dorso (alma) em −3, abas para +3
        return [np.array([[-w, -h], [w, -h], [w, -h + tf], [-w + tw, -h + tf], [-w + tw, h - tf], [w, h - tf],
                          [w, h], [-w, h]])]
    if sh == "Tee":                                           # mesa em cima (+2)
        return [np.array([[-tw / 2, -h], [tw / 2, -h], [tw / 2, h - tf], [w, h - tf], [w, h], [-w, h], [-w, h - tf],
                          [-tw / 2, h - tf]])]
    if sh in ("Angle", "Double Angle"):                       # talão em (−2, +3)
        return [np.array([[w, -h], [w, h], [w - tw, h], [w - tw, -h + tf], [-w, -h + tf], [-w, -h]])]
    return [np.array([[-w, -h], [w, -h], [w, h], [-w, h]])]   # retangular / desconhecida: caixa


def centroide(anel: np.ndarray) -> np.ndarray:
    x, y = anel[:, 0], anel[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    c = x * y1 - x1 * y
    A = c.sum() / 2
    if abs(A) < 1e-12:
        return anel.mean(axis=0)
    return np.array([((x + x1) * c).sum(), ((y + y1) * c).sum()]) / (6 * A)


def _dentro(p, anel: np.ndarray) -> bool:
    """Ponto p estritamente dentro do polígono (raio horizontal)."""
    x, y = anel[:, 0], anel[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cruza = (y > p[1]) != (y1 > p[1])
    xc = x[cruza] + (p[1] - y[cruza]) * (x1[cruza] - x[cruza]) / (y1[cruza] - y[cruza])
    return int((xc > p[0]).sum()) % 2 == 1


def centroide_secao(rs: list[np.ndarray]) -> np.ndarray:
    """Centroide da seção (externo menos furos). Anel que não fica dentro do 1º é outra peça e SOMA — as 2
    cantoneiras da 2L/2LU (18/dez: antes as duas áreas se anulavam e o centroide ia ao infinito, sólido sumia)."""
    def area(r):
        x, y = r[:, 0], r[:, 1]
        return abs((x * np.roll(y, -1) - np.roll(x, -1) * y).sum()) / 2
    A = [area(r) * (-1 if k and _dentro(centroide(r), rs[0]) else 1) for k, r in enumerate(rs)]
    return sum(a * centroide(r) for a, r in zip(A, rs)) / sum(A)


def deslocamento_caixa(cardinal: int, s: dict, rs: list[np.ndarray] | None = None) -> np.ndarray:
    """(a3, a2) do centro da caixa da seção em relação ao nó (o eixo da barra passa pelo ponto de inserção)."""
    rs = aneis(s) if rs is None else rs
    allp = np.vstack(rs)
    w, h = (allp.max(axis=0) - allp.min(axis=0)) / 2
    if cardinal in CAIXA:
        f3, f2 = CAIXA[cardinal]
        return np.array([f3 * w, -f2 * h])                    # mesma convenção de conversor_sap._offset_cardinal
    return -centroide_secao(rs)                               # 10 centroide / 11 centro de cisalhamento (≈ centroide)


def eixos_barra(xi, xj, ang: float = 0.0):
    """Eixos locais 1, 2, 3 como o SAP2000 (igual a ModeloSAP.eixos): 2 = projeção de +Z (vertical → +X), girado."""
    xi, xj = np.asarray(xi, float), np.asarray(xj, float)
    x1 = (xj - xi) / np.linalg.norm(xj - xi)
    if abs(x1[2]) > 1 - 1e-6:
        e2 = np.array([1.0, 0, 0])
    else:
        z = np.array([0, 0, 1.0])
        e2 = z - (z @ x1) * x1
        e2 /= np.linalg.norm(e2)
    e3 = np.cross(x1, e2)
    a = math.radians(ang or 0.0)
    if a:
        e2, e3 = math.cos(a) * e2 + math.sin(a) * e3, -math.sin(a) * e2 + math.cos(a) * e3
    return x1, e2, e3


def aneis_3d(xi, xj, s: dict, cardinal: int = 10, ang: float = 0.0) -> list[np.ndarray]:
    """Contornos da seção na ponta i, já no espaço (ponto de inserção e rotação aplicados)."""
    _, e2, e3 = eixos_barra(xi, xj, ang)
    rs = aneis(s)
    n = int(s.get("Tubos", 1) or 1)
    if s.get("FeixeOffsets"):                        # feixe em ação conjunta: cada tubo onde está (d3, d2)
        from .feixe_conjunto import offsets
        rs = [r + np.array([d3, d2]) for d2, d3 in offsets(s) for r in rs]
    elif n > 1:                                        # feixe (andaime): n tubos lado a lado, com folga de 25 % do Ø
        D = 1.25 * float(s.get("t3", 0) or 0)       # para cada tubo aparecer separado (pedido de 15/dez)
        rs = [r + np.array([(k - (n - 1) / 2) * D, 0.0]) for k in range(n) for r in rs]
    c = deslocamento_caixa(int(cardinal or 10), s, rs)
    if s.get("FeixeOffsets") and int(cardinal or 10) in (10, 11):
        c = np.zeros(2)                              # offsets já em torno do centroide do feixe
    xi = np.asarray(xi, float)
    return [np.array([xi + (p[0] + c[0]) * e3 + (p[1] + c[1]) * e2 for p in r]) for r in rs]


def solido(m, f: int):
    """(anéis 3D na ponta i, vetor do eixo) da barra f do modelo."""
    b = m.barras[f]
    s = m.secoes.get(b.get("secao"), {})
    xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
    if b.get("jt_off"):                              # deslocamento do nó (SAP2000 / SOLIDWORKS): o sólido acompanha
        from .conversor_sap import deslocamentos_no
        oi, oj = deslocamentos_no(m, f)
        xi, xj = xi + oi, xj + oj
    return aneis_3d(xi, xj, s, int(b.get("cardinal", 10) or 10), float(b.get("ang", 0.0) or 0.0)), xj - xi
