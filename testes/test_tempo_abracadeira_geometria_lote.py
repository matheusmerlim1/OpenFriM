"""Eixos e β das abraçadeiras que giram em lote (rodada 8 de tempo — abracadeira_giro._geometria_lote): a malha do
andaime igual bit a bit à do laço elemento a elemento; trechos de vários elementos, barra vertical e alvo paralelo
iguais a _eixos_base/beta_alvo; elemento repetido volta ao laço (None)."""
import pickle

import numpy as np

from nucleo import abracadeira_giro as AG
from nucleo.modelo import Barra, Modelo, No
from nucleo.sap.constantes import SAP_PARA_MASTAN
from nucleo.solver import _eixos_base, beta_alvo
from testes.test_abracadeira_giro import _andaime_vento


def test_malha_igual_ao_laco_um_a_um(tmp_path, monkeypatch):
    _, p = _andaime_vento(tmp_path, nome="lote")
    lote = pickle.dumps(p.malha("D"), protocol=4)
    monkeypatch.setattr(AG, "_geometria_lote", lambda *a: None)
    _, q = _andaime_vento(tmp_path, nome="laco")
    assert pickle.dumps(q.malha("D"), protocol=4) == lote


def _bits(a, b) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.array_equal(a.view(np.int64), b.view(np.int64))


def _trechos():
    rng = np.random.default_rng(3)
    mod = Modelo()
    for k in range(9):
        mod.nos.append(No(k + 1, *map(float, rng.uniform(-2e3, 2e3, 3))))
    mod.nos[4] = No(5, mod.nos[3].x, mod.nos[3].y, mod.nos[3].z - 700.0)          # vertical
    for k in range(8):
        mod.barras.append(Barra(k + 1, k + 1, k + 2, 1, 1))
    z = np.array([0.0, 0.0, 1.0])
    giro = {"giram": [10, 20], "u": {10: (np.array([1.0, 0.0, 0.0]), np.array([0.0, -0.0, 1.0])),
                                     20: (z, -z)}, "n": {10: z, 20: np.array([0.0, 1.0, 0.0])}}
    mapa = {"barras": {10: {"elementos": [1, 2, 3, 4]}, 20: {"elementos": [5, 6, 7, 8]}}}
    return mod, mapa, giro


def test_trechos_iguais_a_eixos_base_e_beta_alvo():
    mod, mapa, giro = _trechos()
    pre = list(AG._geometria_lote(mod, mapa, giro))
    k = 0
    for f in giro["giram"]:
        u1, u2 = AG._direcoes(giro, f)
        els = mapa["barras"][f]["elementos"]
        for j, e in enumerate(els):
            b = mod.barras[e - 1]
            ni, nj = mod.no(b.ni), mod.no(b.nj)
            ev = _eixos_base((ni.x, ni.y, ni.z), (nj.x, nj.y, nj.z))
            bv = beta_alvo(ev, SAP_PARA_MASTAN @ (u2 if j == len(els) - 1 else u1))
            assert _bits(pre[k][0], ev) and _bits([pre[k][1]], [bv])
            k += 1
    assert k == len(pre)


def test_elemento_repetido_volta_ao_laco():
    mod, mapa, giro = _trechos()
    mapa["barras"][20]["elementos"] = [4, 5]
    assert AG._geometria_lote(mod, mapa, giro) is None
