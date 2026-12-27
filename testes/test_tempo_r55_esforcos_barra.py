"""Rodada 55 de tempo — selecionar uma barra (interface/janela/mouse.selecionar → Projeto.esforcos_barra) montava a
tabela de esforços de TODAS as barras e filtrava a da barra: andaime de 12 260 barras, 41 ms por clique. Agora
saida_sap.tabela_esforcos_barra monta só as linhas da barra (~5 ms) — as mesmas linhas, valores e tipos."""
import pytest

from nucleo import modelador as M
from nucleo import saida_sap as SS
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG
from testes.cronometro import mais_rapida


def _antigo(proj, rod, frame, passo=-1):
    mapa = proj.mapa(rod.combo)
    return [r for r in SS.tabela_esforcos(proj.sap, mapa, rod.passos[passo], rod.combo) if r["Frame"] == frame]


def _linhas(ls):
    return [[(k, type(v), repr(v)) for k, v in r.items()] for r in ls]


@pytest.fixture(params=["andaime", "misto", "casca"])
def rodado(request, tmp_path):
    m = {"andaime": lambda: MG.andaime_grande(4, 2, 3, 2), "misto": lambda: MG.portico_misto(),
         "casca": lambda: MG.portico_misto(casca=True)}[request.param]()
    p = Projeto.abrir(str(M.escrever_s2k(m, tmp_path / "m.$2k")), tmp_path / "t")
    return p, p.rodar(p.combos[0], "1a", "interno")


def test_mesmas_linhas_que_filtrar_a_tabela(rodado):
    p, rod = rodado
    for f in list(p.sap.barras) + [-1]:                        # -1: barra que não existe → nada
        assert _linhas(p.esforcos_barra(rod, f)) == _linhas(_antigo(p, rod, f))


def test_mais_rapido_no_andaime_grande(tmp_path):
    p = Projeto.abrir(str(M.escrever_s2k(MG.andaime_grande(12, 4, 10, 2), tmp_path / "a.$2k")), tmp_path / "t")
    rod = p.rodar(p.combos[0], "1a", "interno")
    f = list(p.sap.barras)[len(p.sap.barras) // 2]
    mais_rapida(lambda: p.esforcos_barra(rod, f), lambda: _antigo(p, rod, f), fator=0.5)
