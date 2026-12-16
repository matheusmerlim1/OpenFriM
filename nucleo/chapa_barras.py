"""Chapa / Área a partir de BARRAS (a antiga "Área" de barras, unificada com a Chapa em 16/dez): as barras clicadas
fecham o contorno no plano delas; as linhas do esboço que ficam nesse plano (ex.: um retângulo no meio) também partem
as regiões — como os "Contornos selecionados" do SOLIDWORKS. Na definição da chapa: ``"barras": [f…]`` (sem esboço)."""
from __future__ import annotations

import numpy as np

TOL_PLANO = 1.0


def plano_das_barras(m, barras):
    """Plano que contém todas as barras (None se não são coplanares ou não dão um plano)."""
    from .esboco_modelo.plano_ref import plano_normal
    P = np.array([m.juntas[m.barras[f][k]] for f in barras if f in m.barras for k in ("i", "j")], float)
    if len(P) < 3:
        return None
    o = P[0]
    d = P - o
    k = int(np.argmax(np.linalg.norm(d, axis=1)))
    u = d[k] / np.linalg.norm(d[k])
    resto = d - np.outer(d @ u, u)
    k2 = int(np.argmax(np.linalg.norm(resto, axis=1)))
    if np.linalg.norm(resto[k2]) < TOL_PLANO:
        return None
    n = np.cross(u, resto[k2])
    n /= np.linalg.norm(n)
    if np.abs(d @ n).max() > TOL_PLANO:
        return None
    return plano_normal(o, n, nome="Plano das barras")


def segmentos(m, barras, p) -> list:
    """Segmentos 2D das barras + das linhas (não de construção) de qualquer esboço que estejam no plano p."""
    from .regioes_esboco import segmentos as seg_esboco
    out = [(p.para_2d(m.juntas[m.barras[f]["i"]]), p.para_2d(m.juntas[m.barras[f]["j"]])) for f in barras
           if f in m.barras]
    return out + seg_esboco(m.esboco or {}, p)


def regiao_no_ponto(rs: list[dict], q2) -> int | None:
    """Índice da região (2D) que contém o ponto q2 (fora dos furos dela); a mais interna se várias."""
    from .malha_poligono import _dentro
    q = np.asarray(q2, float)[None, :]
    achou = [k for k, r in enumerate(rs) if _dentro(q, np.asarray(r["anel"], float))[0]
             and not any(_dentro(q, np.asarray(f, float))[0] for f in r["furos"])]
    return max(achou, key=lambda k: rs[k]["nivel"]) if achou else None


def ler_barras_carga(r: dict) -> dict:
    """Colunas Barras / Carga da tabela de chapas do .$2k → {"barras": [...], "carga": {...}} (só o que houver)."""
    out = {}
    b = str(r.get("Barras", "-") or "-")
    if b not in ("-", "", "nan"):
        out["barras"] = [int(float(x)) for x in b.split(";") if x]
    cg = str(r.get("Carga", "-") or "-")
    if cg not in ("-", "", "nan"):
        p, d, q = cg.split("|")
        out["carga"] = {"padrao": p, "dir": d, "q": float(q)}
    return out
