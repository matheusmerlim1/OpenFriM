"""Equilíbrio global depois de cada análise (23/dez): soma das reações = soma das cargas aplicadas, por combinação.

Motivo: o andaime com pino (link nulo) no pé somava 0,9 kN de reação no OpenSees para 4,8 kN de carga horizontal —
a força que chegava pelo vínculo não entrava na reação do apoio (nucleo.opensees_saida.transferir_vinculos). Nada
avisava. Agora toda rodada de 1ª/2ª ordem confere ΣR + ΣF = 0 (forças, eixos da malha) e, se não fecha, a rodada
leva um aviso "Equilíbrio: …" — mostrado no log, no Verificar modelo e no Diagnóstico.

ΣF = cargas nodais (inclui as de área já passadas aos nós e as pontuais nas barras) + Σ w·L das barras (w nos eixos
locais → globais; a parte linear Δw tem resultante nula). ΣR = reações dos apoios + força das molas de apoio (−k·d).
Tolerância relativa à soma dos |F| (não ao ΣF, que pode ser ~0 com cargas que se anulam): 0,1 % na 1ª ordem, 1 % na
2ª (a carga distribuída acompanha o giro da barra em alguns motores)."""
from __future__ import annotations

import numpy as np

TOL = {"1a": 1e-3, "2a": 1e-2}
TOL_EXATO = 1e-6        # casca-3: solver interno exato (mestre-escravo) — resíduo relativo à CARGA, por direção
PREFIXO = "Equilíbrio:"


def _geometria(mod):
    from .sap.malha_leve import MalhaLeve
    if isinstance(mod, MalhaLeve):
        g = mod.geometria()
        return g, np.asarray(mod.F, float)[:, :3], np.asarray(mod.w, float)
    F = np.array([n.carga[:3] for n in mod.nos], float).reshape(-1, 3)
    w = np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3)
    return mod, F, w


def _forcas_barras(geo, w: np.ndarray) -> np.ndarray:
    """(m, 3) resultante global w·L de cada barra (eixos de solver.eixos_locais, em lote)."""
    if not len(w) or not w.any():
        return np.zeros((len(w), 3))
    x, y, z, L = _eixos(geo)
    return (w[:, :1] * x + w[:, 1:2] * y + w[:, 2:3] * z) * L[:, None]


def _eixos(geo):
    """opensees.eixos_lote da malha, guardado nela: a geometria do molde é a mesma em todas as combinações (rodada
    11 de tempo: eram 30 mil barras varridas por combinação no andaime grande). "_" = fora do hash do cache."""
    from .opensees import eixos_lote
    g = getattr(geo, "__dict__", None)
    if g is None:
        return eixos_lote(geo)
    ch = (len(geo.nos), len(geo.barras))
    c = g.get("_eixos_equilibrio")
    if c is None or c[0] != ch:
        c = g["_eixos_equilibrio"] = (ch, eixos_lote(geo))
    return c[1]


def cargas(mod) -> tuple[np.ndarray, float]:
    """(ΣF global (3,), Σ|F| — escala da tolerância)."""
    geo, F, w = _geometria(mod)
    fb = _forcas_barras(geo, w)
    return F.sum(axis=0) + fb.sum(axis=0), float(np.abs(F).sum() + np.abs(fb).sum())


def reacoes(mod, res) -> np.ndarray:
    """ΣR global (3,): apoios + molas de apoio."""
    geo = _geometria(mod)[0]
    R = np.asarray(res.reacoes, float)[:, :3].sum(axis=0).copy()
    molas = getattr(geo, "molas", None) or []
    idx = {n.id: k for k, n in enumerate(geo.nos)} if molas else {}
    for n, g, k in molas:
        if g < 3:
            R[g] -= k * float(res.desloc[idx.get(n, n - 1), g])
    return R


def conferir(mod, res, analise: str = "1a") -> dict:
    """{"cargas", "reacoes", "residuo", "escala", "ok"} — residuo = |ΣR + ΣF| (vetor)."""
    F, escala = cargas(mod)
    R = reacoes(mod, res)
    r = R + F
    tol = TOL.get(analise, TOL["1a"]) * max(escala, 1e-9)
    return {"cargas": F, "reacoes": R, "residuo": r, "escala": escala,
            "ok": bool(escala < 1e-9 or np.abs(r).max() <= tol)}


def exato(mod, res) -> float:
    """max |ΣR + ΣF| por direção ÷ |ΣF| (a carga resultante; ΣF ≈ 0 — cargas que se anulam — usa Σ|F|): a
    conferência ABSOLUTA na carga (casca-3). A de conferir() é relativa a Σ|F| e a do lu_simetrica a ‖A‖‖x‖ — as
    duas escondiam o galpão em cascas com 1 % de carga perdida nas penalidades."""
    F, escala = cargas(mod)
    r = reacoes(mod, res) + F
    ref = float(np.linalg.norm(F))
    ref = ref if ref > 1e-6 * escala else escala
    return 0.0 if ref < 1e-12 else float(np.abs(r).max() / ref)


def _txt(v) -> str:
    return "(" + ", ".join(f"{x:.4g}" for x in (v[0], -v[2], v[1])) + ")"    # malha (X, Z, −Y) → X, Y, Z


def avisos(mod, passos: list, analise: str, combo: str = "") -> list[str]:
    """[aviso] quando ΣR + ΣF ≠ 0 na 1ª/2ª ordem (vazio se fecha ou se a análise não é estática de carga 1)."""
    if analise not in TOL or not passos or passos[-1].reacoes is None:
        return []
    c = conferir(mod, passos[-1], analise)
    if c["ok"] and getattr(passos[-1], "conferir_exato", False):
        rel = exato(mod, passos[-1])
        if rel > TOL_EXATO:
            return [f"{PREFIXO} combinação {combo}: soma das reações {_txt(c['reacoes'])} difere da soma das cargas "
                    f"{_txt(-c['cargas'])} em {rel:.1e} da carga (solver interno, tolerância 1e-6). A solução "
                    "numérica não fecha o equilíbrio: confira restrições rígidas, vínculos e apoios."]
    if c["ok"]:
        return []
    return [f"{PREFIXO} combinação {combo}: soma das reações {_txt(c['reacoes'])} ≠ soma das cargas "
            f"{_txt(-c['cargas'])} (X, Y, Z; resíduo {_txt(c['residuo'])}, unidades do modelo). O resultado não "
            "fecha: confira os apoios/links e rode com outro motor."]


def das_rodadas(rods) -> list[str]:
    """Os avisos de equilíbrio das rodadas (Diagnóstico, Verificar modelo)."""
    return [a for r in rods for a in getattr(r, "avisos", []) or [] if str(a).startswith(PREFIXO)]
