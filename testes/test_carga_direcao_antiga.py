"""Regressão do merge de cargas-grupos (23/dez): o campo "modo" (eixo/comp/plano) entrou e a direção "comp" saiu da
lista de direções. Quem chamava ``pcc.definir("direcao", "comp")`` (API, testes de simulação, rotinas antigas)
caía calado na 1ª opção (Gravidade) com o "valor" que sobrou no painel — a força digitada em Fx/Fy/Fz sumia. Agora
"comp" vira modo componentes, outra direção volta o modo para "eixo", e carga com tudo zero é recusada com
mensagem."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401


def _modelo(j, tmp_path):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, 0) for x in (0, 3000)]
    fs = [M.adicionar_barra(m, n[0], n[1], "T48")]
    j._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", m))
    return j.proj.sap, n, fs


def test_direcao_comp_antiga_aplica_os_componentes(j, tmp_path):  # noqa: F811
    m, n, _ = _modelo(j, tmp_path)
    j.abrir_carga_clique("no", "F")
    j.pcc.definir("valor", 5.0)                               # sobra de outra carga: não pode entrar
    j.cc_definir_selecao([n[1]])
    j.pcc.definir("direcao", "comp")
    assert j.pcc.valores()["modo"] == "comp"
    for k, v in zip(("fx", "fy", "fz"), (3.0, 0.0, -2.0)):
        j.pcc.definir(k, v)
    assert j.cc_aplicar()
    F = sum(np.asarray(c[1], float) for c in m.padroes["F"].nos)
    assert F[:3] == pytest.approx([3000.0, 0.0, -2000.0])


def test_direcao_de_eixo_volta_o_modo_para_eixo(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("no", "F")
    j.pcc.definir("modo", "comp")
    j.pcc.definir("direcao", "Gravity")
    assert j.pcc.valores()["modo"] == "eixo"
    j.cc_definir_selecao([n[1]])
    j.pcc.definir("valor", 7.0)
    assert j.cc_aplicar()
    assert sum(np.asarray(c[1], float) for c in m.padroes["F"].nos)[2] == pytest.approx(-7000.0)


@pytest.mark.parametrize("modo", ["comp", "eixo"])
def test_carga_toda_zero_e_recusada_com_mensagem(j, tmp_path, modo):  # noqa: F811
    m, n, _ = _modelo(j, tmp_path)
    erros = []
    j.cc_erro_hook = erros.append
    j.abrir_carga_clique("no", "F")
    j.cc_definir_selecao([n[1]])
    j.pcc.definir("modo", modo)
    for k in ("valor", "fx", "fy", "fz", "mx", "my", "mz"):
        j.pcc.definir(k, 0.0)
    assert not j.cc_aplicar()
    assert erros and "zero" in erros[0].lower()
    assert "F" not in m.padroes or not m.padroes["F"].nos
    j.cc_erro_hook = None
    j.cc_fechar()
