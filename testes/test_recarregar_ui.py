"""Recarregar (Ctrl+B) nos PropertyManagers das ferramentas (pedido de 17/dez: "em todas as funções adicione o ícone
de recarregar quando alguma alteração é feita"): botão de setas à esquerda do ✓ — apagado ao abrir, aceso depois de
uma alteração, o clique aplica e o painel continua aberto editando a mesma feature; recarregar de novo não duplica;
✓ depois só fecha (um passo no Ctrl+Z); ✗ depois volta o modelo ao que era antes do painel abrir. Ferramentas de
andaime/tubo e de soldagem; Membro, Chapa, Plano e Esboço: test_recarregar_paineis_ui.py."""
import inspect
import os

import numpy as np

from interface.esboco.recarregar import RecarregarMixin
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import pega_viga as PV
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401
from testes.test_pega_viga_ui import _escolher, _viga
from testes.test_soldagem_ui import _portico

PRINTS = os.environ.get("OPENFRIM_PRINTS", "")


def _trelicas(j):
    return S.esboco_do_modelo(j.proj.sap)["trelicas"]


def test_icone_proprio(app):  # noqa: F811
    from interface.icones import icone
    img = icone("recarregar").pixmap(32, 32).toImage()
    assert not img.isNull()
    assert all(img != icone(n).pixmap(32, 32).toImage() for n in ("ok", "cancelar", "desfazer"))
    assert np.count_nonzero([img.pixelColor(x, y).alpha() for x in range(32) for y in range(32)]) > 60


def test_metodos_do_mixin_repassam_a_vez():
    """O Recarregar fica na frente da MRO: todo método que existe também em outro mixin chama super()."""
    from interface.esboco.controle import ControleEsboco
    outros = set().union(*(vars(c) for c in ControleEsboco.__mro__[2:]))
    for nome, f in vars(RecarregarMixin).items():
        if inspect.isfunction(f) and nome in outros:
            assert "super()" in inspect.getsource(f), nome


def test_pega_viga_acende_recarrega_e_continua_editando(j, monkeypatch):
    f = _viga(j)
    e = j.esb
    j.ac_pegaviga.trigger()
    bt = e.pfs.bt_recarregar
    assert bt.isVisibleTo(e.pfs) and not bt.isEnabled() and not e.recarregar_aceso()       # apagado ao abrir
    assert "Ctrl+B" in bt.toolTip()
    _cliques(j, monkeypatch, [], [f])
    assert e.clique_trelica(0, 0)
    assert bt.isEnabled() and e.recarregar_aceso()                                   # clique na viga: acende
    n_hist = len(e.historico)
    bt.click()
    (t,) = _trelicas(j)
    assert t["tipo"] == PV.TIPO and e.ferr_solda == PV.TIPO and e._fs["editar"] == t["nome"]   # continua aberto
    assert not bt.isEnabled() and "editar" in e.pfs.lb_titulo.text()
    m = j.proj.sap
    assert sum(LT.eh_ligacao(m, g) for g in t["barras"]) and m.links                  # abraçadeiras e grampos reais
    n_barras = len(m.barras)
    e.pfs.definir("pv_n", 2)
    assert bt.isEnabled()
    assert e.recarregar()
    (t,) = _trelicas(j)                                                             # o mesmo, refeito (sem duplicar)
    assert t["pv_n"] == 2 and len(m.barras) < n_barras and not bt.isEnabled()
    assert e.recarregar() and len(_trelicas(j)) == 1                                  # de novo sem mudar: idem
    j.canto._ok()                                                                   # ✓ só fecha
    assert e.ferr_solda is None and len(_trelicas(j)) == 1 and _trelicas(j)[0]["pv_n"] == 2
    assert len(e.historico) == n_hist + 1                                           # um passo só no Ctrl+Z
    j.desfazer()
    m = j.proj.sap
    assert not _trelicas(j) and not m.links and len(m.barras) == 1


