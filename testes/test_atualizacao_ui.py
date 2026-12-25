"""Diálogo de atualização: log com todas as alterações, Atualizar / Agora não / Ignorar."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from nucleo import atualizacao as A  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _res():
    return A.Resultado("000aaaa", "222bbbb", [A.Alteracao("222bbbb", "Segunda", "det", "2026-12-10", "M"),
                                              A.Alteracao("111aaaa", "Primeira", "", "2026-12-09", "M")])


def test_dialogo_mostra_o_log_e_atualiza_no_clone(app):
    from interface.atualizacao_ui import DialogoAtualizacao
    d = DialogoAtualizacao(None, _res(), clone=True)
    txt = d.log.toPlainText()
    assert "Segunda" in txt and "Primeira" in txt and txt.index("Segunda") < txt.index("Primeira")
    assert "2 alteração" in d.lb.text()
    d.atualizar(aplicar=lambda: (True, "Fast-forward"))
    assert d.atualizou and not d.bt_reiniciar.isHidden() and "Fast-forward" in d.log.toPlainText()
    d.close()


def test_falha_no_pull_deixa_tentar_de_novo(app):
    from interface.atualizacao_ui import DialogoAtualizacao
    d = DialogoAtualizacao(None, _res(), clone=True)
    d.atualizar(aplicar=lambda: (False, "conflito"))
    assert not d.atualizou and d.bt_atualizar.isEnabled() and "não foi aplicada" in d.log.toPlainText()
    d.close()


def test_versao_ignorada_nao_aparece_no_automatico_mas_aparece_no_manual(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from interface.atualizacao_ui import mostrar_resultado

    class Cfg(dict):
        def value(self, k, d=None):
            return self.get(k, d)

        def setValue(self, k, v):
            self[k] = v
    cfg = Cfg({"atualizacao/ignorar": "222bbbb"})
    assert mostrar_resultado(None, _res(), cfg, manual=False, exec_=False) is None
    assert mostrar_resultado(None, _res(), cfg, manual=True, exec_=False) is not None
    avisos = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: avisos.append(a[2]))
    assert mostrar_resultado(None, A.Resultado("x", "x"), cfg, manual=True) is None
    assert "mais recente" in avisos[0]


def test_janela_procura_em_segundo_plano_e_abre_o_dialogo(app, tmp_path, monkeypatch):
    from interface import atualizacao_ui as U
    from interface.app import Janela
    vistos = []
    monkeypatch.setattr(U, "mostrar_resultado", lambda pai, res, cfg, manual: vistos.append((res, manual)))
    j = Janela(fora_da_tela=True)
    j.procurar_atualizacao(manual=True, procurar=_res)
    import time
    for _ in range(100):
        QtWidgets.QApplication.processEvents()
        if vistos:
            break
        time.sleep(0.02)
    assert vistos and vistos[0][0].ha_nova and vistos[0][1] is True
    ajuda = next(a.menu() for a in j.menuBar().actions() if a.text() == "Aj&uda")      # Ajuda no fim (UX A13)
    assert any(a.text() == "Procurar atualizações…" for a in ajuda.actions())
    j.modificado = False
    j.close()
