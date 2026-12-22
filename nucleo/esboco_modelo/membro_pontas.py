"""Membro estrutural por coordenadas (22/dez): o mesmo Membro estrutural das linhas do esboço, mas com as pontas
digitadas (X, Y, Z em mm). Usa o mesmo perfil + material, ponto de inserção e rotação do painel, e liga nas pontas e
nos cruzamentos com barras que já existem, como o membro feito sobre linhas."""
from __future__ import annotations

import numpy as np

from nucleo.esboco_modelo.membros import alinhar_barras, aplicar_perfil_trechos


def membro_por_pontas(m, p1, p2, perfil: str, cardinal: int | None = None, ang: float | None = None,
                      material: str | None = None, tol: float = 1.0) -> dict:
    """Barra(s) de p1 a p2 com o perfil. Devolve {"novas", "trocadas", "secao"} como membro_estrutural."""
    from nucleo.modelador import secao_para
    a, b = np.asarray(p1, float), np.asarray(p2, float)
    if a.shape != (3,) or b.shape != (3,) or not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        raise ValueError("início e fim precisam de X, Y e Z")
    if float(np.linalg.norm(b - a)) <= tol:
        raise ValueError("início e fim são o mesmo ponto")
    perfil = secao_para(m, perfil, material)
    novas, trocadas = aplicar_perfil_trechos(m, [(a, b)], perfil, tol)
    alinhar_barras(m, list(novas) + trocadas, cardinal, ang)
    return {"novas": novas, "trocadas": trocadas, "secao": perfil}