def test_x_depois_de_recarregar_volta_ao_que_era(j, monkeypatch):
    f = _viga(j)
    m = j.proj.sap
    antes = (len(m.barras), len(m.juntas), len(j.esb.historico))
    _escolher(j, monkeypatch, f)
    assert j.esb.recarregar()
    j.esb.pfs.definir("pv_n", 2)
    assert j.esb.recarregar()
    j.esb.pfs.definir("pv_n", 4)                                                    # mudou de novo, sem recarregar
    j.canto._x()
    m = j.proj.sap
    assert j.esb.ferr_solda is None and not _trelicas(j) and not m.links
    assert (len(m.barras), len(m.juntas), len(j.esb.historico)) == antes


def test_ok_com_mudanca_depois_de_recarregar_aplica_sem_duplicar(j, monkeypatch):
    f = _viga(j)
    _escolher(j, monkeypatch, f)
    j.ac_recarregar.trigger()                                                       # Ctrl+B
    assert len(_trelicas(j)) == 1 and j.esb.ferr_solda == PV.TIPO
    j.esb.pfs.definir("pv_n", 2)
    j.esb.aplicar_solda()                                                           # ✓ (Enter) com alteração nova
    (t,) = _trelicas(j)
    assert t["pv_n"] == 2 and j.esb.ferr_solda is None
    assert j.ac_recarregar.shortcut().toString() == "Ctrl+B"


def test_esc_depois_de_recarregar_desfaz(j, monkeypatch):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    f = _viga(j)
    _escolher(j, monkeypatch, f)
    assert j.esb.recarregar() and _trelicas(j)
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert j.esb.ferr_solda is None and not _trelicas(j) and len(j.proj.sap.barras) == 1


def test_andaime_base_de_linhas_recarregar_e_cancelar_tira_tudo(j, monkeypatch):
    e = S.esboco_do_modelo(j.proj.sap)
    RET = [(0, 0, 0), (3000, 0, 0), (3000, 1000, 0), (0, 1000, 0)]
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [2])
    assert j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("altura", 2000.0)
    assert j.esb.recarregar()
    (t,) = _trelicas(j)
    n = len(t["barras"])
    j.esb.pfs.definir("altura", 4000.0)
    assert j.esb.recarregar() and len(_trelicas(j)) == 1 and len(_trelicas(j)[0]["barras"]) > n
    j.esb.pfs.cancelar.emit()                                                       # ✗ do painel
    assert not _trelicas(j) and not j.proj.sap.barras and len(S.esboco_do_modelo(j.proj.sap)["linhas"]) == 4


def test_cabo_recarregar_de_novo_so_troca_o_diametro(j, monkeypatch):
    m, _, (f1, f2), _ = _portico(j)
    j.ac_cabo.trigger()
    _cliques(j, monkeypatch, [], [f1])
    assert j.esb.clique_trelica(0, 0) and j.esb.recarregar()
    sec = m.barras[f1]["secao"]
    j.esb.pfs.definir("diametro", 30.0)
    assert j.esb.recarregar() and m.barras[f1]["secao"] != sec and len(m.barras) == 2
    j.canto._ok()
    assert j.esb.ferr_solda is None and len(m.barras) == 2


def test_tampa_recarregar_edita_a_mesma_e_ok_nao_duplica(j, monkeypatch):
    m, _, (f1, f2), _ = _portico(j)
    e = S.esboco_do_modelo(m)
    j.ac_tampa.trigger()
    monkeypatch.setattr(j.esb, "_tela", lambda p: np.asarray(p, float)[[0, 2]])
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: f2)
    assert not j.esb.recarregar_aceso()
    j.esb.clique_solda(2000, 1900)
    assert j.esb.recarregar_aceso() and j.esb.recarregar()
    (t,) = e["acessorios"]
    assert j.esb._fs["editando"] == t["nome"] and "editar" in j.esb.pfs.lb_titulo.text()
    j.esb.pfs.definir("espessura", 12.0)
    assert j.esb.recarregar()
    j.canto._ok()
    (t,) = e["acessorios"]
    assert t["espessura"] == 12.0 and j.esb.ferr_solda is None


