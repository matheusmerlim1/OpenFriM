"""Áreas (como as do SAP2000): polígono de 3 ou 4 nós com uma seção de área que diz o que ela faz na análise.

Tipos (CSI Analysis Reference Manual, cap. 5 "Constraints" e cap. 10 "The Shell Element"):
- "carga"      — seção None do SAP2000: sem rigidez; só distribui a carga de área às barras das bordas
                 (uma direção ou duas direções).
- "diafragma"  — Diaphragm Constraint: os nós andam juntos, rígidos no plano da área (u1, u2, r3 — eqs. 5-2);
                 fora do plano (flexão) não muda nada. A carga vai às barras das bordas, como na "carga".
- "corpo"      — Body Constraint: os nós andam juntos como corpo rígido nos 6 GDL (eqs. 5-1).
- "membrana"   — casca só de membrana (forças no plano + giro normal): rigidez e tensão no plano.
- "placa"      — só flexão (w, rotações no plano).
- "casca"      — membrana + flexão (Shell): rigidez completa, tensões de membrana e de flexão (topo/fundo).

Elemento de casca plano de 4 nós (triângulo = quadrilátero com o último nó repetido): membrana Q4 com modos
incompatíveis (Wilson–Taylor, condensados) + placa de Mindlin MITC4 (Bathe–Dvorkin) + mola pequena no giro normal
(drilling). As áreas de casca são divididas numa malha de quadriláteros de lado ≤ ``tamanho`` (como o Auto Mesh do
SAP2000); a borda reaproveita os nós das barras que caem no mesmo ponto.

Unidades: N, mm, MPa. Cargas de área em N/mm² (1 kN/m² = 1e-3 N/mm²).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

TIPOS = {"carga": "Só distribui a carga (None)", "diafragma": "Diafragma rígido (rígida no plano)",
         "corpo": "Corpo rígido (Body)", "membrana": "Membrana (tensão no plano)",
         "placa": "Placa (só flexão)", "casca": "Casca (membrana + flexão)"}
COM_RIGIDEZ = ("membrana", "placa", "casca")
RESTRICAO = ("diafragma", "corpo")
PARA_BARRAS = ("carga", "diafragma", "corpo")        # carga de área vai às barras das bordas
# tipo → (AreaType, Type) da tabela AREA SECTION PROPERTIES do SAP2000
SAP_TIPO = {"membrana": "Membrane", "placa": "Plate-Thick", "casca": "Shell-Thick"}
DE_SAP = {"Membrane": "membrana", "Plate-Thin": "placa", "Plate-Thick": "placa", "Shell-Thin": "casca",
          "Shell-Thick": "casca", "Shell-Layered": "casca"}
DIRECOES = {"Gravidade (−Z)": (0.0, 0.0, -1.0), "+X": (1.0, 0.0, 0.0), "−X": (-1.0, 0.0, 0.0),
            "+Y": (0.0, 1.0, 0.0), "−Y": (0.0, -1.0, 0.0), "+Z": (0.0, 0.0, 1.0), "−Z": (0.0, 0.0, -1.0)}
NORMAL = "Normal à área (eixo 3)"          # perpendicular ao plano da área (eixo local 3, regra da mão direita)
OPCOES_DIRECAO = [*DIRECOES, NORMAL]       # o que os painéis oferecem (a normal vira vetor global ao aplicar)
KAPPA = 5.0 / 6.0
DRILL = 1e-4                    # mola do giro normal = DRILL · E·t·A (só para não ficar singular)


@dataclass
class CargaArea:
    area: int
    direcao: np.ndarray             # unitário, eixos globais SAP
    q: float                        # N/mm² (por área real)


def secao_area_padrao(tipo: str = "carga", material: str = "", espessura: float = 0.0,
                      distribuicao: str = "Two way") -> dict:
    return {"tipo": tipo, "Material": material, "espessura": float(espessura), "distribuicao": distribuicao}


def validar_secao(nome: str, s: dict, materiais: dict) -> None:
    if s.get("tipo") not in TIPOS:
        raise ValueError(f"seção de área {nome}: tipo {s.get('tipo')!r} inválido")
    if s["tipo"] in COM_RIGIDEZ:
        if not float(s.get("espessura", 0) or 0) > 0:
            raise ValueError(f"seção de área {nome}: espessura > 0")
        if s.get("Material") not in materiais:
            raise ValueError(f"seção de área {nome}: material {s.get('Material')!r} não existe")
    if s.get("distribuicao", "Two way") not in ("One way", "Two way"):
        raise ValueError(f"seção de área {nome}: distribuição One way ou Two way")


# ---- geometria ------------------------------------------------------------------------------------------------------
def cantos(m, a: int) -> np.ndarray:
    return np.array([m.juntas[j] for j in m.areas[a]["nos"]], float)


def plano(P: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(centro, e1, e2, e3) do plano médio: e3 = normal (regra da mão direita na ordem dos nós), e1 ao longo do
    1º lado — eixos locais da área como os do SAP2000 (1 e 2 no plano, 3 normal)."""
    P = np.asarray(P, float)
    c = P.mean(axis=0)
    n = np.zeros(3)
    for k in range(len(P)):                              # Newell: normal de polígono qualquer
        a, b = P[k], P[(k + 1) % len(P)]
        n += np.cross(a - c, b - c)
    if np.linalg.norm(n) < 1e-12:
        raise ValueError("área sem superfície (nós alinhados ou repetidos)")
    e3 = n / np.linalg.norm(n)
    e1 = P[1] - P[0]
    e1 -= (e1 @ e3) * e3
    e1 /= np.linalg.norm(e1)
    return c, e1, np.cross(e3, e1), e3


