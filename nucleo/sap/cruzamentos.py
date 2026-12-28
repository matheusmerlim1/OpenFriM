"""Malha automática nos CRUZAMENTOS de barras (FRAME AUTO MESH ASSIGNMENTS, AtFrames = Yes) — caça erros-42.

Antes ignorada (sem aviso até a erros-42): diagonais em X que se cruzam sem nó ficavam soltas. Medido no SAP2000 26
(testes/bateria_sap_erros42_cruz, torre com X nas 4 faces e vento numa diagonal de cada X): o SAP2000 divide as
DUAS barras no ponto de cruzamento e as liga lá só quando as duas têm AtFrames (uma só: resultado igual ao de
nenhuma); barras que passam afastadas (80 mm) não se ligam; pilar/viga que só tocam as diagonais nos nós não mudam
nada. Sem a ligação: 400 % nos deslocamentos e 568 % nos esforços.

Aqui: m.barras[f]["malha_cruz"] = True (lido e gravado de volta); cruzamentos() acha os pares (pontos mais
próximos a menos de TOL, no interior das duas barras) e montar_mastan (nucleo/sap/mastan) corta as duas barras
lá num nó COMPARTILHADO (marca ("X", ponto) na lista de nós do meio)."""
from __future__ import annotations

import numpy as np

TOL = 1.0                                       # mm: distância entre os eixos para ser cruzamento (a dos nós no meio)


def _par(a0, a1, b0, b1) -> tuple | None:
    """(s, t, ponto) do cruzamento dos segmentos (distâncias a partir de a0 e b0) ou None."""
    u, v, w = a1 - a0, b1 - b0, a0 - b0
    La, Lb = float(np.linalg.norm(u)), float(np.linalg.norm(v))
    u, v = u / La, v / Lb
    c = float(u @ v)
    den = 1.0 - c * c
    if den < 1e-12:                             # paralelas: sem ponto único
        return None
    d, e = float(u @ w), float(v @ w)
    s, t = (c * e - d) / den, (e - c * d) / den
    if not (TOL < s < La - TOL and TOL < t < Lb - TOL):
        return None
    pa, pb = a0 + s * u, b0 + t * v
    if float(np.linalg.norm(pa - pb)) > TOL:
        return None
    return s, t, (pa + pb) / 2


def cruzamentos(m) -> dict[int, list]:
    """{barra: [(distância ao nó I, ("X", ponto))]} dos cruzamentos entre barras com malha_cruz (as duas)."""
    fs = [f for f, b in m.barras.items() if b.get("malha_cruz")]
    if len(fs) < 2:
        return {}
    J = m.juntas
    A = np.array([J[m.barras[f]["i"]] for f in fs], float)
    B = np.array([J[m.barras[f]["j"]] for f in fs], float)
    lo, hi = np.minimum(A, B) - TOL, np.maximum(A, B) + TOL
    ordem = np.argsort(lo[:, 0], kind="stable")
    lo_x = lo[ordem, 0]
    out: dict[int, list] = {}
    for k, i in enumerate(ordem):
        fim = int(np.searchsorted(lo_x, hi[i, 0], side="right"))
        cand = ordem[k + 1:fim]
        if not len(cand):
            continue
        cand = cand[np.all((lo[cand] <= hi[i]) & (hi[cand] >= lo[i]), axis=1)]
        for j in cand.tolist():
            r = _par(A[i], B[i], A[j], B[j])
            if r is None:
                continue
            s, t, q = r
            out.setdefault(fs[i], []).append((s, ("X", q)))
            out.setdefault(fs[j], []).append((t, ("X", q)))
    return {f: sorted(v, key=lambda x: x[0]) for f, v in out.items()}


def juntar(nas_barras: dict, cruz: dict) -> dict:
    """Pontos das chapas (nucleo/sap/chapas_sap.pontos_nas_barras) + cruzamentos, por barra, em ordem."""
    if not cruz:
        return nas_barras
    out = dict(nas_barras)
    for f, v in cruz.items():
        out[f] = sorted(list(out.get(f, [])) + v, key=lambda x: x[0])
    return out


class Compartilhados:
    """Nó da malha de cada ponto de cruzamento (o mesmo para as duas barras)."""

    def __init__(self, novo_no):
        self.novo_no, self.nos = novo_no, {}

    def no(self, q) -> int:
        k = tuple(np.round(np.asarray(q, float), 3).tolist())
        if k not in self.nos:
            self.nos[k] = self.novo_no(np.asarray(q, float))
        return self.nos[k]
