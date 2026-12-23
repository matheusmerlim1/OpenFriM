"""Painéis da esquerda se ajustam à largura (pedido de 23/dez: "quando eu comprimo ela parte do texto é escondido; ele
tem que se ajustar até um tamanho mínimo, depois só escondendo a barra"): a 270 px nada passa da borda e nenhum texto
fica cortado (quebra de linha ou abreviado com a dica); a doca não fica mais estreita; larga, fica como antes."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QWidget  # noqa: E402

from nucleo import esboco as S, esboco_geo as G  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)

BOTOES = ("Membro estrutural", "Fixação", "Cargas", "Treliça", "Contraventamento", "Guarda-corpo", "Pilar de concreto",
          "Tubo de andaime", "Sapata", "Torre", "Andaime", "Mão francesa")


def _modelo(j):
    m = j.proj.sap
    pl = S.plano_base("XZ")
    for a, b in (((0, 0), (0, 3000)), ((0, 3000), (4000, 3000))):
        G.linha(m, pl, a, b)
    j._modelo_mudou()
    return m


def _largura(j, L):
    d = j._docks["Estudo"]
    j.resizeDocks([d], [L], Qt.Horizontal)
    for _ in range(6):
        QApplication.processEvents()
    return d


def _problemas(pag) -> list:
    vp = pag.viewport() if hasattr(pag, "viewport") else pag
    out = []
    for w in vp.findChildren(QWidget):
        if not w.isVisibleTo(vp) or w.width() <= 0:
            continue
        if w.mapTo(vp, QPoint(w.width(), 0)).x() > vp.width() + 1:
            out.append(("passa da borda", type(w).__name__, getattr(w, "text", lambda: "")(),
                        w.mapTo(vp, QPoint(w.width(), 0)).x(), vp.width(), w.minimumWidth()))
        if isinstance(w, (QLabel, QAbstractButton)) and w.text() and "<" not in w.text():
            if isinstance(w, QLabel) and w.wordWrap():
                continue
            larg = max(w.fontMetrics().horizontalAdvance(t) for t in w.text().split("\n"))
            extra = 22 if isinstance(w, (QtWidgets.QCheckBox, QtWidgets.QRadioButton)) else 0
            if larg + extra > w.width() + 2 and not w.toolTip():
                out.append(("texto cortado", type(w).__name__, w.text()))
    return out


def _abrir(j, nome) -> bool:
    if j.esb.membro:
        j.esb.fechar_membro()
    if j.pm_ativo:
        j.fechar_pm()
    if getattr(j.esb, "ferr_solda", None):
        j.esb.cancelar_solda() if hasattr(j.esb, "cancelar_solda") else None
    a = j._acoes_cm.get(nome)
    if a is None:
        return False
    a.trigger()
    QApplication.processEvents()
    return j.pilha.currentIndex() != 0


def test_paineis_a_270_px_sem_texto_cortado(j):
    j.resize(1400, 900)
    j.show()
    _modelo(j)
    vistos = []
    for nome in BOTOES:
        if not _abrir(j, nome):
            continue
        d = _largura(j, 270)
        assert d.width() <= 300, nome
        pag = j.pilha.currentWidget()
        assert not _problemas(pag), (nome, _problemas(pag)[:5])
        vistos.append(nome)
    assert {"Membro estrutural", "Fixação", "Cargas", "Pilar de concreto", "Tubo de andaime"} <= set(vistos), vistos


def test_doca_nao_fica_mais_estreita_que_o_minimo(j):
    from interface.ajuste_largura import LARGURA_MIN
    j.resize(1400, 900)
    j.show()
    _modelo(j)
    j.esb.abrir_membro()
    d = _largura(j, 120)
    assert d.width() >= LARGURA_MIN and d.minimumWidth() == LARGURA_MIN
    j.esb.fechar_membro()


def test_largo_fica_como_antes(j):
    """A 420 px os botões e caixas mostram o texto inteiro (nada abreviado)."""
    j.resize(1600, 900)
    j.show()
    _modelo(j)
    j.esb.abrir_membro()
    _largura(j, 420)
    pm = j.esb.pmb
    assert pm.bt_editar.text() == "Editar…" and pm.bt_material.text() == "Material…"
    assert pm.findChild(QtWidgets.QGroupBox).title() == "Tipo de membro"
    _largura(j, 270)
    _largura(j, 460)
    assert pm.bt_editar.text() == "Editar…"                                   # volta ao texto inteiro
    j.esb.fechar_membro()


def test_marcar_quebra_e_volta():
    from PySide6.QtWidgets import QCheckBox, QVBoxLayout
    from interface.ajuste_largura import adaptar
    w = QWidget()
    v = QVBoxLayout(w)
    ck = QCheckBox("Aplicar carga de área (no padrão escolhido acima)")
    v.addWidget(ck)
    adaptar(w)
    w.resize(160, 80)
    w.show()
    QApplication.processEvents()
    assert "\n" in ck.text() and ck.text().replace("\n", " ") == "Aplicar carga de área (no padrão escolhido acima)"
    w.resize(600, 80)
    QApplication.processEvents()
    assert ck.text() == "Aplicar carga de área (no padrão escolhido acima)"
    ck.setText("Outro texto")                                                  # o programa troca: vale o novo
    w.resize(600, 81)
    QApplication.processEvents()
    assert ck.text() == "Outro texto"
    w.close()
