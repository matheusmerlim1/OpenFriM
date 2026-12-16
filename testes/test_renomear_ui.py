"""Renomear na árvore — interface (pedido de 16/dez, como no SOLIDWORKS): clique lento num item já marcado abre a caixa
de nome; o duplo clique rápido NÃO abre a caixa e continua abrindo o esboço; botão direito › Renomear e F2 também
abrem; Enter aplica (Ctrl+Z desfaz), Esc cancela; nome recusado avisa e fica o antigo; plano da origem tem nome fixo;
a caixa não corta o nome; esboço oculto continua oculto; com o esboço aberto não renomeia."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from nucleo import esboco as S
from nucleo.esboco_modelo import esbocos as ES
from testes.test_chapas import XY, app, j  # noqa: F401


def _esboco(j, y=0.0) -> str:
    """Esboço novo no XY com uma linha (como o usuário: duplo clique no plano, desenha, sai)."""
    j._arvore_editar(("plano", XY))
    nome = j.esb.esboco_nome
    S.adicionar_linha(j.esb.m, np.array([0, y, 0.0]), np.array([1000, y, 0.0]), j.esb.plano.nome)
    j.esb.sair(True)
    j.arvore.carregar(j.proj.sap)
    return nome


def _clicar(j, ch, duplo=False):
    it = j.arvore.item_de(ch)
    j.arvore.scrollToItem(it)
    pos = j.arvore.visualItemRect(it).center()
    (QTest.mouseDClick if duplo else QTest.mouseClick)(j.arvore.viewport(), Qt.LeftButton, Qt.NoModifier, pos)


def _caixa(j):
    QApplication.processEvents()
    return j.arvore.renomeador.caixa()


def _digitar(j, texto, tecla=Qt.Key_Return):
    cx = _caixa(j)
    cx.selectAll()
    if texto.isascii():
        QTest.keyClicks(cx, texto)
    else:                                                          # QTest.keyClicks derruba o Qt com "ç"/acentos
        cx.insert(texto)
    QTest.keyClick(cx, tecla)
    QTest.qWait(20)


def _relogio(j, monkeypatch, ms):
    """Relógio do clique lento sob controle do teste (sem esperar de verdade)."""
    t = {"v": 0.0}
    monkeypatch.setattr(j.arvore.renomeador, "agora", lambda: t["v"])
    return t


def test_clique_lento_abre_caixa_enter_renomeia_e_ctrl_z_desfaz(j, monkeypatch):
    nome = _esboco(j)
    t = _relogio(j, monkeypatch, 0)
    _clicar(j, ("esboco", nome))                                   # 1º clique: marca
    t["v"] += 800                                                  # 0,8 s depois: clique lento
    _clicar(j, ("esboco", nome))
    assert _caixa(j) is None                                       # ainda espera o tempo do duplo clique
    QTest.qWait(QApplication.doubleClickInterval() + 80)
    cx = _caixa(j)
    assert cx is not None and cx.text() == nome                    # só o nome (sem o resumo do item)
    _digitar(j, "Contorno da base")
    e = S.esboco_do_modelo(j.proj.sap)
    assert ES.nomes(e) == ["Contorno da base"] and [ln["esboco"] for ln in e["linhas"]] == ["Contorno da base"]
    assert j.arvore.item_de(("esboco", "Contorno da base")) is not None and j.modificado
    j.desfazer()
    assert ES.nomes(S.esboco_do_modelo(j.proj.sap)) == [nome]
    assert j.arvore.item_de(("esboco", nome)) is not None


def test_clique_demorado_ou_rapido_demais_nao_abre(j, monkeypatch):
    nome = _esboco(j)
    t = _relogio(j, monkeypatch, 0)
    _clicar(j, ("esboco", nome))
    t["v"] += 3000                                                 # 3 s depois: só um clique comum
    _clicar(j, ("esboco", nome))
    QTest.qWait(QApplication.doubleClickInterval() + 80)
    assert _caixa(j) is None


def test_duplo_clique_rapido_abre_o_esboco_e_nao_a_caixa(j, monkeypatch):
    nome = _esboco(j)
    t = _relogio(j, monkeypatch, 0)
    _clicar(j, ("esboco", nome))                                   # item já marcado
    t["v"] += 800
    _clicar(j, ("esboco", nome), duplo=True)                       # duplo clique (com o 1º clique "lento")
    QTest.qWait(QApplication.doubleClickInterval() + 80)
    assert j.esb.ativo and j.esb.esboco_nome == nome               # abriu o esboço para editar, como antes
    assert _caixa(j) is None and j.arvore.renomeador.editando is None
    j.esb.sair(True)


def test_menu_renomear_esc_cancela_e_f2_abre(j):
    nome = _esboco(j)
    it = j.arvore.item_de(("esboco", nome))
    mn = j.arvore.montar_menu(None, it)
    ac = next(a for a in mn.actions() if a.text() == "Renomear (F2)")
    ac.trigger()
    assert _caixa(j).text() == nome
    _digitar(j, "Outro", Qt.Key_Escape)                            # Esc: nada muda
    assert ES.nomes(S.esboco_do_modelo(j.proj.sap)) == [nome] and _caixa(j) is None
    j.arvore.setCurrentItem(j.arvore.item_de(("esboco", nome)))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    assert _caixa(j).text() == nome
    _digitar(j, "Pelo F2")
    assert ES.nomes(S.esboco_do_modelo(j.proj.sap)) == ["Pelo F2"]


def test_nome_repetido_ou_vazio_avisa_e_fica_o_antigo(j):
    a, b = _esboco(j), _esboco(j, 500.0)
    for ruim, trecho in ((a, "Já existe"), ("   ", "vazio")):
        j.arvore.setCurrentItem(j.arvore.item_de(("esboco", b)))
        QTest.keyClick(j.arvore, Qt.Key_F2)
        _digitar(j, ruim)
        assert trecho in j.arvore.renomeador.ultimo_aviso
        assert ES.nomes(S.esboco_do_modelo(j.proj.sap)) == [a, b]
        assert trecho in j.txt_log.toPlainText().splitlines()[-1]   # mensagem no registro


def test_plano_da_origem_tem_nome_fixo_e_plano_criado_renomeia(j):
    it = j.arvore.item_de(("plano", XY))
    mn = j.arvore.montar_menu(None, it)
    ac = next(a for a in mn.actions() if a.text().startswith("Renomear"))
    assert not ac.isEnabled() and "nome fixo" in ac.text()
    j.arvore.setCurrentItem(it)
    QTest.keyClick(j.arvore, Qt.Key_F2)
    assert _caixa(j) is None and "nome fixo" in j.arvore.renomeador.ultimo_aviso
    e = S.esboco_do_modelo(j.proj.sap)
    e["planos"].append(S.plano_deslocado(S.plano_base("XY"), 300.0, "Plano 1"))
    j.arvore.carregar(j.proj.sap)
    j.arvore.setCurrentItem(j.arvore.item_de(("plano", "Plano 1")))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    _digitar(j, "Topo da laje")
    assert [p.nome for p in e["planos"]] == ["Topo da laje"] and j.arvore.item_de(("plano", "Topo da laje"))
    j._arvore_editar(("plano", "Topo da laje"))                   # duplo clique no plano renomeado: esboço novo nele
    assert j.esb.ativo and j.esb.plano.nome == "Topo da laje"
    j.esb.sair(False)


def test_caixa_nao_corta_nome_longo(j):
    nome = _esboco(j)
    longo = "Esboço do contraventamento da cobertura eixo B"
    j.arvore.setCurrentItem(j.arvore.item_de(("esboco", nome)))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    _digitar(j, longo)
    j.arvore.setCurrentItem(j.arvore.item_de(("esboco", longo)))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    cx = _caixa(j)
    assert cx.text() == longo
    assert cx.width() >= min(cx.fontMetrics().horizontalAdvance(longo) + 8,
                             j.arvore.viewport().width() - cx.x())
    QTest.keyClick(cx, Qt.Key_Escape)


def test_oculto_continua_oculto_e_esboco_aberto_bloqueia(j):
    nome = _esboco(j)
    j.alternar_oculto(("esboco", nome))
    j.arvore.setCurrentItem(j.arvore.item_de(("esboco", nome)))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    _digitar(j, "Escondido")
    assert ("esboco", "Escondido") in j.ocultos_vista and ("esboco", nome) not in j.ocultos_vista
    assert j.esbocos_ocultos() == {"Escondido"}
    j._arvore_editar(("esboco", "Escondido"))                      # esboço aberto: renomear bloqueado
    it = j.arvore.item_de(("esboco", "Escondido"))
    assert not j.arvore.renomeador.editar(it) and "Feche o comando" in j.arvore.renomeador.ultimo_aviso
    j.esb.sair(True)


def test_arvore_flutuante_com_pm_aberto_nao_renomeia_nem_avisa(j, monkeypatch):
    from testes.test_soldagem_ui import _portico
    _portico(j)
    nome = _esboco(j)
    j.esb.abrir_membro()                                           # PM aberto: árvore flutuante na vista
    af = j.arvore_flutuante().arvore
    it = af.item_de(("esboco", nome))
    assert not any(a.text().startswith("Renomear") for a in af.montar_menu(None, it).actions())
    t = {"v": 0.0}
    monkeypatch.setattr(af.renomeador, "agora", lambda: t["v"])
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))   # flutuante não
    af.setCurrentItem(it)                                          # visível no teste: o "pressed" vem direto
    af.pressed.emit(af.indexFromItem(it))
    assert af.renomeador._ultimo is not None                       # o clique chegou na árvore flutuante
    t["v"] += 800
    af.pressed.emit(af.indexFromItem(it))                          # clique lento: só referência, sem caixa
    QTest.qWait(QApplication.doubleClickInterval() + 80)
    assert af.renomeador.caixa() is None and af.renomeador.ultimo_aviso == ""
    j.esb.fechar_membro()


def test_chapa_renomeada_abre_pelo_nome_novo_e_origem_avisa(j):
    from nucleo import chapas as CH
    from testes.test_chapas import _esboco_ret
    m = j.proj.sap
    CH.nova(m.esboco, _esboco_ret(m, 1000, 600), 10.0, "A36")
    CH.reconstruir(m)
    j._modelo_mudou()
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("chapa", "Chapa1")))
    next(a for a in mn.actions() if a.text() == "Renomear (F2)").trigger()
    _digitar(j, "Chapa de base")
    assert {a["chapa"] for a in m.areas.values() if a.get("chapa")} == {"Chapa de base"}
    it = j.arvore.item_de(("chapa", "Chapa de base"))
    assert it is not None and it.text(0).startswith("Chapa de base")
    j.arvore.itemDoubleClicked.emit(it, 0)                         # duplo clique: edita a chapa (pelo nome novo)
    assert j.esb.pch.isVisible() or j.pm_aberto()
    j.esb.fechar_chapa()
    j.arvore.setCurrentItem(j.arvore.item_de(("origem",)))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    assert _caixa(j) is None and "nome próprio" in j.arvore.renomeador.ultimo_aviso
