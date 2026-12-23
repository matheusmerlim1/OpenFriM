"""Planos do esboço (Plano, planos base, 3D, deslocado, por 3 pontos) e geometria 2D básica."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np


T_PLANOS = "OPENSEES INTERFACE - ESBOCO PLANOS"


T_LINHAS = "OPENSEES INTERFACE - ESBOCO LINHAS"


T_ARCOS = "OPENSEES INTERFACE - ESBOCO ARCOS"


T_PONTOS = "OPENSEES INTERFACE - ESBOCO PONTOS"


T_RELACOES = "OPENSEES INTERFACE - ESBOCO RELACOES"


T_COTAS = "OPENSEES INTERFACE - ESBOCO COTAS"


T_ESBOCOS = "OPENSEES INTERFACE - ESBOCOS"


T_CHAPAS = "OPENSEES INTERFACE - CHAPAS"
T_CANTOS = "OPENSEES INTERFACE - CANTOS"
T_ACESSORIOS = "OPENSEES INTERFACE - ACESSORIOS"


@dataclass
class Plano:
    nome: str
    origem: np.ndarray
    u: np.ndarray            # eixo horizontal do esboço (unitário)
    v: np.ndarray            # eixo vertical do esboço (unitário, ⟂ u)
    refs: list | None = None  # plano por referências: os itens do PropertyManager (regenerar.py o refaz)
    idx: int = 0              # qual dos n planos que as referências dão
    inv: bool = False         # normal invertida

    @property
    def normal(self) -> np.ndarray:
        return np.cross(self.u, self.v)

    def para_3d(self, uv) -> np.ndarray:
        return self.origem + self.u * uv[0] + self.v * uv[1]

    def para_2d(self, p) -> np.ndarray:
        d = np.asarray(p, float) - self.origem
        return np.array([d @ self.u, d @ self.v])

    def distancia(self, p) -> float:
        return float((np.asarray(p, float) - self.origem) @ self.normal)

    def raio(self, a, b):
        """Interseção da reta a→b (mundo) com o plano; None se paralela."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        den = (b - a) @ self.normal
        if abs(den) < 1e-12:
            return None
        return a + (b - a) * (((self.origem - a) @ self.normal) / den)


_X, _Y, _Z = np.eye(3)


def plano_base(base: str, cota: float = 0.0) -> Plano:
    """Planos como os do SOLIDWORKS com Z para cima: XY (planta, Z = cota), XZ (elevação, Y = cota),
    YZ (elevação lateral, X = cota)."""
    if base == "XY":
        return Plano(f"Plano XY (Z = {cota:g})", _Z * cota, _X.copy(), _Y.copy())
    if base == "XZ":
        return Plano(f"Plano XZ (Y = {cota:g})", _Y * cota, _X.copy(), _Z.copy())
    if base == "YZ":
        return Plano(f"Plano YZ (X = {cota:g})", _X * cota, _Y.copy(), _Z.copy())
    raise ValueError(base)


ESBOCO_3D = "Esboço 3D"


BASES_3D = ("XY", "XZ", "YZ", "livre")      # ordem do Tab no esboço 3D (como o SOLIDWORKS: XY → YZ → ZX)


def eixos_alinhados(normal) -> tuple[np.ndarray, np.ndarray]:
    """(u, v) do esboço num plano de normal qualquer, alinhados aos planos globais como no SOLIDWORKS: plano em pé
    ou inclinado → v = Z projetado no plano (para cima), u = v × n (deitado, para a direita de quem olha da normal);
    plano horizontal → v = Y, u = ±X. Assim o esboço nunca abre girado nem de cabeça para baixo."""
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    cima = _Z if abs(n @ _Z) < 1 - 1e-6 else _Y
    v = cima - (cima @ n) * n
    v /= np.linalg.norm(v)
    return np.cross(v, n), v


