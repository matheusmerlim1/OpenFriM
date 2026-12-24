"""Malha (triângulos, mm) das faces de um recurso ou corpo do SOLIDWORKS, pelo COM direto (nucleo.sw_invoca).

Saiu de nucleo/sw_com.py (rodada 25 de tempo), que reexporta triangulos. Face e corpo ficam como objetos COM crus:
só GetFaces, GetTessTriangles por face, o corpo da face e o nome do corpo quando ele ainda não foi visto."""
from __future__ import annotations

import numpy as np

from . import sw_invoca as I


def triangulos(feat, nomes: set | None = None, corpos: list | None = None) -> list[np.ndarray]:
    """Malha das faces do recurso, por corpo sólido: [(n, 3, 3) em mm] (cada linha do membro costuma virar um corpo).
    nomes: recebe os nomes dos corpos (corpos_do_doc não precisa procurar face a face de novo); corpos: recebe o corpo
    (objeto COM cru) da 1ª face — o material do membro sai dele sem pedir as faces de novo.
    Chamadas COM diretas (sw_invoca, rodada 25): face e corpo ficam crus, sem o embrulho dinâmico do pywin32; o nome
    do corpo só é pedido quando o corpo da face não é um dos já vistos (mesmo objeto COM)."""
    por: dict = {}
    vistos: list = []                       # [(corpo cru, nome)]

    def nome_corpo(fc):
        b = I.chamar(fc, "face", "GetBody")
        for c, n in vistos:
            if c == b:
                return b, n
        n = str(I.chamar(b, "corpo", "Name"))
        vistos.append((b, n))
        return b, n
    for k, fc in enumerate(I.chamar(feat, "recurso", "GetFaces") or ()):
        t = I.chamar(fc, "face", "GetTessTriangles", True)
        if not t:
            if k == 0 and corpos is not None:
                try:
                    corpos.append(nome_corpo(fc)[0])
                except Exception:  # noqa: BLE001
                    pass
            continue
        try:
            b, chave = nome_corpo(fc)
            if k == 0 and corpos is not None:
                corpos.append(b)
        except Exception:  # noqa: BLE001
            chave = ""
        por.setdefault(chave, []).append(np.asarray(t, float).reshape(-1, 3, 3) * 1000)
    if nomes is not None:
        nomes |= set(por)
    return [np.vstack(v) for v in por.values()]


def malha_corpo(corpo) -> list[np.ndarray]:
    """Malha das faces de um corpo: [(n, 3, 3) em mm] por face com triângulos (corpos_do_doc)."""
    return [np.asarray(t, float).reshape(-1, 3, 3) * 1000 for fc in I.chamar(corpo, "corpo", "GetFaces") or ()
            for t in [I.chamar(fc, "face", "GetTessTriangles", True)] if t]
