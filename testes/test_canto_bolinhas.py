"""Tratamento de canto como o Trim do SOLIDWORKS (16/dez): bolinha em cada encontro de perfis, clique na bolinha abre
o popup (ordem de corte, meia-esquadria / topo 1 / topo 2, unir corpos, folga), a prévia mostra os perfis aparados,
✓ grava no canto, salvar/abrir mantém e o canto vira item da árvore (duplo clique / botão direito reabre)."""
import numpy as np
import pytest
from PySide6.QtGui import QFontMetrics

from nucleo import cantos as K
from nucleo import esboco as S
from nucleo import modelador as MD
from testes.test_chapas import app, j  # noqa: F401


def _quadro(m):
    """Quadro em U: pilar, viga, pilar (2 cantos em L) + uma emenda reta no meio da viga (não é canto)."""
    from nucleo.edicao.secoes import secao_para
    sec = secao_para(m, "W200X26.6", "A36")
    p = [(0, 0, 0), (0, 0, 1000), (500, 0, 1000), (1000, 0, 1000), (1000, 0, 0)]
    n = [MD.adicionar_no(m, *q) for q in p]
    fs = [MD.adicionar_barra(m, n[k], n[k + 1], sec) for k in range(4)]
    return n, fs


def test_bolinhas_so_nos_cantos_e_juntar_so_na_esquadria():
    m = MD.novo_modelo()
    n, fs = _quadro(m)
    assert K.encontros(m) == [n[1], n[3]]                       # pontas soltas e emenda reta ficam sem bolinha
    e = S.esboco_do_modelo(m)
    assert K.definir(m, e, n[1], "esquadria", juntar=True)["juntar"]
    assert not K.definir(m, e, n[1], "topo1", juntar=True)["juntar"]
    assert "Topo 1" in K.texto(m, K.do_no(e, n[1]))


def test_juntar_e_ordem_sobrevivem_a_gravar_e_abrir(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = MD.novo_modelo()
    n, fs = _quadro(m)
    K.definir(m, S.esboco_do_modelo(m), n[1], "esquadria", folga=1.5, ordem=[fs[1], fs[0]], juntar=True)
    arq = tmp_path / "q.$2k"
    escrever_s2k(m, arq)
    c = K.do_no(S.esboco_do_modelo(ler_sap(arq)), n[1])
    assert (c["tratamento"], c["folga"], c["ordem"], c["juntar"]) == ("esquadria", 1.5, [fs[1], fs[0]], True)


def _montar(j):
    m = j.proj.sap
    n, fs = _quadro(m)
    j.editor.recarregar()
    j._modelo_mudou()
    return m, n, fs


def test_botao_canto_bolinhas_clique_popup_previa_e_ok(j, monkeypatch):
    from interface.perfil_ui import malha_modelo
    m, n, fs = _montar(j)
    j.ac_canto.trigger()
    assert j.esb.escolhendo_canto and j.esb.bolinhas_canto() == [n[1], n[3]]
    j.desenhar()
    assert "canto_bolas" in j.vista.renderer.actors
    assert j.esb.canto_clicado(n[2]) is False and not j.esb.canto_pm     # emenda reta: sem bolinha
    j.vista.resize(800, 600)
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo: n[1] if (x, y) == (200, 450) else None)
    monkeypatch.setattr(j.esb, "_tela", lambda P: [np.array([200.0, 450.0])])   # bolinha em (200, 150) Qt
    assert j.esb.clique_canto(10, 10) is False and not j.esb.canto_pm   # longe de bolinha
    assert j.esb.clique_canto(200, 450) and j.esb.canto_pm and j.esb._canto_no == n[1]   # clique na bolinha
    pc = j.esb.popup_canto()
    assert (not pc.isHidden()) and pc.no == n[1] and "canto_no" in j.vista.renderer.actors   # destacada
    dpr = j.vista.devicePixelRatioF() or 1.0
    assert pc.parentWidget() is j.vista and abs(pc.x() - (200 / dpr + 16)) < 2 and pc.y() > 0   # junto da bolinha
    antes = malha_modelo(m, [fs[0]]).bounds[5]
    assert not pc.ck_juntar.isEnabled()
    pc.bt_tipo["topo2"].click()                                          # a viga passa: o pilar encurta (prévia)
    assert K.do_no(S.esboco_do_modelo(m), n[1])["tratamento"] == "topo2"
    assert malha_modelo(m, [fs[0]]).bounds[5] == pytest.approx(antes - 103.5, abs=0.5)
    pc.bt_tipo["esquadria"].click()
    assert pc.ck_juntar.isEnabled() and pc.tratamento() == "esquadria"
    pc.ck_juntar.setChecked(True)
    pc.ck_folga.setChecked(True)
    pc.sp_folga.setValue(2.0)
    pc.lista.setCurrentRow(1)
    pc.sp_ordem.setValue(1)                                              # a 2ª barra passa a ordem 1
    assert pc.valores()["ordem"] == [fs[1], fs[0]]
    pc.bt_x.click()                                                      # ✗: volta ao que era, bolinhas ficam
    assert K.do_no(S.esboco_do_modelo(m), n[1]) is None and j.esb.escolhendo_canto and not (not pc.isHidden())
    j.esb.canto_clicado(n[1])
    pc.bt_tipo["esquadria"].click()
    pc.ck_juntar.setChecked(True)
    pc.bt_ok.click()                                                     # ✓ grava neste canto
    c = K.do_no(S.esboco_do_modelo(m), n[1])
    assert (c["tratamento"], c["juntar"]) == ("esquadria", True) and j.esb.escolhendo_canto and not j.esb.canto_pm
    j.esb.canto_clicado(n[3])                                            # outro canto: o 1º continua gravado
    pc.bt_tipo["topo1"].click()
    j.canto._ok()                                                        # ✓ do canto da vista: grava e sai
    assert K.do_no(S.esboco_do_modelo(m), n[3])["tratamento"] == "topo1" and not j.esb.escolhendo_canto
    j.desenhar()
    assert "canto_bolas" not in j.vista.renderer.actors
    j.desfazer()
    assert K.do_no(S.esboco_do_modelo(j.proj.sap), n[3]) is None


