"""Membro do SOLIDWORKS sem perfil legível (pedido de 15/dez, Pino.SLDPRT: tubo "sem esboço do perfil — ignorado"):
tubo pelo nome (Ø × parede) e, se nem assim, as linhas vão para o esboço sem perfil para o usuário modelar depois."""
from __future__ import annotations

import numpy as np


def tubo_pelo_nome(perfil: str) -> list:
    """'TUBO SCH. 80 Ø168,30 X 10,97 ESP. MM' → contorno [['C', 0, 0, R], ['C', 0, 0, R − t]] (vazio se não é tubo)."""
    import re
    if not re.search(r"tubo|tube|pipe|Ø", perfil, re.I):
        return []
    r = re.search(r"(\d+(?:[.,]\d+)?)\s*[xX×]\s*(\d+(?:[.,]\d+)?)", perfil)
    if not r:
        return []
    D, t = (float(v.replace(",", ".")) for v in r.groups())
    return [["C", 0.0, 0.0, D / 2], ["C", 0.0, 0.0, D / 2 - t]] if 0 < t < D / 2 else []


def so_esboco(m, mb: dict, tol: float) -> str:
    """Membro sem perfil legível: as linhas entram no esboço (sem perfil) para o usuário modelar depois."""
    from .esboco import esboco_do_modelo, nova_linha
    e = esboco_do_modelo(m)
    for br in mb.get("barras", []):
        a, b = np.asarray(br["a"], float), np.asarray(br["b"], float)
        if np.linalg.norm(b - a) > tol:
            nova_linha(e, a, b, "SOLIDWORKS", "")
    return f"{len(mb.get('barras', []))} linha(s) só no esboço, sem perfil (dê o perfil depois)"
