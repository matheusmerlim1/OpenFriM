"""Esboço na tela (como o SOLIDWORKS): plano, linha por clique e digitada, retângulo, encaixes, cota inteligente,
apagar, ✗ descarta, Membro estrutural dá perfil às linhas, painel direito some no esboço."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def janela(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)                # sem tela a vista nasce com 0 × 0 px
    yield j
    j.modificado = False
    j.close()


def test_portico_por_cliques_e_membro(janela):
    j = janela
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)")
    assert e.ativo and not j._docks["Modelo"].isVisibleTo(j)
    assert not j.ac_direita.isChecked()                                      # painel direito escondido no esboço
    assert j.pilha.currentWidget() is e.area_pe and j.canto.modo == "esboco"
    cam = j.vista.camera
    assert np.allclose(np.cross(np.subtract(cam.position, cam.focal_point), [0, -1, 0]), 0, atol=1e-6)  # normal a XZ
    e.pe.sp_grade.setValue(500)
    for p in [(0, 0, 0), (40, 0, 3020), (6000, 0, 2900), (5980, 0, 0)]:      # grade 500 + H/V automática
        e.clique(*_tela(j, p))
    ls = j.proj.sap.esboco["linhas"]
    assert len(ls) == 3
    assert np.allclose(ls[0]["b"], [0, 0, 3000]) and np.allclose(ls[1]["b"], [6000, 0, 3000])
    assert np.allclose(ls[2]["b"], [6000, 0, 0])
    e.fim_cadeia()
    # ponto digitado: travessa a meia altura por comprimento/ângulo a partir de (0, 1500)
    e.pe.sp_u0.setValue(0)
    e.pe.sp_v0.setValue(1500)
    e.pe.rb_polar.setChecked(True)
    e.pe.sp_comp.setValue(6000)
    e.pe.sp_ang.setValue(0)
    e.inserir_digitado()                                                     # início = (u0, v0) do painel
    ls = j.proj.sap.esboco["linhas"]

    def tem(a, b):
        return any((np.allclose(ln["a"], a) and np.allclose(ln["b"], b)) or
                   (np.allclose(ln["a"], b) and np.allclose(ln["b"], a)) for ln in j.proj.sap.esboco["linhas"])
    assert tem([0, 0, 1500], [6000, 0, 1500])
    # ligação: a travessa começa e termina no meio dos pilares → os pilares foram divididos ali
    assert tem([0, 0, 0], [0, 0, 1500]) and tem([0, 0, 1500], [0, 0, 3000])
    assert tem([6000, 0, 3000], [6000, 0, 1500]) and tem([6000, 0, 1500], [6000, 0, 0]) and len(ls) == 6
    # montante saindo do meio da viga (encaixe "meio"), ponta livre na grade
    e.fim_cadeia()
    e.usar("linha")
    e.clique(*_tela(j, (3000, 0, 3000)))
    e.clique(*_tela(j, (3004, 0, 2010)))
    ls = j.proj.sap.esboco["linhas"]
    k = next(i for i, ln in enumerate(ls) if np.allclose(ln["a"], [3000, 0, 3000]) and ln["b"][0] == 3000)
    assert np.allclose(ls[k]["b"], [3000, 0, 2000]) and tem([0, 0, 3000], [3000, 0, 3000])   # viga dividida
    # cota inteligente: montante passa a 800 mm
    assert e.cotar(k, 800.0)
    assert np.allclose(ls[k]["b"], [3000, 0, 2200])
    # selecionar + Esc tira a seleção + apagar
    e.fim_cadeia()
    e.usar("selecionar")
    e.clique(*_tela(j, (3000, 0, 2600)))
    assert e.sel == [k]
    e.limpar_selecao()
    assert e.sel == []
    e.clique(*_tela(j, (3000, 0, 2600)))
    assert e.apagar_selecionadas() == 1 and len(j.proj.sap.esboco["linhas"]) == 7
    e.sair(True)
    assert not e.ativo and j.ac_direita.isChecked() and j.canto.modo is None
    assert len(j.proj.sap.esboco["linhas"]) == 7 and not j.proj.sap.barras
    # Membro estrutural: pilares e viga W250 (clique na vista), travessa W150
    e.abrir_membro("W250X32.7")
    assert j.pilha.currentWidget() is e.area_pmb
    assert (e.pmb.cb_norma.currentText(), e.pmb.cb_tipo.currentText()) == ("AISC", "W")   # grupos do SOLIDWORKS
    for p in [(0, 0, 700), (0, 0, 2300), (1500, 0, 3000), (4500, 0, 3000), (6000, 0, 700), (6000, 0, 2300)]:
        j._clique_tela(type("C", (), {"GetEventPosition": lambda s, q=_tela(j, p): q})(), None)
    assert len(e.sel) == 6
    r = e.aplicar_membro()
    assert len(r["novas"]) == 6 and not e.membro
    e.abrir_membro("W150X22.5")
    e._membro_sel([k for k, ln in enumerate(j.proj.sap.esboco["linhas"]) if not ln["perfil"]])
    e.aplicar_membro()
    m = j.proj.sap
    assert len(m.barras) == 7
    assert sorted({b["secao"] for b in m.barras.values()}) == ["W150X22.5", "W250X32.7"]
    # trocar o perfil de meia viga depois
    viga = next(k for k, ln in enumerate(m.esboco["linhas"]) if ln["a"][2] == 3000 == ln["b"][2])
    e.abrir_membro("W310X38.7")
    e._membro_sel([viga])
    assert len(e.aplicar_membro()["trocadas"]) == 1


def test_retangulo_plano_novo_e_cancelar(janela):
    j = janela
    e = j.esb
    e.entrar()
    p = e.novo_plano(S.plano_deslocado(S.plano_base("XY"), 3000, "Topo"))
    assert e.plano.nome == "Topo" and e.pe.cb_plano.currentText() == "Topo"
    e.usar("retangulo")
    e.pe.rb_delta.setChecked(True)
    e.pe.sp_u0.setValue(0)
    e.pe.sp_v0.setValue(0)
    e.pe.sp_du.setValue(6000)
    e.pe.sp_dv.setValue(4000)
    e.inserir_digitado()
    ls = j.proj.sap.esboco["linhas"]
    assert len(ls) == 4 and all(abs(p.distancia(ln["a"])) < 1e-9 for ln in ls)
    assert all(ln["a"][2] == 3000 for ln in ls)
    e.sair(False)                                                            # ✗: descarta linhas e plano
    assert not j.proj.sap.esboco["linhas"] and not j.proj.sap.esboco["planos"]


def test_painel_direito_botao(janela):
    j = janela
    j.ac_direita.setChecked(False)
    assert all(not j._docks[n].isVisibleTo(j) for n in ("Modelo", "Barra selecionada"))
    j.ac_direita.setChecked(True)
    assert j._docks["Modelo"].isVisibleTo(j)


def test_painel_modelo_pode_ficar_estreito(app):
    """Regressão (08/dez): a aba Combinações travava o painel da direita em ~700 px."""
    from interface.editor import EditorModelo
    assert EditorModelo().minimumSizeHint().width() < 300


def test_painel_esboco_nao_invade_mensagens(janela):
    """Regressão (08/dez, exe na tela): o painel do esboço era mais alto que o dock e invadia o de Mensagens."""
    j = janela
    assert j.pilha.minimumSizeHint().height() < 300
    j.esb.entrar()
    assert not j._docks["Mensagens"].isVisibleTo(j)
    j.esb.sair(True)
    assert j._docks["Mensagens"].isVisibleTo(j)


def test_paineis_cabem_no_dock_estreito():
    """Regressão (08/dez, exe na tela): o painel do esboço era mais largo que o dock (cortava ✓ ✗ e botões).
    Medido num processo com a plataforma do Windows e o estilo do programa (fora da tela as fontes mudam)."""
    import subprocess
    import sys
    from pathlib import Path
    if sys.platform != "win32":
        pytest.skip("medida com as fontes do Windows")
    cod = ("from PySide6.QtWidgets import QApplication; a = QApplication([]);"
           "from interface.app import aplicar_estilo; aplicar_estilo(a);"
           "from interface.esboco_ui import PainelEsboco, PainelMembro;"
           "p = PainelEsboco(); p.g_prop.show(); p.prop.mostrar_relacoes(['horizontal', 'vertical', 'fixa']);"
           "p.multi.show(); p.multi.carregar(['Ponto (L12 início)', 'Linha3'], [], 'sub', ['coincidente'], False);"
           "print(PainelEsboco().minimumSizeHint().width(), PainelMembro().minimumSizeHint().width(),"
           " p.minimumSizeHint().width(), flush=True)")
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    r = subprocess.run([sys.executable, "-c", cod], capture_output=True, text=True, env=env,
                       cwd=Path(__file__).resolve().parents[1], timeout=120)
    # flush=True: sem ele a saída às vezes se perdia no fechamento do Qt e o teste falhava ao acaso (09/dez)
    assert len(r.stdout.split()) >= 3, (r.returncode, r.stdout, r.stderr[-800:])
    w1, w2, w3 = map(int, r.stdout.split()[-3:])
    # w3: com "Propriedades" aberto (regressão 09/dez: os campos ±1e7 mm alargavam o painel e cortavam o texto)
    assert w1 <= 330 and w2 <= 330 and w3 <= 330, (w1, w2, w3)


def test_selecionar_barras_do_modelo_no_esboco(janela):
    """Pedido (08/dez, caso de validação aberto do SAP): no esboço, Selecionar tem de pegar as barras que já existiam (viram
    linhas com o perfil). Apagar a linha apaga as barras; ✗ desfaz tudo."""
    from nucleo import modelador as M
    j = janela
    m = j.proj.sap
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (6000, 0, 3000), (6000, 0, 0))]
    for a, b in zip(n[:-1], n[1:]):
        M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    M.definir_apoio(m, n[3], M.APOIOS["Engaste"])
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)", ferramenta="selecionar")
    assert len(m.esboco["linhas"]) == 3 and all(ln["perfil"] == "W250X32.7" for ln in m.esboco["linhas"])
    e.clique(*_tela(j, (3000, 0, 3000)))                              # clique na viga
    assert len(e.sel) == 1 and m.esboco["linhas"][e.sel[0]]["a"][2] == 3000
    assert e.apagar_selecionadas() == 1
    assert len(m.barras) == 2 and len(m.esboco["linhas"]) == 2
    e.sair(False)                                                      # ✗: a viga volta
    assert len(m.barras) == 3 and len(m.esboco["linhas"]) == 3
    e.entrar(plano="Plano XZ (Y = 0)", ferramenta="selecionar")        # não duplica as linhas
    assert len(m.esboco["linhas"]) == 3
    e.clique(*_tela(j, (0, 0, 1500)))
    e.abrir_membro("W310X38.7")                                        # seleção vai para o Membro estrutural
    assert len(e.sel) == 1 and len(e.aplicar_membro()["trocadas"]) == 1


def test_arrastar_ponto_e_esc_na_vista(janela):
    """Pedido (08/dez): clicar num ponto e arrastar (linhas ligadas e nó do modelo vão junto); Esc com o foco na
    vista 3D tira a seleção (antes o VTK engolia a tecla)."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    from nucleo import modelador as M
    j = janela
    m = j.proj.sap
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W250X32.7")
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)")
    e.pe.sp_grade.setValue(500)
    e.clique(*_tela(j, (0, 0, 3000)))                                  # viga saindo do topo do pilar
    e.clique(*_tela(j, (4000, 0, 3000)))
    e.fim_cadeia()
    e.usar("selecionar")
    e.clique(*_tela(j, (0, 0, 3000)))                                  # aperta no ponto do topo…
    assert e.arrasto is not None
    e.mover(*_tela(j, (0, 0, 3400)))                                   # …arrasta…
    novo = e.soltar(*_tela(j, (0, 0, 3400)))                           # …e solta (grade 500 → Z 3500)
    assert np.allclose(novo, [0, 0, 3500])
    assert np.allclose(m.juntas[b], [0, 0, 3500])                       # o nó do pilar foi junto
    ls = m.esboco["linhas"]
    assert sum(np.allclose(ln[k], [0, 0, 3500]) for ln in ls for k in "ab") == 2   # pilar e viga ligados
    # a viga foi desenhada horizontal → relação Horizontal automática: a outra ponta subiu junto
    assert any(r["tipo"] == "horizontal" for r in m.esboco["relacoes"])
    assert any(np.allclose(ln[k], [4000, 0, 3500]) for ln in ls for k in "ab")
    # clique numa ponta sem arrastar = seleciona o PONTO (como no SOLIDWORKS); no meio da linha = a linha
    e.clique(*_tela(j, (4000, 0, 3500)))
    e.soltar(*_tela(j, (4000, 0, 3500)))
    assert len(e.sel_ext) == 1 and e.sel_ext[0].endswith(".b") and e.sel == []
    e.clique(*_tela(j, (2000, 0, 3500)))
    assert len(e.sel) == 1
    QApplication.sendEvent(j.vista.interactor, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert e.sel == [] and e.sel_ext == []
    e.sair(False)                                                      # ✗ devolve o nó
    assert np.allclose(m.juntas[b], [0, 0, 3000])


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
    assert np.linalg.norm(j.proj.sap.esboco["linhas"][0]["b"] - j.proj.sap.esboco["linhas"][0]["a"]) != pytest.approx(3000)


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
