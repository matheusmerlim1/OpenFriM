"""Pressão de superfície nas áreas (AREA LOADS - SURFACE PRESSURE do SAP2000), com ou sem padrão de nós (Joint
Pattern: JOINT PATTERN DEFINITIONS / ASSIGNMENTS) — caça erros-39.

Antes a tabela não era lida (só o aviso "tabela de carga não lida"): a placa ficava sem a carga. Regras do SAP2000 26
medidas pela OAPI (testes/bateria_sap_erros39, AreaObj.SetLoadSurfacePressure e PointObj.SetPatternByXYZ):

- face Bottom (−1) empurra no sentido +3 da área, Top (−2) no −3 (3 = normal pela regra da mão direita na ordem dos
  nós); a pressão positiva entra na face;
- com padrão de nós a pressão em cada canto é Pressure × valor do padrão no nó (nó sem valor = 0, negativos valem) e
  varia de forma bilinear (quadrilátero) ou linear (triângulo) na área; as forças nos nós da malha são as
  consistentes, ∫ N_i·p dA (Gauss 2 × 2);
- face de borda k (1, 2, …: o lado do nó k ao k + 1): força no plano da área, para DENTRO dela (e3 × lado), de
  Pressure × espessura por comprimento (× padrão, linear no lado), consistente nos nós da malha sobre o lado.

A carga fica no padrão como areas.CargaArea com face/jp/fatores (fatores = valor do padrão em cada canto, na ordem
dos nós da área); na análise vira CargaVariavel (cantos + vetor de carga em cada canto) e no .$2k gravado volta como
SURFACE PRESSURE com o padrão de nós."""
from __future__ import annotations

import numpy as np

TABELA = "AREA LOADS - SURFACE PRESSURE"
DEF, ATRIB = "JOINT PATTERN DEFINITIONS", "JOINT PATTERN ASSIGNMENTS"
FACES = {"Bottom": 1.0, "Top": -1.0, "-1": 1.0, "-2": -1.0}
_G = (-1.0 / np.sqrt(3.0), 1.0 / np.sqrt(3.0))


