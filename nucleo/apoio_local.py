"""Eixos locais de nó (JOINT LOCAL AXES ASSIGNMENTS do SAP2000) — apoio inclinado e carga nodal em CoordSys=Local
(erros-25). Antes a leitura avisava "eixos locais de nó ignorados" e lia apoios e cargas nos eixos globais.

m.eixos_no = {junta: (a, b, c)} em graus, como o SAP2000: os eixos 1, 2, 3 do nó saem dos globais girando a em
torno de 3, depois b em torno do novo 2 e c em torno do novo 1 — matriz(a, b, c) = Rz(a)·Ry(b)·Rx(c), colunas = eixos
locais nos globais (conferida com PointObj.GetTransformationMatrix do SAP2000 26). Como no SAP2000:
- as restrições do nó (m.restricoes) valem nos eixos locais: na malha o nó fica livre e um nó auxiliar no mesmo
  lugar, todo preso, prende as direções locais por penalidade (nucleo/molas_par); a reação é a do nó auxiliar;
- carga nodal com CoordSys=Local vale nos eixos locais do nó (lida e guardada nos globais: global = M·local);
- as tabelas de reações e de deslocamentos do nó saem nos eixos locais dele (o SAP2000 dá as duas assim).
Só o solver interno monta o apoio (os outros motores passam a ele, nucleo/opensees_cisalhamento.motor_para)."""
from __future__ import annotations

import math

import numpy as np

TABELA = "JOINT LOCAL AXES ASSIGNMENTS 1 - TYPICAL"
GDL = ("U1", "U2", "U3", "R1", "R2", "R3")


def matriz(a: float, b: float, c: float) -> np.ndarray:
    """3×3: colunas = eixos locais 1, 2, 3 nos eixos globais do SAP2000."""
    ca, sa, cb, sb, cc, sc = (f(math.radians(x)) for x in (a, b, c) for f in (math.cos, math.sin))
    Rz = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]])
    Ry = np.array([[cb, 0.0, sb], [0.0, 1.0, 0.0], [-sb, 0.0, cb]])
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cc, -sc], [0.0, sc, cc]])
    return Rz @ Ry @ Rx


def eixos(m, j) -> np.ndarray | None:
    """Matriz do nó j, ou None sem eixos locais (ou com ângulos nulos)."""
    e = (getattr(m, "eixos_no", None) or {}).get(j)
    if not e or not any(abs(float(x)) > 1e-12 for x in e):
        return None
    return matriz(*map(float, e))


def ler(m, T: dict, junta, aviso=lambda t: None) -> None:
    m.eixos_no = {}
    for r in T.get(TABELA, []) or []:
        try:
            j = junta(r["Joint"])
        except (KeyError, ValueError, TypeError):
            continue
        if str(r.get("AdvanceAxes", "No")).lower() in ("yes", "true", "1"):
            aviso(f"eixos locais avançados do nó {r['Joint']} ignorados (só os ângulos foram lidos)")
        ang = tuple(float(r.get(k, 0.0) or 0.0) for k in ("AngleA", "AngleB", "AngleC"))
        if j in m.juntas and any(ang):
            m.eixos_no[j] = ang


def linhas_s2k(m, nome_junta) -> list[dict]:
    return [{"Joint": nome_junta(j), "AngleA": float(e[0]), "AngleB": float(e[1]), "AngleC": float(e[2]),
             "AdvanceAxes": False} for j, e in sorted((getattr(m, "eixos_no", None) or {}).items()) if j in m.juntas]


def para_global(m, j, F6, sistema: str) -> np.ndarray:
    """Carga [F1 F2 F3 M1 M2 M3] no sistema ("GLOBAL" ou "Local" = eixos do nó) → eixos globais."""
    F6 = np.asarray(F6, float)
    M = eixos(m, j) if str(sistema).upper() == "LOCAL" else None
    if M is None:
        return F6
    return np.concatenate([M @ F6[:3], M @ F6[3:]])


def para_local(M: np.ndarray | None, v6) -> np.ndarray:
    v6 = np.asarray(v6, float)
    return v6 if M is None else np.concatenate([M.T @ v6[:3], M.T @ v6[3:]])


def aplicar(m, mod, mapa: dict, novo_no) -> None:
    """Apoio nos eixos locais: nó da malha livre + nó auxiliar preso + penalidade (nucleo/molas_par).
    mapa["apoio_local"] = {nó da malha: nó auxiliar}. Restrição toda presa ou toda livre não depende dos eixos.
    Erros-26: mola do nó nos eixos locais (CoordSys=Local, m.molas_no_local) = mola acoplada do nó ao mesmo auxiliar
    (só nas direções locais livres, como o SAP2000: no GDL preso a mola não age); o recalque vai ao auxiliar."""
    from nucleo.molas_par import adicionar, matriz as matriz_mola
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    mapa["apoio_local"] = {}
    locais = getattr(m, "molas_no_local", None) or set()
    for j in sorted(getattr(m, "eixos_no", None) or {}):
        r = tuple(m.restricoes.get(j) or (False,) * 6)
        M = eixos(m, j)
        k = [float(x) if not r[g] else 0.0 for g, x in enumerate(getattr(m, "molas_no", {}).get(j) or [0.0] * 6)] \
            if j in locais else [0.0] * 6
        if M is None or all(r) or not (any(r) or any(k)) or j not in mapa["juntas"]:
            continue
        n = mapa["juntas"][j]
        if n in mapa["apoio_local"]:
            continue
        mod.nos[n - 1].restricao = (False,) * 6
        aux = novo_no(m.juntas[j])
        mod.nos[aux - 1].restricao = (True,) * 6
        e_malha = [SAP_PARA_MASTAN @ M[:, c] for c in range(3)]
        adicionar(mod, n, aux, matriz_mola(e_malha, [1.0 if x else 0.0 for x in r]), penalidade=True)
        adicionar(mod, n, aux, matriz_mola(e_malha, k))
        mapa["apoio_local"][n] = aux


def mola_local(m, j) -> bool:
    """A mola do nó j vale nos eixos locais dele (e já entrou em aplicar)?"""
    return j in (getattr(m, "molas_no_local", None) or set()) and eixos(m, j) is not None


def recalque_local(m, j, U, sistema: str, com_mola=()) -> tuple[np.ndarray, bool]:
    """Recalque [U1 U2 U3 R1 R2 R3] do nó j com eixos locais → eixos globais, só nas direções locais presas ou com
    mola (como o SAP2000; sistema "Local" = eixos do nó, "GLOBAL" = decomposto neles). (U global, algo ignorado)."""
    M = eixos(m, j)
    U = np.asarray(U, float)
    loc = U if str(sistema).upper() == "LOCAL" else para_local(M, U)
    r = tuple(m.restricoes.get(j) or (False,) * 6)
    livre = [g for g in range(6) if abs(loc[g]) > 1e-9 and not r[g] and g not in com_mola]   # mm, rad
    loc = loc.copy()
    loc[livre] = 0.0
    return np.concatenate([M @ loc[:3], M @ loc[3:]]), bool(livre)


def no_recalque(mapa: dict, n: int) -> int:
    """Nó da malha que recebe o recalque do nó n (o auxiliar do apoio local, ou o próprio) — erros-26."""
    return (mapa or {}).get("apoio_local", {}).get(n, n)


def no_reacao(mapa: dict, n: int) -> int:
    """Nó da malha que guarda a reação do nó n (o auxiliar do apoio local, ou o próprio)."""
    return (mapa or {}).get("apoio_local", {}).get(n, n)
