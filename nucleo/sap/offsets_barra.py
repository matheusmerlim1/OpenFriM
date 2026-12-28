"""Trechos de extremidade da barra (end length offsets do SAP2000: FRAME OFFSET ALONG LENGTH ASSIGNMENTS), erros-37.

Antes lidos com o aviso "ignorados — a barra vai de nó a nó". Comum em arquivos de terceiros (o SAP2000 calcula os
comprimentos pela ligação, "Automatic from connectivity"). Como o SAP2000 26 (medido em testes/bateria_sap_erros37
off_rz0/off_rz05/off_rz1/off_rel):
- barra["off"] = (L1, L2, rz): comprimentos nas pontas I e J (mm) e fator de trecho rígido;
- a parte rz·L1 (e rz·L2) junto ao nó é RÍGIDA À FLEXÃO E AO CORTANTE (secao_rigida: I e Z da seção RIGIDO da
  malha, sem deformação por cortante); a área e a torção ficam as da barra (o SAP2000 não enrijece o axial: U3 do
  topo do pilar com rz = 1 só 0,4 % menor; com tudo rígido saía 2,5 % menor); nome "RIGIDO_OFF …": sem rigidez
  geométrica, como os trechos rígidos (nucleo/trecho_rigido); o resto do offset é flexível com a seção da barra; as
  cargas valem em toda a barra;
- os esforços (tabela, diagramas, norma) saem só no comprimento LIVRE, da face L1 à face L − L2 (estações
  medidas do nó I, como o SAP2000); as liberações ficam nas faces (pontas do comprimento livre).
cortes(): os pontos que a malha precisa (faces e fim dos trechos rígidos); faixas(): os elementos rígidos e os do
comprimento livre."""
from __future__ import annotations

import dataclasses

import numpy as np

TABELA = "FRAME OFFSET ALONG LENGTH ASSIGNMENTS"


def secao_rigida(mod, sec: int, I: float, Z: float) -> int:
    """Seção (id) do trecho rígido do offset da barra de seção `sec` (uma por seção, guardada no modelo)."""
    memo = mod.__dict__.setdefault("_secoes_off", {})
    if sec not in memo:
        s = mod.secoes[sec - 1]
        mod.secoes.append(dataclasses.replace(s, id=len(mod.secoes) + 1, nome=f"RIGIDO_OFF {s.nome}", Izz=I, Iyy=I,
                                              Zzz=Z, Zyy=Z, Ayy=np.inf, Azz=np.inf, Cw=0.0))
        memo[sec] = len(mod.secoes)
    return memo[sec]


def ler(T: dict, barras: dict, rf, fL: float) -> None:
    """barra["off"] = (L1, L2, rz) das linhas com algum comprimento (mm)."""
    for r in T.get(TABELA, []) or []:
        try:
            f = rf(r["Frame"])
        except (KeyError, ValueError, TypeError):
            continue
        l1 = float(r.get("LengthI", r.get("Length1", 0.0)) or 0.0) * fL
        l2 = float(r.get("LengthJ", r.get("Length2", 0.0)) or 0.0) * fL
        rz = float(r.get("RigidFactor", r.get("RigidFact", 0.0)) or 0.0)
        if f in barras and (l1 > 0 or l2 > 0):
            barras[f]["off"] = (l1, l2, min(max(rz, 0.0), 1.0))


def linhas_s2k(m, F) -> list[dict]:
    return [dict(Frame=F(f), Type="User", LengthI=float(b["off"][0]), LengthJ=float(b["off"][1]),
                 RigidFactor=float(b["off"][2])) for f, b in sorted(m.barras.items()) if b.get("off")]


def cortes(b: dict, L: float, cs: list) -> list:
    """cs (cortes da barra, ordenados) com as faces e o fim dos trechos rígidos."""
    l1, l2, rz = _limitado(b["off"], L)
    novos = {x for x in (l1, L - l2, rz * l1, L - rz * l2) if 1e-6 < x < L - 1e-6}
    out = sorted(set(cs) | novos)
    return [c for k, c in enumerate(out) if k == 0 or c - out[k - 1] > 1e-6]


def faixas(b: dict, L: float, cs: list) -> tuple[set, int, int]:
    """({k: elemento rígido}, 1º e último k do comprimento livre) para os elementos k = [cs[k], cs[k+1]]."""
    l1, l2, rz = _limitado(b["off"], L)
    n = len(cs) - 1
    rig = {k for k in range(n) if cs[k + 1] <= rz * l1 + 1e-6 or cs[k] >= L - rz * l2 - 1e-6} if rz > 0 else set()
    livres = [k for k in range(n) if cs[k] >= l1 - 1e-6 and cs[k + 1] <= L - l2 + 1e-6]
    if not livres:                                     # offsets maiores que a barra: a barra inteira
        return rig, 0, n - 1
    return rig, livres[0], livres[-1]


def _limitado(off, L: float) -> tuple[float, float, float]:
    l1, l2, rz = off
    if l1 + l2 >= L:                                   # o SAP2000 recusa; aqui: proporcional, sobra 1 %
        e = 0.99 * L / (l1 + l2)
        l1, l2 = l1 * e, l2 * e
    return l1, l2, rz