def area_poligono(P) -> float:
    P = np.asarray(P, float)
    c = P.mean(axis=0)
    return 0.5 * float(np.linalg.norm(sum(np.cross(P[k] - c, P[(k + 1) % len(P)] - c) for k in range(len(P)))))


def malha(P: np.ndarray, tamanho: float) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    """Quadrilátero → grade n1 × n2 (mapeamento bilinear) com lado ≤ tamanho; triângulo → 1 elemento degenerado.
    Devolve (pontos (k, 3), elementos [(a, b, c, d)] índices nos pontos), ordem anti-horária como os cantos."""
    P = np.asarray(P, float)
    if len(P) == 3:
        return P.copy(), [(0, 1, 2, 2)]
    if len(P) != 4:
        raise ValueError("área com 3 ou 4 nós")
    L1 = max(np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[3]))
    L2 = max(np.linalg.norm(P[3] - P[0]), np.linalg.norm(P[2] - P[1]))
    n1, n2 = max(1, math.ceil(L1 / tamanho - 1e-9)), max(1, math.ceil(L2 / tamanho - 1e-9))
    s = np.repeat(np.arange(n2 + 1) / n2, n1 + 1)[:, None]      # em lote: as mesmas contas do laço j, i (23/dez)
    r = np.tile(np.arange(n1 + 1) / n1, n2 + 1)[:, None]
    pts = (1 - r) * (1 - s) * P[0] + r * (1 - s) * P[1] + r * s * P[2] + (1 - r) * s * P[3]
    idx = lambda i, j: j * (n1 + 1) + i  # noqa: E731
    elem = [(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)) for j in range(n2) for i in range(n1)]
    return pts, elem


# ---- elemento de casca ----------------------------------------------------------------------------------------------
_G = 1 / math.sqrt(3)
_GAUSS = [(-_G, -_G), (_G, -_G), (_G, _G), (-_G, _G)]
_RN = np.array([-1.0, 1.0, 1.0, -1.0])
_SN = np.array([-1.0, -1.0, 1.0, 1.0])


def _N(r, s):
    return 0.25 * (1 + _RN * r) * (1 + _SN * s)


def _dN(r, s):
    return np.array([0.25 * _RN * (1 + _SN * s), 0.25 * _SN * (1 + _RN * r)])     # (2, 4): d/dr, d/ds


class _Guardados:
    """Resultados guardados por entrada EXATA (bytes das coordenadas e propriedades), os mais recentes primeiro
    (22/dez: cada combinação refazia o plano e a rigidez de todas as cascas — laje de 3 600 elementos, ~2,5 s por
    combinação, mais o plano de novo nas tensões). Mesma entrada → o mesmo resultado, bit a bit."""

    def __init__(self, maximo: int):
        import threading
        from collections import OrderedDict
        self.d, self.maximo, self.trava = OrderedDict(), maximo, threading.Lock()

    def obter(self, chave, calcular):
        with self.trava:
            v = self.d.get(chave)
            if v is not None:
                self.d.move_to_end(chave)
                return v
        v = calcular()
        with self.trava:
            self.d[chave] = v
            while len(self.d) > self.maximo:
                self.d.popitem(last=False)
        return v


_LOCAIS, _RIGIDEZES = _Guardados(100_000), _Guardados(12_000)          # ~40 MB e ~55 MB no máximo


def _so_leitura(*arrs):
    for a in arrs:
        a.setflags(write=False)
    return arrs


