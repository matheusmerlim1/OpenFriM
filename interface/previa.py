"""Utilitário comum de prévia (como o SOLIDWORKS antes do ✓): sólido semitransparente amarelo na vista 3D, a partir de
prismas no formato de nucleo.chapas.solido ({"anel", "furos", "n", "de", "ate"})."""
from __future__ import annotations

import numpy as np
import pyvista as pv

COR_PREVIA = "#fdd835"


def prisma(anel, vet) -> dict:
    """Prisma de base `anel` (3D) extrudado por `vet` (direção × espessura)."""
    vet = np.asarray(vet, float)
    t = float(np.linalg.norm(vet))
    return {"anel": np.asarray(anel, float), "furos": [], "n": vet / t if t else vet, "de": 0.0, "ate": t}


def desenhar_previa(pl, prismas: list[dict], nome: str, opacidade: float = 0.45, cor: str = COR_PREVIA) -> bool:
    """Põe os prismas na vista como prévia (sem pegar clique). False se não havia nada para desenhar."""
    from nucleo.chapas import malha_solido
    prismas = [p for p in prismas if p.get("ate", 0) != p.get("de", 0)]
    if not prismas:
        return False
    P, F = malha_solido(None, prismas=prismas)
    if not len(P):
        return False
    pl.add_mesh(pv.PolyData(P, faces=np.array(F)), color=cor, opacity=opacidade, pickable=False, name=nome,
                smooth_shading=False)
    return True
