"""Rodada 11 de tempo (23/dez): os atalhos da rodada 9 em montar_mastan voltam (a subdivisão das barras já entrou), e
cada um é conferido bit a bit contra a conta de antes:
- mastan.para_mastan = SAP_PARA_MASTAN @ p (zeros com sinal incluídos);
- mastan._cortes: barra só com a grade (sem carga, pontual nem nó no meio) sem montar o conjunto ordenado;
- pontas sem liberação sem AG.liberacoes/_ligacao (Ligacao() direto)."""
import itertools
import math

import numpy as np

from nucleo import abracadeira_giro as AG
from nucleo.modelo import Ligacao
from nucleo.sap import mastan as MS
from nucleo.sap.constantes import SAP_PARA_MASTAN
from nucleo.sap.geometria import _ligacao
from testes import modelos_grandes as MG


def _bits(v):
    return np.asarray(v, float).tobytes()


def test_para_mastan_igual_ao_produto():
    vals = [0.0, -0.0, 2.5, -2.5, 1e-300, -7.0e12]
    for p in itertools.product(vals, repeat=3):
        a = np.array(p)
        assert _bits(MS.para_mastan(a)) == _bits(SAP_PARA_MASTAN @ a), p
        assert _bits(MS.para_mastan(list(p))) == _bits(SAP_PARA_MASTAN @ a), p


def _cortes_antes(b, f, L, trecho_max, cargas_barra, pontuais, internos, nas_barras):
    """O trecho de montar_mastan antes do atalho."""
    cortes = {0.0, L}
    nseg = 1 if b.get("cabo") else max(1, math.ceil(L / trecho_max))
    cortes |= {L * k / nseg for k in range(1, nseg)}
    for _, tr in cargas_barra.get(f, []):
        for a, c, _, _ in tr:
            cortes |= {a, c}
    for x, _ in pontuais.get(f, []):
        cortes.add(min(max(float(x), 0.0), L))
    meio = internos.get(f, [])
    xs_j = [x for x, _ in meio]
    meio = [(x, ("P", q)) for x, q in nas_barras.get(f, []) if all(abs(x - y) > 1e-3 for y in xs_j)] + meio
    for x, _ in meio:
        cortes = {c for c in cortes if abs(c - x) > 1e-3} | {x}
    cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
    cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
    return cortes, meio


def test_cortes_iguais():
    rng = np.random.default_rng(9)
    Ls = [1e-7, 5e-4, 1.0, 499.9, 500.0, 500.0000001, 1234.5, 3000.0, 2 ** 0.5 * 1000, 17999.3]
    Ls += list(rng.uniform(1, 20000, 40))
    casos = [({}, {}, {}, {}), ({1: [(None, [(0.0, 300.0, 1, 1), (250.0, 900.0, 1, 2)])]}, {}, {}, {}),
             ({}, {1: [(-5.0, None), (120.0, None)]}, {}, {}), ({}, {}, {1: [(250.0, 7), (250.0005, 8)]}, {}),
             ({}, {}, {1: [(400.0, 7)]}, {1: [(400.0002, (0, 0, 0)), (800.0, (1, 1, 1))]})]
    for L in Ls:
        for cabo in (False, True):
            for tmax in (500.0, 250.0, L / 7, L / 3e3):
                for cg, pt, it, nb in casos:
                    b = {"cabo": True} if cabo else {}
                    novo = MS._cortes(b, 1, L, tmax, cg, pt, it, nb)
                    meio = novo.pop()
                    antes, meio_a = _cortes_antes(b, 1, L, tmax, cg, pt, it, nb)
                    assert _bits(novo) == _bits(antes) and len(novo) == len(antes), (L, cabo, tmax)
                    assert meio == meio_a


def test_pontas_iguais_as_de_liberacoes():
    """Com e sem rótulas: a 1ª e a última barra da malha de cada barra do SAP têm a Ligacao de antes."""
    for m in (MG.andaime_grande(3, 1, 2, 2, rotulas=True), MG.andaime_grande(3, 1, 2, 2, cabos=True)):
        mod, mapa = MS.montar_mastan(m, next(iter(m.combos)))
        giro = AG.preparar(m)
        for f, b in m.barras.items():
            els = mapa["barras"][f]["elementos"]
            pi, pj = mod.barras[els[0] - 1].lig_i, mod.barras[els[-1] - 1].lig_j
            for p, lg in (("i", pi), ("j", pj)):
                antes = _ligacao(AG.liberacoes(m, f, p, giro), b.get("mola"))
                assert vars(lg) == vars(antes), (f, p)
            for k in els[1:]:
                assert vars(mod.barras[k - 1].lig_i) == vars(Ligacao())
            for k in els[:-1]:
                assert vars(mod.barras[k - 1].lig_j) == vars(Ligacao())