def _local(xyz):
    """Coordenadas locais 2D dos 4 nós e a matriz de rotação (linhas = e1, e2, e3) — guardadas por coordenadas."""
    P = np.ascontiguousarray(xyz, float)
    return _LOCAIS.obter(P.tobytes() + str(P.shape).encode(), lambda: _so_leitura(*_local_calc(P)))


def _local_calc(xyz):
    P = np.asarray(xyz, float)
    unicos = [P[0]] + [p for k, p in enumerate(P[1:], 1) if np.linalg.norm(p - P[k - 1]) > 1e-9]
    c, e1, e2, e3 = plano(np.array(unicos))
    R = np.array([e1, e2, e3])
    xy = (P - c) @ R[:2].T
    return xy, R


def _jac(xy, r, s):
    dn = _dN(r, s)
    J = dn @ xy                                       # [[x_r, y_r], [x_s, y_s]]
    return J, np.linalg.det(J), np.linalg.solve(J, dn)   # dN/dx, dN/dy (2, 4)


def _membrana(xy, E, nu, t):
    """Q4 + modos incompatíveis (Wilson–Taylor), condensados: 8 × 8 (u, v por nó)."""
    D = E * t / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    J0, det0, _ = _jac(xy, 0.0, 0.0)
    J0i = np.linalg.inv(J0)
    Kcc, Kci, Kii = np.zeros((8, 8)), np.zeros((8, 4)), np.zeros((4, 4))
    for r, s in _GAUSS:
        _, det, dx = _jac(xy, r, s)
        B = np.zeros((3, 8))
        B[0, 0::2], B[1, 1::2] = dx[0], dx[1]
        B[2, 0::2], B[2, 1::2] = dx[1], dx[0]
        # modos (1 − r²), (1 − s²): derivadas com o jacobiano do centro (correção de Taylor: passa no patch test)
        dP = J0i @ np.array([[-2 * r, 0.0], [0.0, -2 * s]]) * (det0 / det)
        Bi = np.zeros((3, 4))
        Bi[0, 0::2], Bi[1, 1::2] = dP[0], dP[1]
        Bi[2, 0::2], Bi[2, 1::2] = dP[1], dP[0]
        Kcc += B.T @ D @ B * det
        Kci += B.T @ D @ Bi * det
        Kii += Bi.T @ D @ Bi * det
    return Kcc - Kci @ np.linalg.solve(Kii, Kci.T)


def _B_flexao(dx):
    """κ = [∂βx/∂x, ∂βy/∂y, ∂βx/∂y + ∂βy/∂x], βx = θy, βy = −θx; GDL por nó (w, θx, θy)."""
    B = np.zeros((3, 12))
    B[0, 2::3] = dx[0]
    B[1, 1::3] = -dx[1]
    B[2, 2::3] = dx[1]
    B[2, 1::3] = -dx[0]
    return B


def _gamas_cov(xy, r, s):
    """Linhas que dão γr, γs covariantes no ponto (r, s) a partir de (w, θx, θy) dos nós: γr = w,r + x,r βx + y,r βy."""
    dn, n = _dN(r, s), _N(r, s)
    J = dn @ xy                      # sem inverter: no lado degenerado do triângulo J é singular
    out = np.zeros((2, 12))
    for a in range(2):
        out[a, 0::3] = dn[a]
        out[a, 2::3] = J[a, 0] * n          # βx = θy
        out[a, 1::3] = -J[a, 1] * n         # βy = −θx
    return out


def _placa(xy, E, nu, t):
    """Mindlin MITC4 (Bathe–Dvorkin): 12 × 12 (w, θx, θy por nó)."""
    Db = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    Ds = KAPPA * E / (2 * (1 + nu)) * t * np.eye(2)
    gA, gC = _gamas_cov(xy, 0.0, 1.0)[0], _gamas_cov(xy, 0.0, -1.0)[0]      # γr nos pontos (0, ±1)
    gB, gD = _gamas_cov(xy, -1.0, 0.0)[1], _gamas_cov(xy, 1.0, 0.0)[1]      # γs nos pontos (±1, 0)
    K = np.zeros((12, 12))
    for r, s in _GAUSS:
        J, det, dx = _jac(xy, r, s)
        Bb = _B_flexao(dx)
        gcov = np.array([0.5 * (1 + s) * gA + 0.5 * (1 - s) * gC, 0.5 * (1 + r) * gD + 0.5 * (1 - r) * gB])
        Bs = np.linalg.solve(J, gcov)                     # [γr, γs] = J [γx, γy]
        K += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * det
    return K


