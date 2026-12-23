"""Painel Barra selecionada (pedido de 23/dez: "cliquei na barra selecionada da direita mas não mostrou os
carregamentos, momento e tudo mais"): sem análise da combinação escolhida em cima (ex.: só a verificação, vista
Razão (norma)), a tabela mostra os esforços da combinação que governa a razão da barra."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402
from testes.test_projeto import S2K  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_esforcos_da_combinacao_que_governa(app, tmp_path):
    from interface.app import Janela
    from interface.janela.rodada_barra import rodada_da_barra
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_motor.setCurrentIndex(1)
    j.cb_combo.setCurrentText("C1")
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.cb_vista.setCurrentText("Razão (norma)")
    j.cb_combo.addItem("SEM_RODADA")
    j.cb_combo.setCurrentText("SEM_RODADA")          # a combinação de cima sem análise (só verificada / envoltória)
    assert j.rodada() is None
    j.selecionar(1)
    rod, _ = rodada_da_barra(j, 1)
    assert rod is not None and j.tb_est.rowCount() >= 2
    assert "Esforços:" in j.lb_barra.text()
    j.close()


def test_sem_analise_nada_quebra(app, tmp_path):
    from interface.app import Janela
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.selecionar(1)
    assert j.tb_est.rowCount() == 0 and "Esforços:" not in j.lb_barra.text()
    j.close()