def test_aparar_sem_botao_e_canto_com_icone(j):
    j.ac_aparar.trigger()
    assert not j.esb.pfs.bt_recarregar.isVisibleTo(j.esb.pfs) and not j.esb.pode_recarregar()
    assert "rb" not in j.canto._centros() and not j.esb.recarregar()
    j.esb.fechar_solda()
    j.ac_pegaviga.trigger()
    assert j.esb.pfs.bt_recarregar.isVisibleTo(j.esb.pfs) and "rb" in j.canto._centros()


def test_canto_da_vista_acende_e_recarrega(j, monkeypatch):
    f = _viga(j)
    j.ac_pegaviga.trigger()
    c = j.canto
    j.desenhar()
    assert "canto_rb" in j.vista.renderer.actors
    assert c._atores["rb"].GetProperty().GetOpacity() == c.APAGADO and "nada mudou" in c.dicas()["rb"]
    monkeypatch.setattr(c, "icone_em", lambda x, y, tam: "rb")
    assert c.clicar(0, 0) and not _trelicas(j)                                      # apagado: o clique não aplica
    _cliques(j, monkeypatch, [], [f])
    assert j.esb.clique_trelica(0, 0)
    assert c._atores["rb"].GetProperty().GetOpacity() == c.OPACO and "Ctrl+B" in c.dicas()["rb"]
    assert c.clicar(0, 0) and len(_trelicas(j)) == 1 and j.esb.ferr_solda == PV.TIPO
    assert c._atores["rb"].GetProperty().GetOpacity() == c.APAGADO
    j.esb.cancelar_pm()
    assert not _trelicas(j)


def test_cabecalho_sem_texto_cortado_nos_dois_temas(j, monkeypatch):
    """Título "Pega viga — editar …" e os três botões cabem no cabeçalho, apagado e aceso, tema claro e escuro; o
    tema do usuário (QSettings) volta ao que era."""
    from PySide6.QtWidgets import QApplication
    antes = j.tema
    j.resize(1366, 768)
    j.show()
    f = _viga(j)
    pasta = PRINTS or os.environ.get("OPENFRIM_PRINTS_RECARREGAR", "")
    try:
        for tema in ("claro", "escuro"):
            j.definir_tema(tema)
            _escolher(j, monkeypatch, f)
            for fase in ("aceso", "editando"):
                QApplication.processEvents()
                pfs = j.esb.pfs
                lb, bt = pfs.lb_titulo, pfs.bt_recarregar
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
                assert bt.isVisible() and bt.width() >= 20 and bt.geometry().right() < pfs.width()
                assert bt.isEnabled() == (fase == "aceso")
                if pasta:
                    j.desenhar()
                    QApplication.processEvents()
                    pfs.grab().save(os.path.join(pasta, f"pega_viga_{fase}_{tema}.png"))
                    j.grab().save(os.path.join(pasta, f"janela_{fase}_{tema}.png"))
                if fase == "aceso":
                    assert j.esb.recarregar()
            j.esb.cancelar_pm()
    finally:
        j.definir_tema(antes)                                                       # volta ao tema do usuário


def test_ctrl_z_com_o_painel_aberto_e_depois_x_nao_apaga_o_desfazer(j, monkeypatch):
    f = _viga(j)
    j.marco()                                                                       # um passo antigo no Ctrl+Z
    n = len(j.esb.historico)
    _escolher(j, monkeypatch, f)
    assert j.esb.recarregar() and len(j.esb.historico) == n + 1
    j.desfazer()                                                                    # volta o Recarregar
    assert not _trelicas(j)
    j.esb.cancelar_pm()
    assert len(j.esb.historico) == n and not _trelicas(j) and len(j.proj.sap.barras) == 1
