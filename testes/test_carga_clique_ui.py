"""Painel de cargas (antes "Carga por clique") — interface (pedido de 17/dez): botão da aba 4 abre o painel no padrão
das ferramentas; clique nos nós/barras da vista (pelo mesmo caminho do mouse de verdade) põe/tira; Ctrl + arrastar = janela de seleção;
prévia com setas e valor antes de aplicar; ✓ aplica e fecha, Recarregar aplica e continua, Ctrl+Z desfaz; Esc/Enter;
textos do painel sem corte."""
import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFontMetrics, QKeyEvent, QTextDocument
from PySide6.QtWidgets import QApplication, QLabel

from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401


class _Evento:
    """Imita o objeto do VTK nos observadores de mouse (posição, Ctrl, comando)."""

    def __init__(self, x, y, ctrl=False):
        self.pos, self.ctrl, self.abortou = (int(x), int(y)), ctrl, False

    def GetEventPosition(self):
        return self.pos

    def GetControlKey(self):
        return int(self.ctrl)

    def GetCommand(self, _tag):
        ev = self

        class _C:
            def SetAbortFlag(self, _):
                ev.abortou = True
        return _C()


def _modelo(j, tmp_path):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    j._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", m))
    j.camera("xz")
    j.desenhar()
    return j.proj.sap, n, fs


def _clicar(j, x, y, ctrl=False, x2=None, y2=None):
    e = _Evento(x, y, ctrl)
    j._clique_tela(e, None)
    if x2 is not None:
        j._mouse_moveu(_Evento(x2, y2, ctrl), None)
    j._soltou(_Evento(x if x2 is None else x2, y if y2 is None else y2, ctrl), None)
    return e


def _meio(j, m, f):
    t = j._cc_tela()
    b = m.barras[f]
    return (t[b["i"]] + t[b["j"]]) / 2


