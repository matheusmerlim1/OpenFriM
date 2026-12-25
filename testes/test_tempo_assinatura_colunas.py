"""Rodada 31 de tempo — assinatura estrutural por colunas (nucleo/hash_tabela): os dicionários grandes do ModeloSAP
(juntas, barras, rótulos…) viram bytes de arrays numpy / um repr por coluna em vez de um f-string por número
(andaime de 13 mil barras: ~0,07 → ~0,013 s). Toda mudança estrutural muda a chave; mudança só de carga não."""
import copy

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.hash_tabela import MINIMO, hash_campos
from nucleo.sap.mastan_cargas import assinatura_estrutural
from testes import modelos_grandes as MG


def _modelo():
    m = MG.andaime_grande(4, 2, 3, n_combos=2, rotulas=True)
    M.adicionar_link(m, 1, 2, M.prop_link_para(m, [True] * 6))
    return m


def _f(m):
    return next(iter(m.barras))


EDICOES = {
    "no_x": lambda m: m.juntas[1].__setitem__(0, m.juntas[1][0] + 1e-9),
    "no_menos_zero": lambda m: m.juntas.__setitem__(1, np.where(m.juntas[1] == 0, -0.0, m.juntas[1])),
    "no_novo": lambda m: m.juntas.__setitem__(max(m.juntas) + 1, np.array([1.0, 2.0, 3.0])),
    "no_int": lambda m: m.juntas.__setitem__(1, m.juntas[1].astype(np.int64)),
    "apoio": lambda m: m.restricoes.__setitem__(1, (True,) * 6),
    "apoio_sai": lambda m: m.restricoes.pop(next(iter(m.restricoes))),
    "secao": lambda m: m.barras[_f(m)].__setitem__("secao", "OUTRA"),
    "ponta": lambda m: m.barras[_f(m)].__setitem__("j", m.barras[_f(m)]["j"] + 1),
    "cardinal_float": lambda m: m.barras[_f(m)].__setitem__("cardinal", 10.0),
    "cardinal_bool": lambda m: m.barras[2].__setitem__("t", False),
    "rotula": lambda m: m.barras[_f(m)].__setitem__("rel_i", ("M2I",)),
    "campo_novo": lambda m: m.barras[_f(m)].__setitem__("ang", 30.0),
    "barra_sai": lambda m: m.barras.pop(_f(m)),
    "ordem_campos": lambda m: m.barras.__setitem__(_f(m), dict(reversed(list(m.barras[_f(m)].items())))),
    "secao_prop": lambda m: next(iter(m.secoes.values())).__setitem__("A", 1.5),
    "link": lambda m: next(iter(m.links.values())).__setitem__("j", 3),
    "rotulo": lambda m: m.rotulos["juntas"].__setitem__(1, "N1"),
}


@pytest.mark.parametrize("nome", sorted(EDICOES))
def test_mudanca_estrutural_muda_a_chave(nome):
    m = _modelo()
    antes = assinatura_estrutural(m)
    assert antes is not None and antes == assinatura_estrutural(copy.deepcopy(m))
    EDICOES[nome](m)
    assert assinatura_estrutural(m) != antes


def test_so_carga_nao_muda():
    m = _modelo()
    antes = assinatura_estrutural(m)
    m.padroes["LIVE"].nos.append((1, np.array([300.0, 0.0, -900.0, 0, 0, 0])))
    m.padroes["VX"].barras[0].trechos[0] = (0.0, m.padroes["VX"].barras[0].trechos[0][1], 0.4, 0.4)
    m.padroes["NOVO"] = M.Padrao("NOVO", 1.0)
    M.definir_combinacao(m, "CX", [("DEAD", 2.0), ("NOVO", 1.0)])
    assert assinatura_estrutural(m) == antes


def test_colunas_distinguem_tipos_e_valores():
    base = {i: {"a": i, "b": float(i), "c": (i, "x"), "d": None, "e": np.arange(3.0) + i} for i in range(MINIMO)}
    h0 = hash_campos({"t": base})
    assert h0 == hash_campos({"t": copy.deepcopy(base)})
    variantes = [("a", 1.0), ("a", True), ("b", 1), ("b", -0.0), ("c", (0, "y")), ("c", [0, "x"]), ("d", 0),
                 ("d", "None"), ("e", np.arange(3)), ("e", np.arange(4.0)), ("e", (0.0, 1.0, 2.0))]
    vistos = {h0}
    for campo, valor in variantes:
        t = copy.deepcopy(base)
        t[0][campo] = valor
        h = hash_campos({"t": t})
        assert h not in vistos, (campo, valor)
        vistos.add(h)
    t = copy.deepcopy(base)
    t[MINIMO] = t.pop(0)                                  # outra chave, mesmo conteúdo
    assert hash_campos({"t": t}) not in vistos
    assert hash_campos({"t": base, "u": 1}) != hash_campos({"t": base, "u": 1.0})
