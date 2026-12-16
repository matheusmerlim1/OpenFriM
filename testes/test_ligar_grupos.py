"""Grupos de tubos que não se ligam (16/dez): o braço novo só encosta na torre (sem abraçadeira) e é preso por
grampo de viga na mesa de uma viga de aço — "só dentro do grupo" / "não ligar com" e apoios rotulados de grampo."""
import numpy as np
import pytest

from nucleo import ligar_grupos as LG
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo.projeto import Projeto

D = 48.3


def _torre_e_braco():
    """Torre: dois montantes (x = 0 e 2000) e uma travessa entre eles a z = 2000 (encostada, y = D). Braço: tubo
    horizontal em y que encosta no montante x = 2000 (x = 2000 + D, z = 1500) e passa SOBRE uma viga W (eixo em x,
    z = 1500 − D/2 − 100, altura 200) em y = 1500."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", D, tw=3.2)
    m.secoes["W"] = dict(M.secao_catalogo("W200X26.6", "A36"), SectionName="W")
    torre, braco = [], []
    for x in (0, 2000):
        torre.append(M.adicionar_barra(m, M.adicionar_no(m, x, 0, 0), M.adicionar_no(m, x, 0, 3000), "T48"))
        M.definir_apoio(m, next(n for n, c in m.juntas.items() if tuple(c) == (x, 0, 0)), M.APOIOS["Engaste"])
    torre.append(M.adicionar_barra(m, M.adicionar_no(m, -100, D, 2000), M.adicionar_no(m, 2100, D, 2000), "T48"))
    braco.append(M.adicionar_barra(m, M.adicionar_no(m, 2000 + D, -200, 1500), M.adicionar_no(m, 2000 + D, 2500, 1500), "T48"))
    zv = 1500 - D / 2 - float(m.secoes["W"]["t3"]) / 2
    viga = M.adicionar_barra(m, M.adicionar_no(m, 1000, 1500, zv), M.adicionar_no(m, 3000, 1500, zv), "W")
    m.grupos["TORRE"], m.grupos["BRACO"] = torre, braco
    return m, viga


def _ligacoes_braco_torre(m):
    br = {f for f in m.barras if abs(m.juntas[m.barras[f]["i"]][0] - (2000 + D)) < 1
          and abs(m.juntas[m.barras[f]["j"]][0] - (2000 + D)) < 1}
    return [f for f in m.barras if LT.eh_ligacao(m, f) and any(m.barras[f][q] in {m.barras[g][r] for g in br
                                                                                   for r in "ij"} for q in "ij")]


def test_padrao_liga_tudo_como_antes():
    m, _ = _torre_e_braco()
    LT.ligar(m)
    assert _ligacoes_braco_torre(m)


@pytest.mark.parametrize("modo", ["dentro", "nao"])
def test_grupos_que_nao_se_ligam(modo, tmp_path):
    m, _ = _torre_e_braco()
    if modo == "dentro":
        LG.definir_so_dentro(m, "BRACO")
    else:
        LG.definir_nao_ligar(m, "TORRE", "BRACO")
    r = LT.ligar(m)
    assert not _ligacoes_braco_torre(m)
    assert any(LT.eh_ligacao(m, f) for f in r["barras_novas"])          # a torre continua ligada por dentro
    p = Projeto(tmp_path / "g.$2k", tmp_path / "t", m)                   # a escolha vai para o arquivo
    p.salvar(tmp_path / "g.$2k")
    m2 = Projeto.abrir(tmp_path / "g.$2k", tmp_path / "t2").sap
    assert LG.so_dentro(m2) == LG.so_dentro(m) and LG.nao_ligar(m2) == LG.nao_ligar(m)


def test_apoio_de_grampo_na_mesa_da_viga():
    m, viga = _torre_e_braco()
    LG.definir_so_dentro(m, "BRACO")
    LT.ligar(m)
    nos = LG.apoios_grampo(m, "BRACO")
    assert len(nos) == 1
    n = nos[0]
    assert np.allclose(m.juntas[n], (2000 + D, 1500, 1500)) and m.restricoes[n] == (True, True, True, False, False, False)
    assert LG.apoios_grampo(m, "BRACO") == nos                           # de novo: o mesmo nó, sem duplicar
    m2, _ = _torre_e_braco()                                               # viga 500 mm abaixo: nenhum grampo
    for q in "ij":
        m2.juntas[m2.barras[viga][q]][2] -= 500
    assert LG.apoios_grampo(m2, "BRACO") == []


def test_erros_de_grupo():
    m, _ = _torre_e_braco()
    with pytest.raises(ValueError):
        LG.definir_so_dentro(m, "NAO_EXISTE")
    with pytest.raises(ValueError):
        LG.definir_nao_ligar(m, "TORRE", "TORRE")
    LG.definir_nao_ligar(m, "TORRE", "BRACO")
    LG.definir_nao_ligar(m, "BRACO", "TORRE", False)
    assert not LG.nao_ligar(m)
