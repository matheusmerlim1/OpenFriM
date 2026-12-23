"""Modelo aberto já pronto (projeto salvo, SAP2000, SOLIDWORKS, IGES, modelo pronto): as linhas viram esboço editável.

Pedido de 16/dez ("ao abrir um modelo de referência já criado, permita editar o sketch desse modelo"): as barras do
modelo viram linhas de esboço com o perfil (``linhas_das_barras``) e as linhas soltas — sem esboço, com um "plano"
que é só a origem ("Modelo" = barras, "SOLIDWORKS", "IGES <arquivo>: Esboço 1") — passam a ser um esboço da árvore,
como no FeatureManager do SOLIDWORKS:

- linhas de uma mesma origem que cabem num plano → Esboço<n> nesse plano (um plano que já existe ou um XY/XZ/YZ novo
  na cota delas). Duplo clique ou botão direito › Editar esboço abre ele;
- linhas que não cabem num plano XY/XZ/YZ (pórtico espacial) → Esboço 3D (é assim que o SOLIDWORKS faz a peça
  soldada), que também abre pela árvore.

Mover uma ponta de linha com perfil leva o nó junto e a barra acompanha (o mesmo de um esboço desenhado aqui). As
linhas que já têm esboço, as do Esboço 3D e as de um plano de verdade não mudam — arquivo salvo depois disso abre igual.
"""
from __future__ import annotations

import numpy as np

from .esbocos import novo
from .linhas import esboco_do_modelo, planos_do_modelo
from .linhas_barras import linhas_das_barras
from .planos import ESBOCO_3D, plano_base


def plano_comum(m, pts, tol: float = 1.0) -> str | None:
    """Nome do plano que contém todos os pontos: um que já existe (XY, XZ, YZ da origem e os criados) ou um XY/XZ/YZ
    novo na cota deles (entra na lista de planos). None se não houver (pontos no espaço ou plano inclinado)."""
    P = np.asarray(pts, float).reshape(-1, 3)
    if not len(P):
        return None
    for p in planos_do_modelo(m):
        if np.all(np.abs((P - p.origem) @ p.normal) < tol):
            return p.nome
    for base, eixo in (("XY", 2), ("XZ", 1), ("YZ", 0)):
        if np.ptp(P[:, eixo]) < tol:
            p = plano_base(base, round(float(np.mean(P[:, eixo])), 3))
            esboco_do_modelo(m)["planos"].append(p)
            return p.nome
    return None


def soltas(m) -> dict[str, list[dict]]:
    """{origem: [linhas]} das linhas sem esboço cujo "plano" não é um plano de verdade nem o Esboço 3D."""
    e = esboco_do_modelo(m)
    reais = {p.nome for p in planos_do_modelo(m)} | {ESBOCO_3D}
    out: dict[str, list[dict]] = {}
    for ln in e["linhas"]:
        if not ln.get("esboco") and (ln.get("plano") or "") not in reais:
            out.setdefault(ln.get("plano") or "", []).append(ln)
    return out


def adotar(m, tol: float = 1.0) -> list[str]:
    """Barras → linhas com perfil; linhas soltas de cada origem → um esboço (plano) ou o Esboço 3D. Devolve os nomes
    dos esboços criados (+ "Esboço 3D" se alguma linha foi para ele)."""
    if not m.barras and not (getattr(m, "esboco", None) or {}).get("linhas"):
        return []                                    # modelo vazio: nada a fazer (nem cria o esboço no modelo)
    linhas_das_barras(m, tol)
    e = esboco_do_modelo(m)
    criados: list[str] = []
    for _origem, ls in soltas(m).items():
        pl = plano_comum(m, [q for ln in ls for q in (ln["a"], ln["b"])], tol)
        if pl is None:
            for ln in ls:
                ln["plano"] = ESBOCO_3D
            if ESBOCO_3D not in criados:
                criados.append(ESBOCO_3D)
            continue
        nome = novo(e, pl)
        for ln in ls:
            ln["plano"], ln["esboco"] = pl, nome
        criados.append(nome)
    return criados
