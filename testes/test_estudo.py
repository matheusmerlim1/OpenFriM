"""Estudo no estilo do SOLIDWORKS Simulation, usado como o usuário usaria: Fixação e Cargas ▾ (painel de cargas, 18/dez),
seleção clicando na vista 3D, ✓ (OK), árvore do estudo (editar, excluir, mostrar padrões) e análise."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class _Clique:
    def __init__(self, x, y):
        self.xy = (int(round(x)), int(round(y)))

    def GetEventPosition(self):
        return self.xy

    def GetControlKey(self):
        return 0

    def GetCommand(self, _tag):
        class _C:
            def SetAbortFlag(self, _):
                pass
        return _C()


def _clicar(j, p):
    """Clique do mouse (apertar e soltar) na vista 3D sobre o ponto p (mundo)."""
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    ev = _Clique(*ren.GetDisplayPoint()[:2])
    j._clique_tela(ev, None)
    j._soltou(ev, None)


def _portico(j, tmp_path):
    j._carregar(Projeto.novo(tmp_path))
    ed = j.editor
    for p1, p2 in [((0, 0, 0), (0, 0, 3000)), ((6000, 0, 0), (6000, 0, 3000)), ((0, 0, 3000), (6000, 0, 3000))]:
        for e, v in zip(ed.e_p1 + ed.e_p2, list(p1) + list(p2)):
            e.setText(str(v))
        ed.cb_secao_nova.setCurrentText("W250X32.7")
        ed._nova_barra()
    j.vista.ren_win.SetSize(900, 600)                 # sem tela a vista nasce com 0 × 0 px
    j.camera("xz")
    j.vista.render()
    return j.proj.sap


def test_estudo_como_no_simulation(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    m = _portico(j, tmp_path)
    no = {tuple(np.round(p).astype(int)): k for k, p in m.juntas.items()}

    # 1) Fixação: engaste nas duas bases, escolhidas clicando nos nós
    j._acoes_cm["Fixação"].trigger()
    assert j.cc_ativo() and j.cc_tipo == "apoio" and not j.pm_ativo
    _clicar(j, (0, 0, 0))
    _clicar(j, (6000, 0, 0))
    _clicar(j, (6000, 0, 3000))                       # clicou errado…
    _clicar(j, (6000, 0, 3000))                       # …clicar de novo tira da seleção
    assert j.cc_sel == [no[(0, 0, 0)], no[(6000, 0, 0)]]
    j.pcc.definir("apoio", "Engaste")
    assert j.cc_aplicar() and not j.cc_ativo()
    assert m.restricoes[no[(0, 0, 0)]] == (True,) * 6

    # 2) Força nos nós, padrão NOVO digitado, valor TOTAL repartido pelos dois nós do topo
    j.ac_cargas_menu["no"].trigger()
    j.pcc.definir("padrao", "LIVE")
    _clicar(j, (0, 0, 3000))
    _clicar(j, (6000, 0, 3000))
    j.pcc.definir("reparte", "total")
    j.pcc.definir("direcao", "Gravity")
    j.pcc.definir("valor", 10)
    assert j.cc_aplicar()
    assert [F[2] for _, F in m.padroes["LIVE"].nos] == [-5000, -5000]

    # 3) Carga distribuída na viga (clique no meio da barra), padrão DEAD, 2 kN/m para baixo
    j.abrir_carga_clique("dist", "DEAD")
    assert j.cc_tipo == "dist"
    assert j.cb_vista.currentText() == "Cargas" and j.cb_combo.currentText() == "DEAD"   # mostra o padrão escolhido
    j.pcc.definir("padrao", "LIVE")
    assert j.cb_combo.currentText() == "LIVE"
    j.pcc.definir("padrao", "DEAD")
    j.pcc.definir("reparte", "item")
    _clicar(j, (3000, 0, 3000))
    viga = j.cc_sel[0]
    assert m.barras[viga]["i"] == no[(0, 0, 3000)] and m.barras[viga]["j"] == no[(6000, 0, 3000)]
    j.pcc.definir("valor", 2)
    assert j.cc_aplicar()

    # 4) Árvore do estudo mostra tudo; editar a distribuída pela árvore (PropertyManager vem preenchido)
    arv = j.arvore
    assert arv.item_de(("fixacao", no[(0, 0, 0)])) is not None
    assert arv.item_de(("nodal", "LIVE", 1)) is not None
    it = arv.item_de(("dist", "DEAD", 0))
    assert "2 kN/m" in it.text(0)
    arv.itemDoubleClicked.emit(it, 0)
    assert j.cc_ativo() and j.cc_editando == ("dist", "DEAD", 0) and j.pcc.valores()["valor"] == 2
    assert j.cc_sel == [viga] and "editar" in j.pcc.lb_titulo.text() and not j.cb_cc_tipo.isEnabled()
    j.pcc.definir("valor", 3)
    assert j.cc_aplicar()
    assert len(m.padroes["DEAD"].barras) == 1 and m.padroes["DEAD"].barras[0].trechos[0][2] == 3

    # 5) Vista com todas as cargas (cada padrão com sua cor) e esconder um padrão pela caixa da árvore
    j.cb_vista.setCurrentText("Cargas (todas)")
    assert set(arv.padroes_visiveis()) == {"DEAD", "LIVE"}
    arv.item_de(("padrao", "LIVE")).setCheckState(0, __import__("PySide6.QtCore").QtCore.Qt.Unchecked)
    assert arv.padroes_visiveis() == ["DEAD"]
    png = j.salvar_figura(str(tmp_path / "cargas.png"), legenda="Cargas")
    assert os.path.getsize(png) > 10_000

    # 6) Combinação e análise: soma das reações = cargas aplicadas + peso próprio
    j.editor.e_comb.setText("C1")
    [b for b in j.editor.forms["Combinações"].findChildren(QtWidgets.QPushButton)            # painel da esquerda
     if b.text() == "Todos os padrões × 1"][0].click()
    rod = j.proj.rodar("C1", "1a", "interno")
    F3 = sum(r["F3"] for r in j.proj.reacoes(rod))
    s = m.secoes["W250X32.7"]
    peso = s["Area"] * (3000 + 3000 + 6000) * m.materiais[s["Material"]]["gama"] / 1e3
    assert F3 == pytest.approx(10 + 3 * 6 + peso, rel=1e-3)

    # 7) Excluir pela árvore
    j._arvore_excluir(("nodal", "LIVE", 0))
    assert len(m.padroes["LIVE"].nos) == 1 and arv.item_de(("nodal", "LIVE", 1)) is None
    j.modificado = False
    j.close()


def test_pm_sem_selecao_avisa(app, tmp_path, monkeypatch):
    from interface.app import Janela
    avisos = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    j = Janela(fora_da_tela=True)
    _portico(j, tmp_path)
    j.abrir_carga_clique("no", "DEAD")
    j.pcc.definir("valor", 1)
    assert not j.cc_aplicar() and j.cc_ativo() and "Nada selecionado" in avisos[0]
    j.cc_fechar()
    j.modificado = False
    j.close()


def test_padroes_de_carga_legiveis_no_tema_escuro(app, tmp_path):
    """Regressão (08/dez): o nome do padrão de carga era forçado em preto — ilegível no tema escuro. O texto usa a
    cor do tema; a cor da carga fica só no quadradinho."""
    from PySide6.QtCore import Qt
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    m = _portico(j, tmp_path)
    assert m.padroes
    j._modelo_mudou()
    itens = [it for it in j.arvore._todos() if (it.data(0, Qt.UserRole) or ("",))[0] == "padrao"]
    assert itens
    for it in itens:
        assert it.data(0, Qt.ForegroundRole) is None
        assert not it.icon(0).isNull()


def test_aplicar_e_continuar_varias_cargas_no_mesmo_painel(app, tmp_path):
    """Pedido de 16/dez: ⟳ ao lado do ✓ ✗ aplica a carga e deixa o painel aberto (sem seleção) para a próxima; a vista
    mostra as cargas do padrão. Ctrl+Enter faz o mesmo. 18/dez: é o Recarregar do painel de cargas."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    m = _portico(j, tmp_path)
    no = {tuple(map(float, c)): k for k, c in m.juntas.items()}
    j.abrir_carga_clique("no", "DEAD")
    assert j.pcc.bt_recarregar.isVisibleTo(j.pcc)
    _clicar(j, (0, 0, 3000))
    j.pcc.definir("direcao", "Gravity")
    j.pcc.definir("valor", 10)
    j.pcc.bt_recarregar.click()
    assert j.cc_ativo() and j.cc_sel == [] and len(m.padroes["DEAD"].nos) == 1
    assert j.cb_vista.currentText() == "Cargas"
    _clicar(j, (6000, 0, 3000))
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.ControlModifier))
    assert j.cc_ativo() and len(m.padroes["DEAD"].nos) == 2
    _clicar(j, (0, 0, 3000))
    assert j.cc_aplicar() and not j.cc_ativo() and len(m.padroes["DEAD"].nos) == 3
    j.abrir_pm("link")
    assert j.pm.bt_aplicar.isVisibleTo(j.pm)                              # o Link continua com o ⟳
    j.abrir_pm("material")
    assert not j.pm.bt_aplicar.isVisibleTo(j.pm)                          # só onde se aplica várias vezes
    j.fechar_pm()
    j.modificado = False
    j.close()


