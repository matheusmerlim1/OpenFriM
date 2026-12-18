"""Filtros vetorizados (numpy) para buscas geométricas que antes percorriam o modelo inteiro em Python.

Cada filtro é LARGO (folga de 0,01 mm): devolve um superconjunto dos itens que passam no teste exato. O chamador
refaz o teste exato, com a mesma expressão de antes, só nos candidatos — o resultado não muda, só o tempo
(pedido de 16/dez: abrir um conjunto do SOLIDWORKS com ~1 000 tubos levava ~40 s na montagem do modelo)."""
from __future__ import annotations

import numpy as np

FOLGA = 0.01                                     # mm — margem do filtro largo (o teste exato decide)


def cruz(a, b) -> np.ndarray:
    """np.cross de vetores de 3 (ou linhas n × 3) sem o custo fixo dela (moveaxis, broadcast: ~60 µs por chamada —
    1 s ao refazer o andaime grande, 18/dez). As mesmas contas na mesma ordem (a1·b2 − a2·b1, …): resultado igual
    bit a bit (testes/test_tempo_regerar.py)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    a0, a1, a2 = a[..., 0], a[..., 1], a[..., 2]
    b0, b1, b2 = b[..., 0], b[..., 1], b[..., 2]
    return np.stack([a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0], axis=-1)


def pontos(seq) -> np.ndarray:
    """Lista de pontos (arrays/tuplas de 3) → matriz n × 3."""
    lst = list(seq)
    return np.array(lst, float).reshape(-1, 3) if lst else np.empty((0, 3))


def perto(P: np.ndarray, p, tol: float) -> np.ndarray:
    """Índices de P a até ~tol de p."""
    if not len(P):
        return np.empty(0, int)
    d = P - np.asarray(p, float)
    return np.flatnonzero(np.einsum("ij,ij->i", d, d) <= (tol + FOLGA) ** 2)


def no_vao(P: np.ndarray, a, u, L: float, tol: float) -> np.ndarray:
    """Índices de P que caem no vão da reta a + s·u (tol < s < L − tol) a até ~tol do eixo."""
    if not len(P):
        return np.empty(0, int)
    w = P - np.asarray(a, float)
    s = w @ np.asarray(u, float)
    d2 = np.einsum("ij,ij->i", w, w) - s * s
    return np.flatnonzero((s > tol - FOLGA) & (s < L - tol + FOLGA) & (d2 <= (tol + FOLGA) ** 2))


def eixos_com_ponto(A: np.ndarray, B: np.ndarray, p, tol: float) -> np.ndarray:
    """Índices k das retas A[k]→B[k] (comprimento > tol) cujo vão passa a até ~tol de p."""
    if not len(A):
        return np.empty(0, int)
    D = B - A
    L = np.sqrt(np.einsum("ij,ij->i", D, D))
    ok = L > tol - FOLGA
    U = np.divide(D, L[:, None], out=np.zeros_like(D), where=L[:, None] > 0)
    w = np.asarray(p, float) - A
    s = np.einsum("ij,ij->i", w, U)
    d2 = np.einsum("ij,ij->i", w, w) - s * s
    return np.flatnonzero(ok & (s > tol - FOLGA) & (s < L - tol + FOLGA) & (d2 <= (tol + FOLGA) ** 2))


def nos_perto_de(juntas: dict, pts, tol: float) -> list:
    """Nós (na ordem do dicionário) a até tol de algum dos pontos: o mesmo teste exato de antes
    (np.linalg.norm(c − p) <= tol) só nos candidatos do filtro largo (antes: nós × pontos em Python)."""
    pts = list(pts)
    if not juntas or not pts:
        return []
    ks, J = list(juntas), pontos(juntas.values())
    cand = set()
    for p in pts:
        cand.update(perto(J, p, tol).tolist())
    return [ks[k] for k in sorted(cand) if any(np.linalg.norm(juntas[ks[k]] - p) <= tol for p in pts)]


def nos_no_eixo(juntas: dict, a, u, L: float, tol: float) -> set:
    """Nós a até ~tol da reta a + s·u com −tol ≤ s ≤ L + tol (filtro largo: superconjunto dos que passam no teste
    exato |(p − a) × u| ≤ tol e −tol ≤ (p − a)·u ≤ L + tol)."""
    if not juntas:
        return set()
    ks, w = list(juntas), pontos(juntas.values()) - np.asarray(a, float)
    s = w @ np.asarray(u, float)
    d2 = np.einsum("ij,ij->i", w, w) - s * s
    ok = (s >= -tol - FOLGA) & (s <= L + tol + FOLGA) & (d2 <= (tol + FOLGA) ** 2 + FOLGA)
    return {ks[k] for k in np.flatnonzero(ok)}


def na_reta(p, a, b, tol: float) -> bool:
    """p sobre o segmento a–b (a até tol do eixo, até tol além das pontas)."""
    u = b - a
    L = float(np.linalg.norm(u))
    s = float((p - a) @ u / L)
    return -tol <= s <= L + tol and float(np.linalg.norm(np.cross(p - a, u / L))) <= tol


def linhas_perto(linhas: list, a, b, tol: float) -> list:
    """Linhas do esboço ({"a", "b"}) com as pontas perto de a e b, em qualquer sentido (filtro largo)."""
    if not linhas:
        return []
    A, B = pontos(ln["a"] for ln in linhas), pontos(ln["b"] for ln in linhas)

    def n(X, p):
        return np.sqrt(((X - np.asarray(p, float)) ** 2).sum(1))
    d = np.minimum(n(A, a) + n(B, b), n(A, b) + n(B, a))
    return [linhas[k] for k in np.flatnonzero(d <= 2 * tol + FOLGA)]


class IndiceNos:
    """Grade de nós para achar "o nó existente a até tol" sem varrer o modelo (nucleo.ligar_tubos: milhares de nós
    novos num andaime). Devolve o mesmo nó que adicionar_no: o primeiro, na ordem do dicionário, a até tol. Vale
    enquanto os nós só entram por aqui (quem cria: `no()`); não acompanha nó movido por fora."""

    def __init__(self, m, tam: float = 25.0):
        self.m, self.tam, self.grade, self.ordem = m, float(tam), {}, {}
        for j, p in m.juntas.items():
            self._por(j, p)
        self.prox = max(m.juntas, default=0) + 1

    def _cel(self, p) -> tuple:
        return tuple(int(np.floor(float(x) / self.tam)) for x in p)

    def _por(self, j: int, p):
        self.ordem[j] = len(self.ordem)
        self.grade.setdefault(self._cel(p), []).append(j)

    def no(self, p, tol: float) -> int:
        p = np.asarray(p, float)
        c = self._cel(p)
        r = int(np.ceil(tol / self.tam))
        achados = [j for dx in range(-r, r + 1) for dy in range(-r, r + 1) for dz in range(-r, r + 1)
                   for j in self.grade.get((c[0] + dx, c[1] + dy, c[2] + dz), ())
                   if j in self.m.juntas and np.linalg.norm(self.m.juntas[j] - p) <= tol]
        if achados:
            return min(achados, key=self.ordem.__getitem__)
        j = max(self.prox, max(self.m.juntas, default=0) + 1) if self.prox in self.m.juntas else self.prox
        self.m.juntas[j] = p
        self._por(j, p)
        self.prox = j + 1
        return j


class IndiceEixos:
    """Grade das retas A[k]→B[k] para eixos_com_ponto sem varrer todas a cada ponto (importar_linhas: ~7 000 pontos ×
    ~7 000 barras ao refazer o andaime grande, 2,3 s, 18/dez). Cada reta entra nas células da sua caixa (folga
    tol + 2·FOLGA): quem passa no filtro de eixos_com_ponto está nela. com_ponto devolve os MESMOS índices de
    eixos_com_ponto(A, B, p, tol) — a mesma conta, só nas retas da célula do ponto (e nas longas demais, sempre).
    A grade só é montada depois de POUCAS consultas varrendo tudo (montar custa ~100 varreduras: uma feature pequena
    num modelo grande faz poucas consultas)."""

    MAX_CEL = 4096                               # reta com mais células que isso fica na lista "sempre"
    VARRER = 100                                 # consultas antes de montar a grade

    def __init__(self, A: np.ndarray, B: np.ndarray, tol: float, tam: float = 500.0):
        self.A, self.B, self.tol, self.tam = A, B, float(tol), float(tam)
        self.grade, self.sempre, self.n = None, [], 0

    def _montar(self):
        A, B, tam = self.A, self.B, self.tam
        self.grade = {}
        f = self.tol + 2 * FOLGA
        if not len(A):
            return
        lo = np.floor((np.minimum(A, B) - f) / tam).astype(int)
        hi = np.floor((np.maximum(A, B) + f) / tam).astype(int)
        for k in range(len(A)):
            (x0, y0, z0), (x1, y1, z1) = lo[k], hi[k]
            if (x1 - x0 + 1) * (y1 - y0 + 1) * (z1 - z0 + 1) > self.MAX_CEL:
                self.sempre.append(k)
                continue
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    for z in range(z0, z1 + 1):
                        self.grade.setdefault((x, y, z), []).append(k)

    def com_ponto(self, p) -> np.ndarray:
        p = np.asarray(p, float)
        self.n += 1
        if self.grade is None:
            if self.n <= self.VARRER:
                return eixos_com_ponto(self.A, self.B, p, self.tol)
            self._montar()
        cel = tuple(int(v) for v in np.floor(p / self.tam))
        c = self.grade.get(cel, [])
        if self.sempre:
            c = sorted(set(c) | set(self.sempre))
        if not c:
            return np.empty(0, int)
        c = np.asarray(c, int)                   # células preenchidas em ordem crescente de k: já ordenado
        return c[eixos_com_ponto(self.A[c], self.B[c], p, self.tol)]
