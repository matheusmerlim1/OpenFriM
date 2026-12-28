"""Cargas de aceleração dos casos estáticos (Accel UX/UY/UZ do SAP2000) e massas adicionais de nó — erros-41.

O padrão "@acel:UX" é a carga de aceleração UNITÁRIA (1 mm/s²) na direção: força = −massa · a (SAP2000 26: Accel UX
+1 g → reação F1 = +m·g). A massa vem da MASS SOURCE (m.massa), como o SAP2000 26 a calcula (medido em
testes/bateria_sap_erros41):
- "elementos" = massa própria dos elementos E as massas adicionais (o SAP2000 26 liga as duas: Elements = Yes
  regrava Masses = Yes; Elements = No regrava Masses = No): barras (massa específica × A × MassMod), cascas
  (massa específica × t × MassMod da área) e as massas de nó (JOINT ADDED MASS ASSIGNMENTS, por direção);
- "cargas" = componente vertical dos padrões ÷ g × multiplicador: forças de nó, de barra (distribuídas e
  concentradas), cargas de área e o peso próprio (barras × WeightMod, cascas γ·t × WeightMod); carga para CIMA
  entra com massa negativa, como no SAP2000.
A massa das barras (própria e a das cargas de barra) fica CONCENTRADA nos nós da malha de análise da barra (pontas,
nós intermediários com a malha "AtJoints" e as divisões NumSegments/MaxLength da FRAME AUTO MESH ASSIGNMENTS — a
barra sem divisão leva toda a massa às pontas), pela regra da alavanca em cada trecho, como o SAP2000 (a força
distribuída dava até 14 % de diferença nos esforços das pontas com a malha de 500 mm).
Antes: massas de nó e das cascas fora (aviso), cargas de área fora e o peso próprio das barras sem o WeightMod
(perfis de catálogo: o exportador grava AMod/WMod — 1,7 % a menos na massa do W200X26.6). Erros-43: barra com AtFrames
também recebe massa no nó do cruzamento (nucleo/sap/cruzamentos), como o SAP2000 (antes 1,9 % nos esforços)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import ACEL, DIRECOES, G_SAP

TABELA = "JOINT ADDED MASS ASSIGNMENTS"


def ler(m, T: dict, junta, fF: float, fL: float, aviso) -> None:
    """m.massas_no = {nó: {"sis": "GLOBAL"|"Local", "m": (M1, M2, M3) em N·s²/mm, "mmi": (MMI1, MMI2, MMI3)}} — só
    quando há massa de nó (modelo sem elas fica sem o atributo, como antes)."""
    out = {}
    for r in T.get(TABELA, []) or []:
        try:
            j = junta(r["Joint"])
        except (KeyError, ValueError, TypeError):
            continue
        sis = str(r.get("CoordSys", "GLOBAL") or "GLOBAL")
        if sis.upper() not in ("GLOBAL", "LOCAL"):
            aviso(f"massa adicional do nó {r['Joint']} em sistema de coordenadas próprio ignorada (só GLOBAL e Local)")
            continue
        mm = tuple(float(r.get(f"Mass{k}", 0.0) or 0.0) * fF / fL for k in "123")
        mmi = tuple(float(r.get(f"MMI{k}", 0.0) or 0.0) * fF * fL for k in "123")
        if j in m.juntas and any(mm + mmi):
            out[j] = {"sis": "Local" if sis.upper() == "LOCAL" else "GLOBAL", "m": mm, "mmi": mmi}
    if out:
        m.massas_no = out


def linhas_s2k(m, nome_junta) -> list[dict]:
    """A tabela JOINT ADDED MASS ASSIGNMENTS (N, mm) das massas de nó do modelo."""
    return [{"Joint": nome_junta(j), "CoordSys": d["sis"], "Mass1": d["m"][0], "Mass2": d["m"][1], "Mass3": d["m"][2],
             "MMI1": d["mmi"][0], "MMI2": d["mmi"][1], "MMI3": d["mmi"][2]}
            for j, d in sorted((getattr(m, "massas_no", None) or {}).items()) if j in m.juntas]


def _forca_no(m, j: int, d: dict, e: np.ndarray) -> np.ndarray:
    """Força (por mm/s²) da massa de nó na aceleração unitária e: −M·e, M diagonal nos eixos da massa."""
    R = None
    if d["sis"] == "Local":
        from nucleo.apoio_local import eixos
        R = eixos(m, j)                                     # colunas = eixos 1, 2, 3 do nó nos globais
    M = np.diag(d["m"]) if R is None else R @ np.diag(d["m"]) @ R.T
    return -(M @ e)


def _massa_area(m, k: int, a: dict) -> float:
    """Massa por área (N·s²/mm³) da casca k: massa específica × t × MassMod; área sem rigidez: 0."""
    from nucleo import areas as AR
    s = m.secoes_area.get(a.get("secao")) or {}
    if s.get("tipo") not in AR.COM_RIGIDEZ:
        return 0.0
    from nucleo.casca_config import peso_area
    gama, t = peso_area(m, k, s)
    mt = m.materiais.get(s.get("Material"), {})
    rho = mt.get("massa", gama / G_SAP) if mt.get("gama", 0.0) == gama else gama / G_SAP
    v = a.get("mod")
    return rho * t * (float(v[8]) if v else 1.0)


def _peso_area(m, k: int, a: dict) -> float:
    """Peso próprio por área (N/mm²) da casca k (γ·t × WeightMod); área sem rigidez: 0."""
    from nucleo import areas as AR
    s = m.secoes_area.get(a.get("secao")) or {}
    if s.get("tipo") not in AR.COM_RIGIDEZ:
        return 0.0
    from nucleo.casca_config import peso_area
    from nucleo.sap.modificadores_area import peso as wmod
    gama, t = peso_area(m, k, s)
    return gama * t * wmod(a)


def _comprimento(m, b: dict) -> float:
    return float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))


def _mod(s: dict, b: dict, k: str) -> float:
    return float(s.get(k, 1.0) or 1.0) * float(b.get("mod", {}).get(k, 1.0))


def pontos_malha(m, f: int, b: dict, meio: dict) -> list[float]:
    """Distâncias ao nó I dos nós da malha de análise da barra (pontas incluídas), como a malha automática do
    SAP2000."""
    L = _comprimento(m, b)
    pts = {0.0, L}
    pts |= {float(d) for d, x in meio.get(f, []) if b.get("malha_nos", True) or isinstance(x, tuple)}
    n, lmax = b.get("malha_div") or (0, 0.0)
    if n and n > 1:
        pts |= {L * k / n for k in range(1, int(n))}
    pts = sorted(pts)
    if lmax and lmax > 0:
        out = [pts[0]]
        for a, c in zip(pts, pts[1:]):
            k = max(1, int(np.ceil((c - a) / lmax - 1e-9)))
            out += [a + (c - a) * i / k for i in range(1, k + 1)]
        pts = out
    return pts


def _alavanca(xs: list[float], trechos: list, pontos: list) -> np.ndarray:
    """Forças nos nós xs da carga distribuída [(a, b, qa, qb)] e das concentradas [(x, P)] pela regra da alavanca em
    cada trecho (integral de q·N com N linear: Simpson é exato)."""
    w = np.zeros(len(xs))
    for s in range(len(xs) - 1):
        x0, x1 = xs[s], xs[s + 1]
        h = x1 - x0
        if h <= 0:
            continue
        for a, c, qa, qc in trechos:
            lo, hi = max(a, x0), min(c, x1)
            if hi <= lo:
                continue

            def q(x, a=a, c=c, qa=qa, qc=qc):
                return qa + (qc - qa) * (x - a) / (c - a) if c > a else qa
            xm = (lo + hi) / 2
            for k, N in ((s, lambda x: (x1 - x) / h), (s + 1, lambda x: (x - x0) / h)):
                w[k] += (hi - lo) / 6 * (q(lo) * N(lo) + 4 * q(xm) * N(xm) + q(hi) * N(hi))
        for x, P in pontos:
            if x0 <= x <= x1 and not (s and x == x0):
                t = (x - x0) / h
                w[s] += P * (1 - t)
                w[s + 1] += P * t
    return w


def _concentrar(m, p) -> None:
    """Massa das barras → forças nos nós da malha de análise (ver o cabeçalho), no lugar."""
    from nucleo.sap.geometria import nos_no_meio
    from nucleo.sap.modelo_sap import CargaPonto
    meio = nos_no_meio(m) if p.barras or p.pontos else {}
    if (p.barras or p.pontos) and any(b.get("malha_cruz") for b in m.barras.values()):   # erros-43: cruzamento
        from nucleo.sap import cruzamentos as CZ
        meio = CZ.juntar(meio, CZ.cruzamentos(m))
    por: dict = {}
    for c in p.barras:
        por.setdefault((c.barra, tuple(c.direcao)), ([], []))[0].extend(c.trechos)
    for c in p.pontos:
        por.setdefault((c.barra, tuple(c.direcao)), ([], []))[1].append((c.dist, c.P))
    p.barras, p.pontos = [], []
    for (f, d), (trechos, pontos) in por.items():
        b = m.barras[f]
        xs = pontos_malha(m, f, b, meio)
        w = _alavanca(xs, trechos, pontos)
        d = np.asarray(d, float)
        p.nos += [(b["i"], np.r_[d * w[0], 0.0, 0.0, 0.0]), (b["j"], np.r_[d * w[-1], 0.0, 0.0, 0.0])]
        p.pontos += [CargaPonto(f, d, x, float(v)) for x, v in zip(xs[1:-1], w[1:-1]) if v]


def padrao(m, nome: str):
    """Padrão de carga da aceleração unitária "@acel:U?" (ver o cabeçalho)."""
    from nucleo.areas import CargaArea
    from nucleo.sap.modelo_sap import CargaBarra, CargaPonto, Padrao
    e = np.asarray({"UX": DIRECOES["X"], "UY": DIRECOES["Y"], "UZ": DIRECOES["Z"]}[nome[len(ACEL):]], float)
    p = Padrao(nome)
    menos_e = -e
    if m.massa.get("elementos"):
        for f, b in m.barras.items():
            s = m.secoes[b["secao"]]
            mt = m.materiais[s["Material"]]
            q = mt.get("massa", mt.get("gama", 0.0) / G_SAP) * s["Area"] * _mod(s, b, "MMod")
            if q:
                p.barras.append(CargaBarra(f, menos_e, [(0.0, _comprimento(m, b), q, q)]))
        for k, a in (getattr(m, "areas", None) or {}).items():
            q = _massa_area(m, k, a)
            if q:
                p.areas.append(CargaArea(k, menos_e, q))
        for j, d in (getattr(m, "massas_no", None) or {}).items():
            if j in m.juntas:
                F = _forca_no(m, j, d, e)
                if np.any(F):
                    p.nos.append((j, np.r_[F, 0.0, 0.0, 0.0]))
    for nm, mult in m.massa.get("cargas", []):
        if nm not in m.padroes:
            continue
        P = m.padroes[nm]
        k = mult / G_SAP
        for j, F in P.nos:
            if F[2]:
                p.nos.append((j, np.r_[menos_e * (-F[2] * k), 0, 0, 0]))
        for c in P.barras:
            if c.direcao[2]:
                p.barras.append(CargaBarra(c.barra, menos_e, [(a, b, -c.direcao[2] * qa * k, -c.direcao[2] * qb * k)
                                                              for a, b, qa, qb in c.trechos]))
        for c in P.pontos:
            if c.direcao[2]:
                p.pontos.append(CargaPonto(c.barra, menos_e, c.dist, -c.direcao[2] * c.P * k))
        for c in getattr(P, "areas", []):
            if c.direcao[2] and not getattr(c, "fatores", None) and c.area in m.areas:
                p.areas.append(CargaArea(c.area, menos_e, -c.direcao[2] * c.q * k))
        if P.peso_proprio:
            for f, b in m.barras.items():
                s = m.secoes[b["secao"]]
                q = P.peso_proprio * m.materiais[s["Material"]]["gama"] * s["Area"] * _mod(s, b, "WMod") * k
                if q:
                    p.barras.append(CargaBarra(f, menos_e, [(0.0, _comprimento(m, b), q, q)]))
            for ka, a in (getattr(m, "areas", None) or {}).items():
                q = P.peso_proprio * _peso_area(m, ka, a) * k
                if q:
                    p.areas.append(CargaArea(ka, menos_e, q))
    _concentrar(m, p)
    return p
