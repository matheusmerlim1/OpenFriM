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

# elemento de casca e plano médio: em nucleo/areas_elemento (rodada 20); os mesmos nomes aqui (AR.k_casca, …)
from nucleo import areas_elemento as _AE

(KAPPA, DRILL, plano, _G, _GAUSS, _RN, _SN, _N, _dN, _Guardados, _LOCAIS, _RIGIDEZES, _so_leitura, _local,
 _local_calc, _jac, _membrana, _B_flexao, _gamas_cov, _placa, k_casca, _k_casca, tensoes) = (
    _AE.KAPPA, _AE.DRILL, _AE.plano, _AE._G, _AE._GAUSS, _AE._RN, _AE._SN, _AE._N, _AE._dN, _AE._Guardados,
    _AE._LOCAIS, _AE._RIGIDEZES, _AE._so_leitura, _AE._local, _AE._local_calc, _AE._jac, _AE._membrana,
    _AE._B_flexao, _AE._gamas_cov, _AE._placa, _AE.k_casca, _AE._k_casca, _AE.tensoes)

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


@dataclass
class CargaArea:
    area: int
    direcao: np.ndarray             # unitário, eixos globais SAP
    q: float                        # N/mm² (por área real)
    fatores: tuple | None = None    # erros-39: valor do padrão de nós em cada canto (ordem dos nós)
    face: str | None = None         # erros-39: pressão de superfície do SAP2000 (Bottom/Top; nucleo/sap/pressao_area)
    jp: str | None = None           # erros-39: nome do padrão de nós (Joint Pattern) de onde vieram os fatores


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


TETO_RAYLEIGH = 1e7          # erros-31 (1c): penalidade ≤ isto × cᵀKc/|c|⁴ (o mesmo teto dos constraints de terceiros)


def inclinado(eqs) -> bool:
    """Grupo com o plano INCLINADO (erros-31, 1c): a equação de giro (só GDL de rotação) tem coeficiente do nó ≠
    mestre fora de 0/±1 — a normal e3 do diafragma não é um eixo global. Corpo e diafragma horizontal/vertical: não."""
    return any(all(g >= 3 for _, g, _ in e) and any(i and 1e-12 < abs(v) < 1 - 1e-12 for i, _, v in e) for e in eqs)


def _kp(d: np.ndarray, idx: np.ndarray, c: np.ndarray, fator: float, teto: bool) -> float:
    """fator × o maior dᵢ/cᵢ² da equação (regra das áreas). Erros-31 (1c): no diafragma de plano inclinado (teto) a
    regra sozinha ia a ~1e10 × a diagonal e a solução perdia os dígitos (diafragma de área num andar com degrau de
    300 mm: 0,87 % fora do SAP2000 26; agora 1e-5) — aí vale o teto TETO_RAYLEIGH × Σdᵢcᵢ²/|c|⁴ dos constraints de
    terceiros. Corpo e diafragma horizontal/vertical: a regra de antes, mesmos números."""
    ok = np.abs(c) > 1e-12
    termo = fator * max(float(np.max(d[idx[ok]] / c[ok] ** 2)) if ok.any() else 1.0, 1.0)
    if not teto:
        return termo
    return min(termo, TETO_RAYLEIGH * float(np.sum(d[idx] * c ** 2) / np.sum(c ** 2) ** 2)) or termo


def penalizar(K: np.ndarray, nos: list[int], eqs, fator: float = 1e5, diag=None) -> None:
    """Soma k·c·cᵀ de cada equação (nos = nº 1-based do nó para cada índice da equação); k = fator × o maior termo
    da diagonal de cada GDL da equação dividido pelo coeficiente² (erro relativo ~1/fator)."""
    d = np.maximum(np.abs(np.diag(K) if diag is None else diag), 1.0)     # diag: a de K antes de TODOS os grupos
    teto = inclinado(eqs)
    for e in eqs:
        idx = np.array([6 * (nos[i] - 1) + g for i, g, _ in e])
        c = np.array([v for _, _, v in e])
        # k·cᵢ² ≥ fator·dᵢ em todo GDL da equação (o braço Δx do giro não pode inflar a penalidade: com fator × o
        # maior termo da diagonal a laje de 4 m ficava com 1e24 e a carga sumia — teste do diafragma, 09/dez)
        kp = _kp(d, idx, c, fator, teto)
        K[np.ix_(idx, idx)] += kp * np.outer(c, c)