def k_casca(xyz, E: float, nu: float, t: float, tipo: str = "casca") -> np.ndarray:
    """Rigidez 24 × 24 nos eixos globais do modelo (GDL por nó: ux uy uz rx ry rz) — guardada por entrada exata
    (cópia: quem chama pode mexer)."""
    P = np.ascontiguousarray(xyz, float)
    ch = (P.tobytes(), P.shape, float(E), float(nu), float(t), tipo)
    return _RIGIDEZES.obter(ch, lambda: _k_casca(P, E, nu, t, tipo)).copy()


def _k_casca(xyz, E: float, nu: float, t: float, tipo: str = "casca") -> np.ndarray:
    xy, R = _local(xyz)
    K = np.zeros((24, 24))
    mem = [6 * k + d for k in range(4) for d in (0, 1)]
    pla = [6 * k + d for k in range(4) for d in (2, 3, 4)]
    if tipo in ("membrana", "casca"):
        K[np.ix_(mem, mem)] += _membrana(xy, E, nu, t)
    if tipo in ("placa", "casca"):
        K[np.ix_(pla, pla)] += _placa(xy, E, nu, t)
    A = abs(np.linalg.det(_jac(xy, 0, 0)[0])) * 4
    for k in range(4):
        K[6 * k + 5, 6 * k + 5] += DRILL * E * t * A
    if tipo == "membrana":                                  # sem flexão: mola pequena para w, θx, θy
        for k in range(4):
            for d in (2, 3, 4):
                K[6 * k + d, 6 * k + d] += DRILL * E * t * A * (1 if d > 2 else 1 / A)
    if tipo == "placa":
        for k in range(4):
            for d in (0, 1):
                K[6 * k + d, 6 * k + d] += DRILL * E * t
    T = np.zeros((24, 24))
    for k in range(8):
        T[3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    return T.T @ K @ T


def tensoes(xyz, d, E: float, nu: float, t: float, tipo: str = "casca") -> dict:
    """Tensões no centro do elemento (MPa) a partir dos deslocamentos globais dos 4 nós (4, 6):
    membrana σ11, σ22, σ12; flexão M11, M22, M12 (N·mm/mm); von Mises e normal no topo, no fundo, no meio
    (só membrana) e o pior das faces (vm, normal)."""
    xy, R = _local(xyz)
    d = np.asarray(d, float)
    dl = np.array([np.r_[R @ v[:3], R @ v[3:]] for v in d])
    _, _, dx = _jac(xy, 0.0, 0.0)
    out = {"s11": 0.0, "s22": 0.0, "s12": 0.0, "m11": 0.0, "m22": 0.0, "m12": 0.0}
    if tipo in ("membrana", "casca"):
        eps = np.array([dx[0] @ dl[:, 0], dx[1] @ dl[:, 1], dx[1] @ dl[:, 0] + dx[0] @ dl[:, 1]])
        sig = E / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]) @ eps
        out.update(s11=sig[0], s22=sig[1], s12=sig[2])
    if tipo in ("placa", "casca"):
        u = np.r_[[x for v in dl for x in (v[2], v[3], v[4])]]
        kap = _B_flexao(dx) @ u
        Mv = E * t ** 3 / (12 * (1 - nu * nu)) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]) @ kap
        out.update(m11=Mv[0], m22=Mv[1], m12=Mv[2])
    fb = 6.0 / (t * t)

    def vm(a, b, c):
        return math.sqrt(max(a * a - a * b + b * b + 3 * c * c, 0.0))
    topo = (out["s11"] + fb * out["m11"], out["s22"] + fb * out["m22"], out["s12"] + fb * out["m12"])
    fundo = (out["s11"] - fb * out["m11"], out["s22"] - fb * out["m22"], out["s12"] - fb * out["m12"])
    out["vm_topo"], out["vm_fundo"] = vm(*topo), vm(*fundo)
    out["vm_meio"] = vm(out["s11"], out["s22"], out["s12"])                 # plano médio = só membrana
    out["vm"] = max(out["vm_topo"], out["vm_fundo"])
    out["normal_topo"], out["normal_fundo"] = max(abs(topo[0]), abs(topo[1])), max(abs(fundo[0]), abs(fundo[1]))
    out["normal_meio"] = max(abs(out["s11"]), abs(out["s22"]))
    out["normal"] = max(out["normal_topo"], out["normal_fundo"])
    return out


