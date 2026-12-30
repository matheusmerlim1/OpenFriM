"""Tempo r66: abrir outro modelo solta o anterior — no galpão de 2 122 barras (1ª e 2ª ordem de 72 combinações,
verificação, relatório, detalhamento) ~2 GB ficavam presos até fechar o programa: o painel de resultados guardava o
Projeto na chave das tabelas; e os caches do núcleo (estrutura fatorada da 1ª ordem, flambagem do KL global)
seguiam com o modelo anterior (~260 MB). Aqui o fluxo pela janela num pórtico e um weakref do Projeto anterior."""
import gc
import os
import weakref

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402
from testes.test_projeto import S2K  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _fluxo(j, arq, trab):
    j._carregar(Projeto.abrir(arq, trab))
    j.cb_motor.setCurrentIndex(1)
    j.cb_combo.setCurrentText("C1")
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.res_painel.atualizar(j.proj, j.rodada(), -1, j.aisc, "C1", forcar=True)
    for v in ("Deformada", "Esforço M3", "Razão (norma)"):
        j.mostrar_resultado(v)
    QtWidgets.QApplication.processEvents()


def test_abrir_outro_solta_o_anterior(app, tmp_path):
    from interface.app import Janela
    from interface.detalhe import aba as A
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    try:
        _fluxo(j, arq, tmp_path / "trab")
        assert j.res_painel._ult is not None                 # o painel guardava o Projeto
        j.cm.mostrar(A.TITULO)
        A.exportar_pdf(j, str(tmp_path / "d.pdf"), pedir_senha=lambda: None)
        j.cm.mostrar("7 Resultados")
        velho = weakref.ref(j.proj)
        from nucleo import flambagem_memoria as FM, solver_lote as SL
        assert len(SL._cache)                                # a 1ª ordem do interno guardou a estrutura fatorada
        j._carregar(Projeto.abrir(arq, tmp_path / "trab2"))
        QtWidgets.QApplication.processEvents()
        gc.collect()
        assert velho() is None, [type(r).__name__ for r in gc.get_referrers(velho())]
        assert j.res_painel._ult is None and j.res_painel._chave is None
        assert not len(SL._cache) and FM.estado()["itens"] == 0    # caches do modelo anterior soltos
    finally:
        j.modificado = False
        j.close()


def test_devolver_memoria(app, monkeypatch):
    import sys
    from interface.janela import soltar_modelo as S
    chamado = []
    monkeypatch.setattr(S.gc, "collect", lambda: chamado.append(1))
    r = S.devolver()
    assert chamado and r == (sys.platform == "win32" or sys.platform.startswith("linux"))


def test_devolver_agendado_so_com_modelo_anterior(app, tmp_path, monkeypatch):
    from interface.app import Janela
    from interface.janela import soltar_modelo as S
    n = []
    monkeypatch.setattr(S, "devolver", lambda: n.append(1))
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.novo(tmp_path))
        QtWidgets.QApplication.processEvents()
        assert n == [1]                                      # havia o modelo inicial da janela
        j.proj = None
        S.soltar(j)
        QtWidgets.QApplication.processEvents()
        assert n == [1]
    finally:
        j.modificado = False
        j.close()
