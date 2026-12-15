"""Botão direito em "Forças nos nós — N" (ou no padrão) → editar as cargas aplicadas (pedido de 15/dez)."""
import pytest

from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401


def _modelo(j, tmp_path):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    a, b, c = (M.adicionar_no(m, x, 0, 0) for x in (0, 1000, 2000))
    M.adicionar_barra(m, a, b, "T48")
    M.adicionar_barra(m, b, c, "T48")
    m.padroes["CARGA"] = M.Padrao("CARGA", 0.0)
    M.carga_nodal(m, "CARGA", b, (0, 0, -5000.0, 0, 0, 0))
    M.carga_nodal(m, "CARGA", c, (1000.0, 0, -2000.0, 0, 0, 3e6))
    j._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", m))
    return m, b, c


def test_dialogo_converte_unidades_e_multiplica(app):  # noqa: F811
    from interface.janela.editar_cargas_nos import DialogoCargasNos
    d = DialogoCargasNos(None, "CARGA", [(2, (0, 0, -5000.0, 0, 0, 0)), (3, (1000.0, 0, 0, 0, 0, 3e6))])
    assert d.tab.item(0, 3).text() == "-5" and d.tab.item(1, 6).text() == "3"        # kN e kN·m
    d.multiplicar(2.0)
    d.tab.item(1, 1).setText("0")
    d.tab.item(1, 6).setText("0")                                                    # zerou tudo: sai
    (v,) = d.valores()
    assert v[0] == 2 and list(v[1]) == [0.0, 0.0, -10000.0, 0.0, 0.0, 0.0]


def test_duplo_clique_e_botao_direito_editam_com_desfazer(j, tmp_path):  # noqa: F811
    m, b, c = _modelo(j, tmp_path)

    def dobra(dlg):
        dlg.multiplicar(2.0)
        return True
    j.dialogo_cargas_hook = dobra
    j._arvore_editar(("grupo_nodal", "CARGA"))                  # duplo clique em "Forças nos nós — 2"
    nos = dict(j.proj.sap.padroes["CARGA"].nos)
    assert nos[b][2] == pytest.approx(-10000) and nos[c][5] == pytest.approx(6e6)
    j.dialogo_cargas_hook = lambda dlg: (dlg.tab.item(0, 3).setText("-1"), True)[1]
    j._arvore_acao("editar_nodais", "CARGA")                    # botão direito → Editar cargas nos nós…
    assert dict(j.proj.sap.padroes["CARGA"].nos)[b][2] == pytest.approx(-1000)
    j.dialogo_cargas_hook = lambda dlg: False                   # Cancelar: nada muda
    j._arvore_acao("editar_nodais", "CARGA")
    assert dict(j.proj.sap.padroes["CARGA"].nos)[b][2] == pytest.approx(-1000)
    j.desfazer()
    assert dict(j.proj.sap.padroes["CARGA"].nos)[b][2] == pytest.approx(-10000)


def test_carga_editada_ainda_roda_a_analise(j, tmp_path):  # noqa: F811
    """Erro de 16/dez: depois de editar as cargas nos nós, rodar dava "TypeError: can't multiply sequence by non-int
    of type 'float'" (a carga era gravada como tupla e a montagem multiplica pelo fator da combinação)."""
    import numpy as np
    from nucleo.sap.mastan import montar_mastan
    m, b, c = _modelo(j, tmp_path)
    j.dialogo_cargas_hook = lambda dlg: (dlg.multiplicar(1.5), True)[1]
    j._arvore_editar(("grupo_nodal", "CARGA"))
    assert all(isinstance(F, np.ndarray) for _, F in m.padroes["CARGA"].nos)
    m.combos["C1"] = {"casos": [("CARGA", 1.4)], "tipo": "Linear Add"} if not m.combos else m.combos[next(iter(m.combos))]
    m.padroes["CARGA"].nos.append((b, (0.0, 0.0, -1.0, 0.0, 0.0, 0.0)))   # lista antiga num arquivo já salvo
    mod, _ = montar_mastan(m, "CARGA")                                    # não quebra mais
    assert mod is not None