def test_forca_no_no_por_clique_com_previa_e_desfazer(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    assert "Cargas" in j._acoes_cm and "Conferir entradas" in j._acoes_cm
    j._acoes_cm["Cargas"].trigger()                          # corpo do botão Cargas ▾ = Força no nó
    assert j.cc_ativo() and j.pilha.currentWidget() is j.area_cc and j.pcc.lb_titulo.text() == "Cargas e fixações"
    assert j.cc_tipo == "no"
    j.pcc.definir("padrao", "SC")
    j.pcc.definir("valor", 5.0)
    setas = []
    orig = j._setas
    j._setas = lambda pl, c, v, cor, cab: (setas.append((len(c), cor)), orig(pl, c, v, cor, cab))[1]
    x, y = j._cc_tela()[n[1]]
    ev = _clicar(j, x, y)
    assert not ev.abortou                                    # clique simples não trava o giro da vista
    assert j.cc_sel == [n[1]] and "1 nó(s)" in j.pcc.lb_sel.text()
    assert (1, "#2e7d32") in setas                           # prévia em verde, antes de aplicar
    assert not m.padroes.get("SC")                           # ainda nada gravado
    _clicar(j, x, y)                                         # clicar de novo tira
    assert j.cc_sel == []
    _clicar(j, x, y)
    j.pcc.ok.emit()                                          # ✓
    assert not j.cc_ativo() and j.pilha.currentIndex() == 0
    assert [list(F) for _, F in m.padroes["SC"].nos] == [[0, 0, -5000.0, 0, 0, 0]]
    assert j.cb_combo.currentText() == "SC" and j.cb_vista.currentText() == "Cargas"
    j.desfazer()
    assert not j.proj.sap.padroes.get("SC") or not j.proj.sap.padroes["SC"].nos


def test_janela_ctrl_arrastar_distribuida_recarregar_e_tipos(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("dist")
    assert "valor_fim" in j.pcc.campos and not j.pcc.campos["valor_fim"].isEnabled()
    t = j._cc_tela()
    xs, ys = [p[0] for p in t.values()], [p[1] for p in t.values()]
    assert j.cc_apertou(0, 0, True) and not j.cc_apertou(0, 0, False)   # Ctrl: a vista não gira
    j._cc_ini = None
    _clicar(j, min(xs) - 20, min(ys) - 20, True, max(xs) + 20, max(ys) + 20)
    assert sorted(j.cc_sel) == sorted(fs)                    # Ctrl + arrastar: as três barras
    j.pcc.definir("padrao", "VENTO")
    j.pcc.definir("direcao", "X")
    j.pcc.definir("valor", 1.5)
    j.pcc.recarregar.emit()                                  # aplica e continua
    assert j.cc_ativo() and j.cc_sel == [] and len(m.padroes["VENTO"].barras) == 3
    assert j.pcc.campos["padrao"].findText("VENTO") >= 0     # padrão novo entra na lista
    # concentrada a 1/4 do vão, na barra de cima
    j.cb_cc_tipo.setCurrentIndex(j.cb_cc_tipo.findData("ponto"))
    assert "dist" in j.pcc.campos and "valor_fim" not in j.pcc.campos
    j.pcc.definir("medida", "rel")
    j.pcc.definir("dist", 0.25)
    j.pcc.definir("valor", 2.0)
    j.pcc.definir("direcao", "Gravity")
    _clicar(j, *_meio(j, m, fs[1]))
    assert j.cc_sel == [fs[1]]
    j.cc_aplicar(True)
    (c,) = m.padroes["VENTO"].pontos
    assert c.barra == fs[1] and c.dist == pytest.approx(1000.0) and c.P == pytest.approx(2000.0)
    j.cb_vista.setCurrentText("Cargas")
    j.desenhar()                                             # a concentrada aparece na vista de cargas sem erro
    # apoio personalizado nos pés: troca de alvo limpa a seleção (barras → nós)
    j.cb_cc_tipo.setCurrentIndex(j.cb_cc_tipo.findData("apoio"))
    assert j.cc_sel == [] and not j.pcc.campos["gdl"].isEnabled()
    j.pcc.definir("apoio", "Personalizado")
    assert j.pcc.campos["gdl"].isEnabled()
    j.pcc.definir("gdl", "U1 U2 U3 R1")
    for k in (0, 3):
        _clicar(j, *j._cc_tela()[n[k]])
    j.desenhar()                                             # prévia do símbolo do apoio
    j.cc_aplicar(False)
    assert m.restricoes[n[0]] == m.restricoes[n[3]] == (True, True, True, True, False, False)


def test_erros_nao_deixam_marco_e_teclas(j, tmp_path):  # noqa: F811
    m, n, fs = _modelo(j, tmp_path)
    j.abrir_carga_clique("no")
    msgs = []
    j.cc_erro_hook = msgs.append
    hist = len(j.esb.historico)
    assert not j.cc_aplicar(False) and "Nada selecionado" in msgs[-1]
    j.cc_definir_selecao([n[1]])
    j.pcc.definir("valor", 0.0)
    assert "valor zero" in j.pcc.lb_sel.text()               # aviso já no painel, antes de aplicar
    assert not j.cc_aplicar(False) and "zero" in msgs[-1]
    assert len(j.esb.historico) == hist and j.cc_ativo()     # erro: nada para desfazer, painel continua
    j.pcc.definir("valor", 3.0)
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.ControlModifier))   # Ctrl+Enter = Recarregar
    assert j.cc_ativo() and len(m.padroes[j.cc_parametros()["padrao"]].nos) == 1
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert not j.cc_ativo()
    j.abrir_carga_clique("no")
    j.abrir_pm("link")                                       # abrir o PropertyManager fecha o painel de cargas
    assert not j.cc_ativo() and j.pm_ativo
    j.fechar_pm()


def test_textos_do_painel_sem_corte(j, tmp_path):  # noqa: F811
    _modelo(j, tmp_path)
    j.show()
    vistos = 0
    for tipo in ("no", "momento", "dist", "ponto", "apoio"):
        j.abrir_carga_clique(tipo)
        j._docks["Estudo"].resize(280, 800)
        j.area_cc.resize(260, 800)
        j.pcc.resize(250, 900)
        QApplication.processEvents()
        for w in j.pcc.findChildren(QLabel):
            if w.text() and w.isVisible() and w.wordWrap():
                vistos += 1
                fm = QFontMetrics(w.font())
                doc = QTextDocument()
                doc.setHtml(w.text())                        # rich text: mede o texto visível, sem as marcas
                txt = doc.toPlainText()
                assert fm.boundingRect(0, 0, w.width(), 10000, 0x1000, txt).height() <= w.height() + 2, (tipo, txt)
        cb = j.cb_cc_tipo
        assert cb.view().minimumWidth() >= max(cb.fontMetrics().horizontalAdvance(cb.itemText(k))
                                               for k in range(cb.count()))
    assert vistos >= 15                                      # ajuda, seleção e rótulos dos campos de cada tipo
    j.cc_fechar()
