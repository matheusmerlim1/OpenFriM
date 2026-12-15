"""Esboço na face de uma chapa (como o "Esboço" com uma face selecionada no SOLIDWORKS): a face plana sob o cursor
vira um plano do modelo, com a origem na face e os eixos alinhados aos planos globais (v para cima)."""
from __future__ import annotations

import numpy as np

from . import chapas as CH
from .esboco_modelo.linhas import esboco_do_modelo
from .esboco_modelo.plano_ref import plano_normal
from .malha_poligono import _dentro


def todas_as_faces(m) -> list[dict]:
    """Faces planas de todas as chapas do modelo (ver chapas.faces)."""
    e = esboco_do_modelo(m)
    return [f for c in CH.lista(e) for f in CH.faces(m, c)]


def _dentro_da_face(f: dict, q: np.ndarray) -> bool:
    p = plano_normal(f["origem"], f["normal"])
    xy = np.array([p.para_2d(a) for a in f["anel"]])
    pt = np.array([p.para_2d(q)])
    if not _dentro(pt, xy)[0]:
        return False
    return not any(_dentro(pt, np.array([p.para_2d(a) for a in fu]))[0] for fu in f.get("furos", []))


def face_no_raio(m, r0, r1) -> tuple[float, dict] | None:
    """(t, face) da face de chapa que o raio r0 → r1 acerta primeiro (t = fração de r1 − r0); None se nenhuma."""
    r0, r1 = np.asarray(r0, float), np.asarray(r1, float)
    d = r1 - r0
    melhor = None
    for f in todas_as_faces(m):
        n = np.asarray(f["normal"], float)
        den = float(d @ n)
        if abs(den) < 1e-12:
            continue
        t = float((np.asarray(f["origem"], float) - r0) @ n) / den
        if t < 0 or (melhor is not None and t >= melhor[0]):
            continue
        if _dentro_da_face(f, r0 + t * d):
            melhor = (t, f)
    return melhor


def face_por_nome(m, nome: str) -> dict | None:
    return next((f for f in todas_as_faces(m) if f["nome"] == nome), None)


def plano_da_face(m, nome: str, tol: float = 1e-6) -> str | None:
    """Nome do plano do modelo na face `nome` da chapa; cria o plano se ainda não existir (um igual — mesma normal e
    mesmo plano geométrico — é reaproveitado). None se a face não existe."""
    f = face_por_nome(m, nome)
    if f is None:
        return None
    e = esboco_do_modelo(m)
    n, o = np.asarray(f["normal"], float), np.asarray(f["origem"], float)
    for p in e["planos"]:
        if p.nome == nome or (np.allclose(p.normal, n, atol=tol) and abs(float((o - p.origem) @ n)) < 1e-3):
            return p.nome
    e["planos"].append(plano_normal(o, n, nome=nome))
    return nome