def test_popup_sem_texto_cortado(j):
    m, n, fs = _montar(j)
    j.esb.escolher_canto(n[1])
    pc = j.esb.popup_canto()
    for w in (pc.ck_juntar, pc.ck_folga, pc.ck_rotulada):
        fm = QFontMetrics(w.font())
        assert w.width() >= fm.horizontalAdvance(w.text()) + 16, w.text()
    for k in range(pc.lista.count()):
        assert pc.lista.viewport().width() >= QFontMetrics(pc.lista.font()).horizontalAdvance(pc.lista.item(k).text())
    assert pc.width() < 360 and pc.height() < 360                        # compacto
    j.esb.sair_canto()


def test_canto_na_arvore_duplo_clique_e_menu(j):
    m, n, fs = _montar(j)
    K.definir(m, S.esboco_do_modelo(m), n[1], "topo1")
    j.arvore.carregar(m)
    pai = j.arvore.item_de(("cantos",))
    it = j.arvore.item_de(("canto", n[1]))
    assert pai is not None and it is not None and pai.text(0).startswith("Tratamento de canto")
    j.arvore.itemDoubleClicked.emit(it, 0)                               # duplo clique: bolinhas + popup no canto
    assert j.esb.canto_pm and j.esb._canto_no == n[1] and j.esb.popup_canto().tratamento() == "topo1"
    j.esb.popup_canto().bt_tipo["topo2"].click()
    j.esb.popup_canto().bt_ok.click()
    assert K.do_no(S.esboco_do_modelo(m), n[1])["tratamento"] == "topo2"
    j.esb.sair_canto()
    K.definir(m, S.esboco_do_modelo(m), n[3], "esquadria")
    j.arvore.carregar(m)
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("canto", n[1])))
    acoes = {a.text(): a for a in mn.actions()}
    assert "Editar tratamento de canto…" in acoes
    acoes["Excluir (Del)"].trigger()
    assert K.do_no(S.esboco_do_modelo(m), n[1]) is None
    j.arvore.carregar(m)
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("cantos",)))
    next(a for a in mn.actions() if a.text().startswith("Editar")).trigger()
    assert j.esb.escolhendo_canto and not j.esb.canto_pm
    j.esb.sair_canto()
