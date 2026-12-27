"""Esboço na tela (continuação de test_esboco_ui — dividido na rodada 55 de organização, 382 linhas): atalhos do
SOLIDWORKS (vistas, setas, F, Z, Ctrl+Z/Y), linha à mão com cota e ângulo, Tab troca o plano do esboço 3D. Os testes
são os mesmos, movidos sem mudança; janela e _tela vêm de test_esboco_ui."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from testes.test_esboco_ui import _tela, app, janela  # noqa: E402,F401


def _tecla(j, k, mod=None):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    QApplication.sendEvent(j.vista.interactor, QKeyEvent(QEvent.KeyPress, k, mod or Qt.NoModifier))
    # sendEvent deixa Ctrl/Shift "apertados" no estado global do Qt (o teste seguinte selecionava com Shift);
    # o QTest passa pela fila do sistema e zera os modificadores
    QTest.keyRelease(j.vista.interactor, k)


def test_atalhos_solidworks_vistas_e_desfazer(janela):
    """Pedido (08/dez): atalhos usuais do SOLIDWORKS — vistas Ctrl+1…8, setas giram, F enquadra, Z zoom, duplo
    clique termina a linha, Ctrl+Z / Ctrl+Y desfazem e refazem."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from nucleo import modelador as M
    j = janela
    m = j.proj.sap
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000), "W250X32.7")
    cam = j.vista.camera

    def olhando():
        d = np.subtract(cam.focal_point, cam.position)
        return d / np.linalg.norm(d)
    _tecla(j, Qt.Key_5, Qt.ControlModifier)                            # Ctrl+5 superior: olha para -Z
    assert np.allclose(olhando(), [0, 0, -1], atol=1e-6)
    _tecla(j, Qt.Key_1, Qt.ControlModifier)                            # Ctrl+1 frontal: olha para +Y
    assert np.allclose(olhando(), [0, 1, 0], atol=1e-6)
    _tecla(j, Qt.Key_Right, Qt.ShiftModifier)                          # Shift+→ gira 90°
    assert abs(olhando()[1]) < 1e-6
    _tecla(j, Qt.Key_7, Qt.ControlModifier)
    assert not cam.parallel_projection                                 # isométrica em perspectiva
    esc = cam.parallel_scale if cam.parallel_projection else cam.view_angle
    _tecla(j, Qt.Key_F)
    _tecla(j, Qt.Key_Z, Qt.ShiftModifier)                              # aproxima
    assert cam.view_angle < esc
    # esboço: duplo clique termina a linha; Ctrl+Z / Ctrl+Y
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)")
    n0 = len(m.esboco["linhas"])
    e.clique(*_tela(j, (0, 0, 3000)))
    e.clique(*_tela(j, (4000, 0, 3000)))
    QApplication.sendEvent(j.vista.interactor, QMouseEvent(QEvent.MouseButtonDblClick, QPointF(10, 10),
                                                           QPointF(10, 10), Qt.LeftButton, Qt.LeftButton,
                                                           Qt.NoModifier))
    assert e.ini is None and len(m.esboco["linhas"]) == n0 + 1
    assert e.desfazer() and len(m.esboco["linhas"]) == n0
    assert e.refazer_() and len(m.esboco["linhas"]) == n0 + 1
    e.usar("selecionar")
    e.clique(*_tela(j, (0, 0, 1500)))                                  # o pilar (barra do modelo)
    e.apagar_selecionadas()
    assert not m.barras
    e.desfazer()
    assert len(m.barras) == 1                                          # Ctrl+Z devolve a barra
    e.sair(True)
    d = j.mostrar_atalhos()
    assert d.findChild(QtWidgets.QTableWidget).rowCount() > 20
    d.close()


