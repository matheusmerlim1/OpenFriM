"""Erros 17 (2): test_tempo_solidos_modelo::test_troca_de_combinacao_na_janela_nao_refaz falhava às vezes no lote
grande (atores "perfil_" vazios) e passava sozinho. Causa: o .ini de configurações dos testes vale para a sessão toda
e "Estrutura: perfis/linhas" é gravado nele (vista/perfis); test_contrav_ui e test_filtro_resultado terminam com
linhas, e a janela aberta depois disso desenhava só as linhas. Agora testes/conftest.py esquece vista/perfis e
vista/perfis_res depois de cada teste (como o estilo dos gráficos). Os dois testes abaixo rodam nesta ordem."""
import pytest


def _janela():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    return Janela(fora_da_tela=True)


def test_1_teste_que_termina_com_linhas():
    j = _janela()
    j.ck_perfis.setChecked(False)
    j.ck_perfis_res.setChecked(False)
    assert j.cfg.value("vista/perfis") == "0" and j.cfg.value("vista/perfis_res") == "0"


def test_2_a_janela_seguinte_abre_com_os_perfis(tmp_path):
    from nucleo.projeto import Projeto
    from testes.modelos_grandes import andaime_grande
    j = _janela()
    assert j.ck_perfis.isChecked() and j.ck_perfis_res.isChecked()
    j._carregar(Projeto(tmp_path / "m.$2k", tmp_path / "t", andaime_grande(2, 1, 2, n_combos=2)))
    j.desenhar()
    assert any(k.startswith("perfil_") for k in j.vista.actors)