def plano_3d(base: str, ponto=None) -> Plano:
    """Plano que o cursor segue no esboço 3D: o plano base passando pelo ponto (o último clicado). 'livre' usa XY
    só para o desenho da grade — o ponto tem de cair numa ponta/nó existente."""
    q = np.zeros(3) if ponto is None else np.asarray(ponto, float)
    b = "XY" if base == "livre" else base
    cota = {"XY": q[2], "XZ": q[1], "YZ": q[0]}[b]
    p = plano_base(b, float(cota))
    p.nome = ESBOCO_3D
    return p


def proxima_base_3d(base: str) -> str:
    return BASES_3D[(BASES_3D.index(base) + 1) % len(BASES_3D)] if base in BASES_3D else BASES_3D[0]


def plano_deslocado(p: Plano, d: float, nome: str | None = None) -> Plano:
    return Plano(nome or f"{p.nome} + {d:g}", p.origem + p.normal * d, p.u.copy(), p.v.copy())


def plano_3_pontos(a, b, c, nome: str = "Plano por 3 pontos") -> Plano:
    a, b, c = (np.asarray(x, float) for x in (a, b, c))
    u = b - a
    if np.linalg.norm(u) < 1e-9:
        raise ValueError("os dois primeiros pontos coincidem")
    u /= np.linalg.norm(u)
    n = np.cross(u, c - a)
    if np.linalg.norm(n) < 1e-9:
        raise ValueError("os 3 pontos estão alinhados")
    n /= np.linalg.norm(n)
    u, v = eixos_alinhados(n)
    return Plano(nome, a, u, v)


def retangulo(p: Plano, uv1, uv2) -> list[tuple[np.ndarray, np.ndarray]]:
    (u1, v1), (u2, v2) = uv1, uv2
    if abs(u2 - u1) < 1e-9 or abs(v2 - v1) < 1e-9:
        raise ValueError("retângulo sem área")
    cantos = [p.para_3d(c) for c in ((u1, v1), (u2, v1), (u2, v2), (u1, v2))]
    return [(cantos[k], cantos[(k + 1) % 4]) for k in range(4)]


def travar_hv(uv_ant, uv, graus: float = 5.0):
    """Relação horizontal/vertical automática (como o SOLIDWORKS): perto de 0°/90° no plano, alinha."""
    d = np.asarray(uv, float) - np.asarray(uv_ant, float)
    if np.linalg.norm(d) < 1e-9:
        return np.asarray(uv, float), ""
    ang = abs(np.degrees(np.arctan2(d[1], d[0]))) % 180
    if ang < graus or ang > 180 - graus:
        return np.array([uv[0], uv_ant[1]]), "H"
    if abs(ang - 90) < graus:
        return np.array([uv_ant[0], uv[1]]), "V"
    return np.asarray(uv, float), ""


def intersecao_2d(a1, b1, a2, b2, tol: float = 1e-6):
    """Ponto onde dois segmentos (no plano) se cruzam; None se paralelos ou se o cruzamento cai fora de algum."""
    a1, b1, a2, b2 = (np.asarray(x, float) for x in (a1, b1, a2, b2))
    d1, d2 = b1 - a1, b2 - a2
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return None
    w = a2 - a1
    s = (w[0] * d2[1] - w[1] * d2[0]) / den
    t = (w[0] * d1[1] - w[1] * d1[0]) / den
    if -tol <= s <= 1 + tol and -tol <= t <= 1 + tol:
        return a1 + d1 * s
    return None


def ponto_digitado(uv_ant, du=None, dv=None, comprimento=None, angulo=None):
    """Próximo ponto por Δu/Δv ou por comprimento e ângulo (graus a partir do eixo u do plano)."""
    if comprimento is not None:
        a = np.radians(angulo or 0.0)
        return np.asarray(uv_ant, float) + comprimento * np.array([np.cos(a), np.sin(a)])
    return np.asarray(uv_ant, float) + np.array([du or 0.0, dv or 0.0])