def _nome(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(v)
    except (TypeError, ValueError):
        return str(v)


class CargaVariavel:
    """Carga de área que varia de canto a canto: cantos (n, 3) e vetor de carga em cada canto q (n, 3), N/mm².
    Somar um vetor (3,) soma em todos os cantos (o "casca[k] + w" de areas_sap._cargas_area_analise)."""
    __array_ufunc__ = None                          # np.ndarray + CargaVariavel → CargaVariavel.__radd__

    def __init__(self, cantos, q, bordas=()):
        self.cantos, self.q = np.asarray(cantos, float), np.asarray(q, float)
        self.bordas = list(bordas)                  # [(ponta a, ponta b, força/comprimento em a, em b)] (N/mm)

    def __add__(self, w):
        if isinstance(w, CargaVariavel):
            return CargaVariavel(self.cantos, self.q + w.q, self.bordas + w.bordas)
        return CargaVariavel(self.cantos, self.q + np.asarray(w, float)[None, :], self.bordas)

    __radd__ = __add__

    def nos(self, pts) -> np.ndarray:
        """Vetor de carga (k, 3) nos pontos (k, 3) da malha: bilinear no quadrilátero, linear no triângulo."""
        return _funcoes(self.cantos, np.asarray(pts, float)) @ self.q

    def nodais(self, pts, elem) -> np.ndarray:
        """Forças nodais consistentes (k, 3) nos pontos da malha: ∫ N_i·q dA em cada elemento (Gauss 2 × 2)."""
        pts = np.asarray(pts, float)
        F = np.zeros((len(pts), 3))
        for a, b, fa, fb in self.bordas:
            _borda(F, pts, a, b, fa, fb)
        if not self.q.any():
            return F
        qn = self.nos(pts)
        for e in elem:
            u = list(dict.fromkeys(e))
            if len(u) == 3:
                a, b, c = pts[u]
                A = 0.5 * np.linalg.norm(np.cross(b - a, c - a))
                s = qn[u].sum(axis=0)
                for i in u:
                    F[i] += A / 12.0 * (qn[i] + s)
                continue
            X, Q = pts[list(e)], qn[list(e)]
            for r in _G:
                for s in _G:
                    N = 0.25 * np.array([(1 - r) * (1 - s), (1 + r) * (1 - s), (1 + r) * (1 + s), (1 - r) * (1 + s)])
                    dr = 0.25 * np.array([-(1 - s), 1 - s, 1 + s, -(1 + s)]) @ X
                    ds = 0.25 * np.array([-(1 - r), -(1 + r), 1 + r, 1 - r]) @ X
                    J = np.linalg.norm(np.cross(dr, ds))
                    np.add.at(F, list(e), np.outer(N, N @ Q) * J)
        return F


def _borda(F, pts, a, b, fa, fb) -> None:
    """Força por comprimento linear de fa (em a) a fb (em b) → nós da malha sobre o segmento ab (consistente)."""
    d = b - a
    L = float(np.linalg.norm(d))
    t = (pts - a) @ d / L ** 2
    perto = np.linalg.norm(pts - a - np.outer(t, d), axis=1) < 1e-6 * max(L, 1.0)
    idx = [i for i in np.flatnonzero(perto & (t > -1e-9) & (t < 1 + 1e-9))]
    idx.sort(key=lambda i: t[i])
    for i, j in zip(idx, idx[1:]):
        qi, qj = fa + (fb - fa) * t[i], fa + (fb - fa) * t[j]
        lij = (t[j] - t[i]) * L
        F[i] += lij * (2 * qi + qj) / 6.0
        F[j] += lij * (qi + 2 * qj) / 6.0


def _funcoes(P: np.ndarray, X: np.ndarray) -> np.ndarray:
    """(k, n) funções de forma dos cantos P (n = 3 ou 4) nos pontos X: coordenadas naturais por Newton (quadrilátero)
    ou baricêntricas (triângulo), no plano médio da área."""
    from nucleo.areas_elemento import plano
    c, e1, e2, _ = plano(P)
    p = np.c_[(P - c) @ e1, (P - c) @ e2]
    x = np.c_[(X - c) @ e1, (X - c) @ e2]
    if len(P) == 3:
        M = np.array([[1.0, *p[0]], [1.0, *p[1]], [1.0, *p[2]]]).T
        return np.linalg.solve(M, np.c_[np.ones(len(x)), x].T).T
    r = np.zeros(len(x))
    s = np.zeros(len(x))
    for _ in range(25):
        N = 0.25 * np.c_[(1 - r) * (1 - s), (1 + r) * (1 - s), (1 + r) * (1 + s), (1 - r) * (1 + s)]
        Nr = 0.25 * np.c_[-(1 - s), 1 - s, 1 + s, -(1 + s)]
        Ns = 0.25 * np.c_[-(1 - r), -(1 + r), 1 + r, 1 - r]
        res = N @ p - x
        a, b, cc, d = Nr @ p[:, 0], Ns @ p[:, 0], Nr @ p[:, 1], Ns @ p[:, 1]
        det = a * d - b * cc
        dr = (d * res[:, 0] - b * res[:, 1]) / det
        ds = (-cc * res[:, 0] + a * res[:, 1]) / det
        r, s = r - dr, s - ds
        if max(np.abs(dr).max(initial=0.0), np.abs(ds).max(initial=0.0)) < 1e-13:
            break
    return 0.25 * np.c_[(1 - r) * (1 - s), (1 + r) * (1 - s), (1 + r) * (1 + s), (1 - r) * (1 + s)]


def padroes_nos(T: dict, rj) -> dict:
    """{padrão: {junta interna: valor}} das JOINT PATTERN ASSIGNMENTS."""
    out: dict = {}
    for r in T.get(ATRIB) or []:
        try:
            j = rj(r["Joint"])
        except (KeyError, ValueError, TypeError):
            continue
        out.setdefault(str(r.get("Pattern")), {})[j] = float(r.get("Value", 0.0) or 0.0)
    return out


def ler(m, T: dict, rj, aviso=lambda t: None, f: float = 1.0) -> None:
    """AREA LOADS - SURFACE PRESSURE (faces Bottom/Top) → CargaArea(face, jp, fatores) nas áreas com rigidez."""
    from nucleo import areas as AR
    from nucleo.areas_elemento import plano
    linhas = T.get(TABELA) or []
    if not linhas:
        return
    jp = padroes_nos(T, rj)
    nomes = {_nome(m.rotulos.get("areas", {}).get(k, str(k))): k for k in m.areas}
    borda = sem = 0
    for r in linhas:
        k = nomes.get(_nome(r.get("Area")))
        if k is None or r.get("LoadPat") not in m.padroes:
            continue
        face = _nome(r.get("Face", ""))
        if (m.secoes_area.get(m.areas[k].get("secao")) or {}).get("tipo") not in AR.COM_RIGIDEZ:
            sem += 1
            continue
        P = AR.cantos(m, k)
        e3 = plano(P)[3]
        if face in FACES:
            d = FACES[face] * e3
            face = "Bottom" if FACES[face] > 0 else "Top"
        elif face.isdigit() and 1 <= int(face) <= len(P):
            i = int(face) - 1
            t = P[(i + 1) % len(P)] - P[i]
            d = np.cross(e3, t / np.linalg.norm(t))           # no plano, para dentro da área
        else:
            borda += 1
            continue
        pn = str(r.get("JtPattern", "None") or "None")
        fat = None if pn in ("None", "") else tuple(jp.get(pn, {}).get(j, 0.0) for j in m.areas[k]["nos"])
        m.padroes[r["LoadPat"]].areas.append(AR.CargaArea(k, d, float(r.get("Pressure", 0.0) or 0.0) * f,
                                                          fatores=fat, face=face, jp=None if fat is None else pn))
    if borda:
        aviso(f"{borda} pressão(ões) de superfície em face desconhecida ignorada(s)")
    if sem:
        aviso(f"{sem} pressão(ões) de superfície em área sem rigidez ignorada(s) (o SAP2000 não as leva às barras)")


def vetor(m, ca, fc: float):
    """Carga da CargaArea × fator na análise: vetor (3,) uniforme ou CargaVariavel com o padrão de nós."""
    from nucleo import areas as AR
    w = np.asarray(ca.direcao, float) * ca.q * fc
    fat = getattr(ca, "fatores", None)
    face = str(getattr(ca, "face", None) or "")
    if not face.isdigit():
        return CargaVariavel(AR.cantos(m, ca.area), np.outer(np.asarray(fat, float), w)) if fat else w
    P = AR.cantos(m, ca.area)
    s = m.secoes_area.get(m.areas[ca.area].get("secao")) or {}
    from nucleo.casca_config import peso_area
    t = float(peso_area(m, ca.area, s)[1])                 # espessura (a de CASCAS, se ajustada)
    i, n = int(face) - 1, len(P)
    fa, fb = (fat[i], fat[(i + 1) % n]) if fat else (1.0, 1.0)
    return CargaVariavel(P, np.zeros((n, 3)), [(P[i], P[(i + 1) % n], w * t * fa, w * t * fb)])


def linhas_s2k(m, A, J) -> list[tuple[str, list[dict]]]:
    """[(tabela, linhas)] do .$2k: os padrões de nós (um por nome; valores em conflito → nome~n) e as pressões."""
    defs: dict = {}
    press = []
    for p in m.padroes.values():
        for c in getattr(p, "areas", []):
            if not getattr(c, "face", None) or c.area not in m.areas:
                continue
            pn = "None"
            if c.fatores:
                v = dict(zip(m.areas[c.area]["nos"], c.fatores))
                pn, n = c.jp or "JP", 1
                while pn in defs and any(abs(defs[pn].get(j, x) - x) > 1e-12 for j, x in v.items()):
                    n += 1
                    pn = f"{c.jp or 'JP'}~{n}"
                defs.setdefault(pn, {}).update(v)
            press.append({"Area": A(c.area), "LoadPat": p.nome, "Face": c.face, "Pressure": float(c.q),
                          "JtPattern": pn})
    if not press:
        return []
    return [(DEF, [{"Pattern": k} for k in defs]),
            (ATRIB, [{"Joint": J(j), "Pattern": k, "Value": float(x)} for k, d in defs.items() for j, x in d.items()]),
            (TABELA, press)]