def penalidade_esparsa(K, nos: list[int], eqs, fator: float = 1e5, diag=None):
    """penalizar para a K esparsa (erros-28): a mesma k·c·cᵀ de cada equação (d = diagonal de K antes do grupo), em
    CSR para somar — com diafragma/corpo o solver não precisa mais da K densa nos modelos grandes."""
    # diag = a de K antes de TODOS os grupos (27/dez): com a do grupo anterior, um nó em dois grupos (junta de duas
    # barras em casca, dois corpos rígidos) recebia penalidade sobre penalidade (1e5 × 1e11…) e a solução perdia o
    # equilíbrio (reações 15–70 % acima da carga)
    A = penalidade_csr(K.shape, K.diagonal() if diag is None else diag, nos, eqs, fator)
    return K if A is None else K + A


def penalidade_csr(forma, diag, nos: list[int], eqs, fator: float = 1e5):
    """A CSR k·c·cᵀ de penalidade_esparsa (sem somar a K; None sem equação) — r52: o solver junta os grupos sem nó
    em comum numa soma só (solver_montagem._penalidades)."""
    from scipy.sparse import coo_matrix
    d = np.maximum(np.abs(diag), 1.0)
    teto = inclinado(eqs)
    I, J, V = [], [], []
    for e in eqs:
        idx = np.array([6 * (nos[i] - 1) + g for i, g, _ in e])
        c = np.array([v for _, _, v in e])
        kp = _kp(d, idx, c, fator, teto)
        I.append(np.repeat(idx, len(idx)))
        J.append(np.tile(idx, len(idx)))
        V.append((kp * np.outer(c, c)).ravel())
    if not V:
        return None
    return coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=forma).tocsr()


def nodais_uniforme(P: np.ndarray, elem, q_vetor) -> np.ndarray:
    """Carga uniforme (vetor N/mm²) nos elementos da malha → forças nodais (k, 3) (consistente para Q4: ¼ por nó)."""
    if hasattr(q_vetor, "nodais"):                     # erros-39: carga variável (sap/pressao_area.CargaVariavel)
        return q_vetor.nodais(P, elem)
    F = np.zeros((len(P), 3))
    P, q = np.asarray(P, float), np.asarray(q_vetor)
    if len(elem) == 1 and len(elem[0]) and q.shape == (3,):   # r52: um elemento (casca de perfil: 1 por área)
        return _nodais_um(F, P, elem[0], q.tolist())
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


def _nodais_um(F, P, e, q) -> np.ndarray:
    """nodais_uniforme de UM elemento com as mesmas contas em floats do Python, na ordem do numpy (média: soma em
    sequência e divisão; produto vetorial; norma (x² + y²) + z²) — o mesmo resultado bit a bit, sem a sobrecarga
    dos arrays pequenos (rodada 52: pórtico em cascas, 4 302 áreas de 1 elemento, ~0,5 → ~0,05 s por combinação)."""
    u = list(dict.fromkeys(e))
    n = len(u)
    Q = P[u].tolist()
    c = [0.0, 0.0, 0.0]
    for d in range(3):
        v = Q[0][d]
        for k in range(1, n):
            v += Q[k][d]
        c[d] = v / n
    D = [[p[0] - c[0], p[1] - c[1], p[2] - c[2]] for p in Q]
    s = [0.0, 0.0, 0.0]
    for k in range(n):
        a, b = D[k], D[(k + 1) % n]
        x = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        s = x if k == 0 else [s[0] + x[0], s[1] + x[1], s[2] + x[2]]
    A = 0.5 * math.sqrt((s[0] * s[0] + s[1] * s[1]) + s[2] * s[2])
    F[u] = [q[0] * A / n, q[1] * A / n, q[2] * A / n]
    return F