def test_seta_de_recolher_a_direita_tambem_na_carga_da_norma(app, tmp_path):
    """Pedido de 16/dez: a seta de recolher fica no canto direito do título e a caixa Carga segundo a norma (que se
    liga pela marca do título) também recolhe, sem mudar a marca."""
    from interface import recolher as RC
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    _portico(j, tmp_path)
    j.abrir_carga_clique("no", "DEAD")
    g = j.cc_norma
    s = RC.seta(g)
    assert s is not None and g.title() == "Carga segundo a norma"        # título sem ▾ na frente
    marcada = g.isChecked()
    g.resize(300, 200)
    assert s.x() > g.width() / 2                                          # canto direito
    s.click()
    assert RC.recolhida(g) and g.isChecked() == marcada
    assert not any(w.isVisibleTo(g) for w in g.findChildren(QtWidgets.QComboBox))
    s.click()
    assert not RC.recolhida(g)
    j.cc_fechar()
    j.modificado = False
    j.close()


def test_duplo_clique_no_padrao_abre_a_forca(app, tmp_path):
    """Pedido de 16/dez: duplo clique no padrão (ex.: DEAD) na árvore abre o painel de cargas (Força no nó) já nesse
    padrão, com a vista mostrando as cargas dele."""
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    _portico(j, tmp_path)
    j.arvore.carregar(j.proj.sap)
    it = j.arvore.item_de(("padrao", "DEAD"))
    j.arvore.itemDoubleClicked.emit(it, 0)
    assert j.cc_ativo() and j.cc_tipo == "no" and j.pcc.valores()["padrao"] == "DEAD"
    assert j.cb_vista.currentText() == "Cargas"
    j.cc_fechar()
    j.modificado = False
    j.close()



def test_carga_segundo_norma_mostra_o_nome_inteiro(tmp_path):
    """16/dez ("sempre verifique se o texto está sendo cortado"): o combo estreito cortava o nome da carga;
    o nome inteiro vai na explicação logo abaixo, na dica e na lista aberta."""
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    _portico(j, tmp_path)
    j.abrir_carga_clique("no", "DEAD")
    cb = j.cc_norma.cb_carga
    assert cb.count()
    for k in range(cb.count()):
        cb.setCurrentIndex(k)
        titulo = cb.itemText(k).split(" — ", 1)[1]
        assert titulo in j.cc_norma.lb_expl.text() and cb.toolTip() == cb.itemText(k)
    fm = cb.fontMetrics()
    assert cb.view().minimumWidth() >= max(fm.horizontalAdvance(cb.itemText(k)) for k in range(cb.count()))
    j.modificado = False
    j.close()
