"""Tempo r56 (2): selecionar uma barra — Projeto.esforcos_barra (saida_sap.tabela_esforcos_barra) fazia as colunas
de TODAS as estações do modelo (esforcos_colunas, ~3 ms no andaime de 11 mil barras) e a busca das linhas da barra
numa lista (~3 ms); agora as contas só nas linhas da barra (faixa guardada na estrutura das estações) — as contas
são linha a linha, então os mesmos bits, tipos e ordem que filtrar a tabela inteira. Cobre L/2 (meio), eixos que
giram (abraçadeira que gira) e U (centro de cisalhamento); cascas continuam pela tabela inteira (test r55)."""
import numpy as np

from nucleo import modelador as M
from nucleo import saida_sap as SS
from nucleo.projeto import Projeto
from testes import bateria_sap_erros10_u as BU, bateria_sap_erros8 as B8
from testes import modelos_grandes as MG
from testes.cronometro import mais_rapida

MODELOS = {"andaime": lambda: MG.andaime_grande(3, 1, 2, 2),
           "solto": lambda: MG.andaime_solto(3, 1, 2, 2, cintas=False),
           "upn": BU.CASOS["portico_upn"], "trelica_2l": B8.CASOS["trelica_2l"]}


def _antigo(proj, rod, frame):
    mapa = proj.mapa(rod.combo)
    return [r for r in SS.tabela_esforcos(proj.sap, mapa, rod.passos[-1], rod.combo) if r["Frame"] == frame]


def _linhas(ls):
    return [[(k, type(v), repr(v)) for k, v in r.items()] for r in ls]


def _rodado(tmp_path, nome):
    p = Projeto.abrir(str(M.escrever_s2k(MODELOS[nome](), tmp_path / f"{nome}.$2k")), tmp_path / nome)
    return p, p.rodar(p.combos[0], "1a", "interno")


def test_mesmos_bits_e_casos_cobertos(tmp_path):
    vistos = {"meio": False, "gira": False, "u": False}
    for nome in MODELOS:
        p, rod = _rodado(tmp_path, nome)
        est = SS._estrutura(p.sap, p.mapa(rod.combo))
        for k in vistos:
            vistos[k] |= bool(np.any(est[k]))
        for f in list(p.sap.barras) + [-1]:
            assert _linhas(p.esforcos_barra(rod, f)) == _linhas(_antigo(p, rod, f)), (nome, f)
    assert all(vistos.values()), vistos


def test_faixa_das_barras(tmp_path):
    p, rod = _rodado(tmp_path, "andaime")
    est = SS._estrutura(p.sap, p.mapa(rod.combo))
    fx = SS._faixa(est)
    assert SS._faixa(est) is fx
    for f, (a, b) in fx.items():
        assert set(est["frame"][a:b]) == {f} and est["frame"].count(f) == b - a


def test_mais_rapido_que_a_r55(tmp_path):
    p = Projeto.abrir(str(M.escrever_s2k(MG.andaime_grande(12, 4, 10, 2), tmp_path / "a.$2k")), tmp_path / "t")
    rod = p.rodar(p.combos[0], "1a", "interno")
    f = list(p.sap.barras)[len(p.sap.barras) // 2]
    mapa, res = p.mapa(rod.combo), rod.passos[-1]

    def r55():
        est, cols = SS.esforcos_colunas(p.sap, mapa, res)
        return [i for i, x in enumerate(est["frame"]) if x == f]
    mais_rapida(lambda: p.esforcos_barra(rod, f), r55, fator=0.5)
