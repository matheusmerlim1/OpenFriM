"""Verificar modelo — interface (pedido de 22/dez): botão grande entre o Motor e o Rodar (aba 6) com balão animado;
abre a lista do Conferir entradas com a verificação completa; modelo certo → "Modelo pronto para rodar"; clique na
linha destaca na vista; o Rodar com erro pergunta "Rodar assim mesmo?" (só com tela; testes/offscreen não param);
textos sem corte no tema claro e no escuro."""
from PySide6.QtGui import QFontMetrics, QPalette
from PySide6.QtWidgets import QFrame, QLabel, QMessageBox

from interface.janela import verificar_modelo as JV
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_interface_solidworks import app, j  # noqa: F401

ABA = "6 Análise e ajustes"


def _carregar(j, tmp_path, apoio="Engaste"):
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    for k in (0, 3):
        M.definir_apoio(m, n[k], M.APOIOS[apoio])
    m.padroes["SC"] = M.Padrao("SC")
    M.carga_distribuida(m, "SC", fs[1], "Gravity", 2.0)
    M.definir_combinacao(m, "C1", [("SC", 1.0)])
    j._carregar(Projeto(tmp_path / "v.$2k", tmp_path / "t", m))
    return m, n, fs


def _nomes(j):
    h = j.cm.paginas[ABA].h
    ws = [h.itemAt(i).widget() for i in range(h.count()) if h.itemAt(i).widget() is not None]
    out = []
    for w in ws:
        if hasattr(w, "defaultAction") and w.defaultAction():
            out.append(w.defaultAction().text())
        elif isinstance(w, QFrame):
            out.append("|")
        else:
            lb = w.findChild(QLabel)
            out.append(lb.text() if lb else "?")
    return out


def test_botao_entre_motor_e_rodar_com_balao(j):  # noqa: F811
    from interface import dica_animada as DA
    from interface.dica_roteiro import tem_demo
    n = [x for x in _nomes(j) if x != "|"]
    k = n.index("Verificar modelo")
    assert n[k - 1] == "Motor" and n[k + 1] == "Analisar"
    bt = j.cm.paginas[ABA].botoes["Verificar modelo"]
    assert DA.chave_de(bt) == "verificar_modelo" and tem_demo("verificar_modelo")
    assert "fixação" in bt.toolTip() and not bt.icon().isNull()


def test_modelo_ok_mostra_pronto(j, tmp_path):  # noqa: F811
    _carregar(j, tmp_path)
    j.cm.paginas[ABA].botoes["Verificar modelo"].click()
    d = j.dlg_verificar
    assert d.isVisible() and d.itens == [] and d.tab.rowCount() == 0
    assert "Modelo pronto para rodar" in d.lb.text() and d.windowTitle() == "Verificar modelo"
    assert "Modelo pronto para rodar" in j.txt_log.toPlainText()
    d.close()


def test_erro_lista_destaca_e_rodar_pergunta(j, tmp_path, monkeypatch):  # noqa: F811
    m, n, fs = _carregar(j, tmp_path, "Rótula (fixo)")                    # pés alinhados: mecanismo
    d = JV.abrir_verificar(j)
    lin = next(k for k, x in enumerate(d.itens) if "giro em torno de X" in x["texto"])
    assert d.tab.item(lin, 0).text() == "Erro" and "Corrija antes de rodar" in d.lb.text()
    d.tab.setCurrentCell(lin, 2)
    assert j.destaque[0] == "conferir" and set(j.destaque[2]) == set(fs)
    # offscreen (testes): o Rodar não pergunta e segue, só com o log
    assert j._pode_rodar() and "mecanismo" in j.txt_log.toPlainText()
    # com tela: pergunta; "Não" abre a lista e não roda; "Sim" roda
    j.perguntar_ao_rodar = True
    perguntas = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: perguntas.append(a[2]) or QMessageBox.No)
    assert not j._pode_rodar() and "Analisar assim mesmo?" in perguntas[0] and j.dlg_verificar.isVisible()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    assert j._pode_rodar()
    # corrigido: nem pergunta
    for k in (0, 3):
        M.definir_apoio(m, n[k], M.APOIOS["Engaste"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: (_ for _ in ()).throw(AssertionError("perguntou")))
    assert j._pode_rodar()
    del j.perguntar_ao_rodar
    d.bt_de_novo.click()
    assert d.itens == [] and "pronto" in d.lb.text()
    d.close()


def test_textos_sem_corte_claro_e_escuro(j, tmp_path, app):  # noqa: F811
    _carregar(j, tmp_path, "Rótula (fixo)")
    antes = app.palette()
    try:
        for fundo in ("#ffffff", "#202124"):
            pal = QPalette(antes)
            pal.setColor(QPalette.Window, fundo)
            pal.setColor(QPalette.Base, fundo)
            app.setPalette(pal)
            d = JV.abrir_verificar(j)
            app.processEvents()
            d.tab.resizeRowsToContents()
            fm = QFontMetrics(d.tab.font())
            col = d.tab.columnWidth(2)
            for r in range(d.tab.rowCount()):
                txt = d.tab.item(r, 2).text()
                linhas = fm.boundingRect(0, 0, col - 8, 10000, 0x1000, txt).height()   # Qt.TextWordWrap
                assert d.tab.rowHeight(r) >= linhas, txt
            assert d.lb.wordWrap()
            bt = j.cm.paginas[ABA].botoes["Verificar modelo"]
            assert bt.sizeHint().width() >= QFontMetrics(bt.font()).horizontalAdvance("Verificar")
            d.close()
    finally:
        app.setPalette(antes)
