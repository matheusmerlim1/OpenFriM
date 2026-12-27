"""Mola acoplada entre dois nós da malha, em qualquer direção (erros-25): mod.molas_par = [(nó a, nó b, matriz 6×6
nos eixos da malha como tupla de 36, penalidade)]. A rigidez entra como [[M, −M], [−M, M]] nos 12 GDL dos dois nós.

Dois usos (nucleo/sap/mastan):
- link de comprimento nulo com rigidez finita entre dois nós livres (nucleo/links_mola.entre_nos) — antes rígido,
  com aviso; M = Σ k·e·eᵀ nos eixos locais do link (1 = +Z, 2 = +X, 3 = +Y, girados do ângulo do link);
- apoio nos eixos locais do nó (JOINT LOCAL AXES do SAP2000, apoio inclinado — nucleo/apoio_local): o nó fica livre
  e um nó auxiliar no mesmo lugar, todo preso, prende as direções locais por penalidade (M = Σ e·eᵀ das direções
  presas, penalidade=True). A reação sai no nó auxiliar (K·d − F, como a de qualquer apoio).
Erros-26: entrada com a matriz 12×12 inteira (tupla de 144) = link COM comprimento e rigidez finita (nucleo/
links_mola.aplicar_entre, molas no ponto de corte como no SAP2000); penalidade "t"/"r" = escala pela referência de
translação/rotação só (a matriz já acopla os dois).
Penalidade: M é escalada por fator × o maior termo da diagonal dos GDL de translação (ou de rotação) dos dois nós —
a mesma regra dos vínculos (solver._vinculos, erro relativo ~1/fator). Só o solver interno monta estas molas
(opensees_cisalhamento.motor_para: os outros motores passam para ele, com aviso)."""
from __future__ import annotations

import numpy as np


def matriz(eixos, k6) -> np.ndarray:
    """6×6 da mola: eixos = 3 vetores (malha) dos eixos 1, 2, 3; k6 = rigidez de U1 U2 U3 R1 R2 R3 (0 = nada)."""
    E = np.asarray(eixos, float)
    M = np.zeros((6, 6))
    for g, k in enumerate(k6):
        if k:
            e = E[g % 3]
            M[3 * (g // 3):3 * (g // 3) + 3, 3 * (g // 3):3 * (g // 3) + 3] += float(k) * np.outer(e, e)
    return M


def adicionar(mod, a: int, b: int, M: np.ndarray, penalidade=False) -> None:
    """M 6×6 ([[M, −M], [−M, M]]) ou 12×12 (inteira); penalidade False, True ou "t"/"r" (só a 12×12)."""
    if not np.any(M):
        return
    if getattr(mod, "molas_par", None) is None:
        mod.molas_par = []
    pen = penalidade if isinstance(penalidade, str) else bool(penalidade)
    mod.molas_par.append((int(a), int(b), tuple(float(x) for x in np.asarray(M, float).ravel()), pen))


def _escala(diag, d0, dofs, fator: float) -> float:
    """Escala da penalidade: fator × o maior termo da diagonal nos GDL. Com d0 (a diagonal ANTES das penalidades de
    diafragma/corpo, erros-34) e esses GDL com rigidez própria, fator × d0 — senão (nó só de corpo rígido: junta e nó
    mestre da rótula na casca) a diagonal já penalizada × 1. Antes era fator × a penalizada: 1e5 × 1e5 × … e a
    solução perdia o equilíbrio (pórtico com viga rotulada em CASCAS: reações 44 % acima da carga)."""
    if diag is None:
        return fator
    if d0 is not None:
        r0 = float(np.max(np.abs(d0[dofs])))
        return fator * r0 if r0 > 1.0 else max(float(np.max(np.abs(diag[dofs]))), 1.0)
    return fator * max(float(np.max(np.abs(diag[dofs]))), 1.0)


def _blocos(mod, diag, fator: float, d0=None):
    for a, b, Mt, pen in getattr(mod, "molas_par", None) or []:
        dofs = np.r_[6 * (a - 1):6 * a, 6 * (b - 1):6 * b]
        if len(Mt) == 144:                                  # link com comprimento (erros-26)
            B = np.array(Mt, float).reshape(12, 12)
            if pen:
                idx = np.r_[0:3, 6:9] if pen == "t" else np.r_[3:6, 9:12]
                B = B * _escala(diag, d0, dofs[idx], fator)
            yield dofs, B
            continue
        M = np.array(Mt, float).reshape(6, 6)
        if pen:
            for s in (slice(0, 3), slice(3, 6)):
                M[s, s] *= _escala(diag, d0, np.r_[dofs[s], dofs[6:][s]], fator)
        yield dofs, np.block([[M, -M], [-M, M]])


def triplas(mod, diag=None, fator: float = 1e5, d0=None) -> tuple[list, list, list]:
    """(linhas, colunas, valores) das molas para somar numa matriz esparsa; diag = diagonal da K sem elas."""
    li, co, va = [], [], []
    for dofs, B in _blocos(mod, diag, fator, d0):
        li += np.repeat(dofs, 12).tolist()
        co += np.tile(dofs, 12).tolist()
        va += B.ravel().tolist()
    return li, co, va


def somar_denso(mod, K: np.ndarray, fator: float = 1e5, d0=None) -> None:
    if not getattr(mod, "molas_par", None):
        return
    d = np.abs(np.diag(K)).copy()
    for dofs, B in _blocos(mod, d, fator, d0):
        K[np.ix_(dofs, dofs)] += B


def penalizados(mod, pen: np.ndarray) -> None:
    """Marca em pen os GDL com penalidade (fora da referência dos GDL sem rigidez)."""
    for a, b, Mt, p in getattr(mod, "molas_par", None) or []:
        if p and len(Mt) == 144:
            M = np.abs(np.array(Mt, float).reshape(12, 12)).sum(axis=1) > 0
            pen[np.r_[6 * (a - 1):6 * a, 6 * (b - 1):6 * b][M]] = True
        elif p:
            M = np.abs(np.array(Mt, float).reshape(6, 6)).sum(axis=1) > 0
            for n in (a, b):
                pen[6 * (n - 1) + np.flatnonzero(M)] = True


def chave(mod) -> list:
    return list(getattr(mod, "molas_par", None) or [])