def test_linha_a_mao_depois_cota_e_angulo(janela, monkeypatch):
    """Pedido (09/dez): criar a linha à mão e depois pôr a dimensão/ângulo (como no SOLIDWORKS), sem digitar
    coordenadas: duplo clique na linha (Selecionar) abre a cota com comprimento e ângulo."""
    from interface import esboco_ui as U
    j = janela
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)")
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (2980, 0, 1420)))                 # "mais ou menos" — o encaixe vai para a grade
    e.fim_cadeia()
    ls = j.proj.sap.esboco["linhas"]
    assert len(ls) == 1
    # o diálogo de verdade, com os valores trocados pelo usuário
    d = U.DialogoCota(j, j.proj.sap, e.plano, 0, [])
    assert d.sp_L.value() == pytest.approx(float(np.linalg.norm(ls[0]["b"] - ls[0]["a"])), abs=0.05)
    d.sp_L.setValue(3000)
    d.sp_ang.setValue(30)                                # mexer no ângulo marca "Ângulo"
    assert d.valores() == {"comprimento": 3000, "angulo": 30, "ref": None}
    monkeypatch.setattr(U.DialogoCota, "exec", lambda self: U.QDialog.Accepted)
    monkeypatch.setattr(U.DialogoCota, "valores", lambda self: {"comprimento": 3000, "angulo": 30, "ref": None})
    e.usar("selecionar")
    meio = (ls[0]["a"] + ls[0]["b"]) / 2
    assert e.duplo_clique(*_tela(j, meio))
    a2, b2 = e.plano.para_2d(ls[0]["a"]), e.plano.para_2d(ls[0]["b"])
    assert np.linalg.norm(b2 - a2) == pytest.approx(3000)
    assert np.degrees(np.arctan2(*(b2 - a2)[::-1])) == pytest.approx(30)
    e.desfazer()                                         # Ctrl+Z volta a linha desenhada à mão
    assert np.linalg.norm(j.proj.sap.esboco["linhas"][0]["b"]
                          - j.proj.sap.esboco["linhas"][0]["a"]) != pytest.approx(3000)


def test_esboco_3d_tab_troca_o_plano_seguido(janela):
    """Pedido (09/dez): como no SOLIDWORKS — esboço num dos 3 planos principais OU esboço 3D, em que Tab troca o
    plano de coordenadas que o cursor segue (XY → XZ → YZ) ou nenhum (livre: só pontos existentes)."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    j = janela
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    assert e.modo3d and e.pe.cb_plano.currentText() == S.ESBOCO_3D and "XY" in e.pe.lb_ajuda.text()
    e.pe.sp_grade.setValue(500)
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (1000, 0, 0)))                     # no plano XY
    j.eventFilter(j.vista.interactor, QKeyEvent(QEvent.KeyPress, Qt.Key_Tab, Qt.NoModifier))   # Tab de verdade
    assert e.base3d == "XZ" and e.plano.distancia((0, 0, 0)) == pytest.approx(0)
    e.clique(*_tela(j, (1000, 0, 2000)))                  # sobe no plano XZ que passa pelo último ponto
    e.tab_3d()
    assert e.base3d == "YZ" and e.plano.distancia((1000, 0, 0)) == pytest.approx(0)   # YZ por X = 1000
    e.clique(*_tela(j, (1000, 1500, 2000)))               # anda em Y no plano YZ
    e.tab_3d()
    assert e.base3d == "livre" and "LIVRE" in e.pe.lb_ajuda.text()
    assert e.ponto(5, 5) is None                          # livre: longe de tudo não cria ponto
    e.clique(*_tela(j, (0, 0, 0)))                        # gruda na ponta inicial (fora de qualquer plano ativo)
    ls = j.proj.sap.esboco["linhas"]
    pts = [(tuple(np.round(ln["a"])), tuple(np.round(ln["b"]))) for ln in ls]
    assert pts == [((0, 0, 0), (1000, 0, 0)), ((1000, 0, 0), (1000, 0, 2000)), ((1000, 0, 2000), (1000, 1500, 2000)),
                   ((1000, 1500, 2000), (0, 0, 0))]
    e.tab_3d()
    assert e.base3d == "XY"                               # volta ao começo
    e.desfazer()
    assert len(j.proj.sap.esboco["linhas"]) == 3
    e.pe.cb_plano.setCurrentIndex(0)                      # de volta a um plano principal: sai do 3D
    assert not e.modo3d