# ---- restrições (diafragma / corpo) --------------------------------------------------------------------------------
def equacoes(pts: np.ndarray, tipo: str) -> list[list[tuple[int, int, float]]]:
    """Equações de restrição lineares Σ c·u = 0 entre o 1º nó (mestre) e cada outro, em termos de (índice do nó na
    lista, GDL 0–5 global, coeficiente). Diafragma: eqs. 5-2 no plano dos nós; corpo: eqs. 5-1."""
    P = np.asarray(pts, float)
    eqs = []
    if tipo == "corpo":
        for j in range(1, len(P)):
            dxv = P[j] - P[0]
            for a in range(3):            # u_j − u_i − (r_i × Δx)_a = 0
                e = [(j, a, 1.0), (0, a, -1.0)]
                b, c = (a + 1) % 3, (a + 2) % 3
                e += [(0, 3 + b, -dxv[c]), (0, 3 + c, dxv[b])]      # (r × Δx)_a = r_b Δx_c − r_c Δx_b
                eqs.append(e)
                eqs.append([(j, 3 + a, 1.0), (0, 3 + a, -1.0)])
        return eqs
    _, e1, e2, e3 = plano(P)
    for j in range(1, len(P)):
        dxv = P[j] - P[0]
        x1, x2 = dxv @ e1, dxv @ e2
        # u1j − u1i + r3i Δx2 = 0 ; u2j − u2i − r3i Δx1 = 0 ; r3j − r3i = 0 (u1 = e1·u, r3 = e3·r)
        e = [(j, g, e1[g]) for g in range(3)] + [(0, g, -e1[g]) for g in range(3)] + \
            [(0, 3 + g, x2 * e3[g]) for g in range(3)]
        eqs.append(e)
        e = [(j, g, e2[g]) for g in range(3)] + [(0, g, -e2[g]) for g in range(3)] + \
            [(0, 3 + g, -x1 * e3[g]) for g in range(3)]
        eqs.append(e)
        eqs.append([(j, 3 + g, e3[g]) for g in range(3)] + [(0, 3 + g, -e3[g]) for g in range(3)])
    return eqs


def penalizar(K: np.ndarray, nos: list[int], eqs, fator: float = 1e5) -> None:
    """Soma k·c·cᵀ de cada equação (nos = nº 1-based do nó para cada índice da equação); k = fator × o maior termo
    da diagonal de cada GDL da equação dividido pelo coeficiente² (erro relativo ~1/fator)."""
    d = np.maximum(np.abs(np.diag(K)), 1.0)
    for e in eqs:
        idx = np.array([6 * (nos[i] - 1) + g for i, g, _ in e])
        c = np.array([v for _, _, v in e])
        ok = np.abs(c) > 1e-12
        # k·cᵢ² ≥ fator·dᵢ em todo GDL da equação (o braço Δx do giro não pode inflar a penalidade: com fator × o
        # maior termo da diagonal a laje de 4 m ficava com 1e24 e a carga sumia — teste do diafragma, 09/dez)
        kp = fator * max(float(np.max(d[idx[ok]] / c[ok] ** 2)) if ok.any() else 1.0, 1.0)
        K[np.ix_(idx, idx)] += kp * np.outer(c, c)


def nodais_uniforme(P: np.ndarray, elem, q_vetor) -> np.ndarray:
    """Carga uniforme (vetor N/mm²) nos elementos da malha → forças nodais (k, 3) (consistente para Q4: ¼ por nó)."""
    F = np.zeros((len(P), 3))
    P, q = np.asarray(P, float), np.asarray(q_vetor)
    grupos: dict = {}                                  # 22/dez: em lote por nº de nós distintos (era ~0,5 s por
    for i, e in enumerate(elem):                       # combinação numa laje de 3 600 elementos) — mesmas contas
        u = list(dict.fromkeys(e))
        grupos.setdefault(len(u), []).append((i, u))
    if not grupos:
        return F
    ordem, nos, val = [], [], []
    for n, itens in grupos.items():
        idx = np.array([u for _, u in itens], int).reshape(-1, n)
        Q = P[idx]                                     # (m, n, 3)
        c = Q.mean(axis=1)
        s = np.cross(Q[:, 0] - c, Q[:, 1 % n] - c)
        for k in range(1, n):
            s = s + np.cross(Q[:, k] - c, Q[:, (k + 1) % n] - c)
        A = 0.5 * np.linalg.norm(s, axis=1)
        f = q * A[:, None] / n                         # (m, 3)
        for j, (i, _) in enumerate(itens):
            ordem.append(i)
            nos.append(idx[j])
            val.append(np.repeat(f[j][None, :], n, axis=0))
    o = np.argsort(np.array(ordem), kind="stable")     # soma na ordem dos elementos, como o laço de antes
    np.add.at(F, np.concatenate([nos[k] for k in o]), np.concatenate([val[k] for k in o]))
    return F
