"""Trecho rígido (joint offset, ponto de inserção: barras de seção RIGIDO* da malha) na flambagem e na 2ª ordem,
como o SAP2000: rígido e sem rigidez geométrica.

Na 1ª ordem o trecho rígido é RIGIDO_FATOR (30) × a maior barra (nucleo/sap/mastan). Na flambagem e na P-Δ:
- esforço normal 0 na KG (o SAP2000 não põe rigidez geométrica no trecho rígido);
- rigidez maior, por trecho, pelo comprimento: f = R_RIGIDO·(L/Lm)³ entre RIGIDO_FATOR e RIGIDO_MAX (Lm = mediana
  das barras da malha que não são rígidas). Com 30× a coluna de seção composta com joint offset de 50,8 mm saía
  0,7 % abaixo do SAP2000 (1 000× = SAP2000); com 1 000× em todo trecho, o joint offset residual de 1,2 mm do galpão
  de tubos deixava a K mal condicionada e o λ caía 0,8 a 2,3 % abaixo do SAP2000 (24/dez). A razão entre a rigidez
  à flexão do trecho e a da barra típica fica em ~R_RIGIDO.
Sem trecho rígido: os mesmos objetos (bit a bit)."""
from __future__ import annotations

import copy
import dataclasses

import numpy as np

RIGIDO_MAX = 1000.0
R_RIGIDO = 1.0e6


def _fatores(mod, e_rig: np.ndarray) -> np.ndarray:
    """Fator sobre a seção RIGIDO (RIGIDO_FATOR × a maior barra) de cada trecho rígido: R_RIGIDO·(L/Lm)³ entre 1 e
    RIGIDO_MAX/RIGIDO_FATOR, em potências de 2 (poucas seções). A rigidez à translação do trecho (12·E·I/L³) fica
    no máximo ~R_RIGIDO × a da barra típica; o mesmo fator em A, I e J (com I menor que A e J o trecho curto gira:
    a rigidez à rotação, E·I/L e G·J/L, é a que segura o offset)."""
    from .sap.mastan import RIGIDO_FATOR
    xyz = np.array([(n.x, n.y, n.z) for n in mod.nos], float)
    ij = np.array([(b.ni - 1, b.nj - 1) for b in mod.barras], int)
    L = np.linalg.norm(xyz[ij[:, 1]] - xyz[ij[:, 0]], axis=1)
    Lm = float(np.median(L[~e_rig])) if (~e_rig).any() else float(L.max(initial=1.0))
    teto = RIGIDO_MAX / RIGIDO_FATOR
    f = np.clip(R_RIGIDO * (L[e_rig] / max(Lm, 1e-9)) ** 3 / RIGIDO_FATOR, 1.0, teto)
    return np.where(f >= teto, teto, 2.0 ** np.floor(np.log2(f)))


def preparar(mod):
    """(modelo da flambagem/P-Δ, máscara dos trechos rígidos) — o modelo com a rigidez de _fatores nos trechos
    rígidos; sem trecho rígido: (o mesmo modelo, None)."""
    rig = {s.id for s in mod.secoes if s.nome.startswith("RIGIDO")}
    if not rig:
        return mod, None
    e_rig = np.array([b.secao in rig for b in mod.barras], bool)
    if not e_rig.any():
        return mod, None
    so_barra = np.array([mod.secoes[b.secao - 1].nome == "RIGIDO" for b in mod.barras], bool)   # link fica igual
    fat = _fatores(mod, e_rig)[so_barra[e_rig]]
    novo = copy.copy(mod)
    novo.secoes = list(mod.secoes)
    novo.barras = list(mod.barras)
    ids = {}
    for e, f in zip(np.flatnonzero(so_barra), fat):
        b = mod.barras[e]
        chave = (b.secao, float(f))
        if chave not in ids:
            s = mod.secoes[b.secao - 1]
            novo.secoes.append(dataclasses.replace(s, id=len(novo.secoes) + 1, A=s.A * f, Izz=s.Izz * f,
                                                   Iyy=s.Iyy * f, J=s.J * f))
            ids[chave] = len(novo.secoes)
        novo.barras[e] = dataclasses.replace(b, secao=ids[chave])
    return novo, e_rig


def normais(N: np.ndarray, e_rig) -> np.ndarray:
    """N da KG: 0 nos trechos rígidos (o mesmo objeto sem trecho rígido)."""
    return N if e_rig is None else np.where(e_rig, 0.0, np.asarray(N, float))


def sem_trecho_rigido(mod, N: np.ndarray):
    """(modelo, N) da flambagem e da P-Δ: trechos rígidos sem esforço normal na KG e com a rigidez de _fatores.
    Sem trecho rígido: os mesmos objetos."""
    novo, e_rig = preparar(mod)
    return novo, normais(N, e_rig)
