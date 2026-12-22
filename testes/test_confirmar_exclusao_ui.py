"""Excluir com dependências na árvore (pedido de 22/dez, como o "Confirm Delete" do SOLIDWORKS): Excluir em todo item
de configuração (botão direito e Del), o diálogo lista o item e os dependentes, cada opção faz o esperado (com os
dependentes / quebrar / deixar com erro), o item com erro ganha o ícone "!" (e os pais) com a dica "onde", corrigir
(editor do canto, quebrar, trocar o plano) tira o erro, e o Del sem dependente segue como antes."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QMessageBox

from interface import confirmar_exclusao as CE, corrigir_erro as CO
from interface.estudo_pm.arvore_dependencias import PAPEL_ERRO, chave_del, excluivel
from nucleo import acessorios as ACC, cantos as K, chapas as CH, dependencias as D, esboco as S
from nucleo import modelador as MD
from nucleo.esboco_modelo import esbocos as ES
from testes.test_chapas import app, j  # noqa: F401
from testes.test_dependencias import PL, _modelo


def _montar(j, pilar=False):
    m = j.proj.sap
    m, e, nome, fs, no0 = _modelo(m)
    if pilar:                                    # 3ª barra no nó do canto: sem uma, o canto continua possível
        sec = m.barras[fs[0]]["secao"]
        fs.append(MD.adicionar_barra(m, no0, MD.adicionar_no(m, 0, 0, 0), sec))
        K.definir(m, e, no0, "topo2")
    j.arvore.carregar(m)
    return m, e, nome, fs, no0


def _responder(monkeypatch, resposta="sim", marcar=None, vistos=None):
    """O diálogo responde sozinho: marca a opção (cb_dep / cb_quebrar) e devolve a resposta."""
    def perguntar(dlg):
        if vistos is not None:
            vistos.append([dlg.lista.item(k).text() for k in range(dlg.lista.count())] + [dlg.lb_item.text()])
        if marcar:
            getattr(dlg, marcar).setChecked(True)
        dlg.resposta = resposta
        return resposta
    monkeypatch.setattr(CE.DialogoConfirmarExclusao, "perguntar", perguntar)


def test_excluir_no_menu_de_todo_item(j):
    m, e, nome, fs, no0 = _montar(j)
    MD.definir_apoio(m, no0, MD.APOIOS["Engaste"])
    MD.carga_nodal(m, "LIVE", no0, [0, 0, -1000.0, 0, 0, 0])
    from nucleo.edicao.areas import adicionar_area
    q = [MD.adicionar_no(m, *p) for p in ((0, 0, 0), (500, 0, 0), (500, 500, 0))]
    adicionar_area(m, q, next(iter(m.secoes_area), "AREA1") if m.secoes_area else "AREA1")
    j.arvore.carregar(m)
    j.arvore.expandAll()
    j.arvore.carregar_adiados()
    vistos = set()
    for it in list(j.arvore._todos()):
        ch = it.data(0, Qt.UserRole)
        if not excluivel(ch):
            continue
        textos = [a.text() for a in j.arvore.montar_menu(None, it).actions()]
        assert any(t.startswith("Excluir") for t in textos), (ch, textos)
        vistos.add(ch[0])
    assert {"plano", "esboco", "chapa", "acessorio", "canto", "membro", "material", "area", "linha", "fixacao",
            "nodal", "dist", "padrao", "combo"} <= vistos


def test_dialogo_lista_dependentes_e_modo_dependentes(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    vistos = []
    _responder(monkeypatch, "sim", "cb_dep", vistos)
    j.arvore.setCurrentItem(j.arvore.item_de(("plano", PL)))
    j.arvore.keyPressEvent(_tecla(Qt.Key_Delete))                    # Del no plano
    lista = vistos[0]
    assert lista[-1] == f"{PL} (Plano)"
    assert f"{nome} (Esboço)" in lista and "    Chapa1 (Chapa)" in lista
    assert any("Tampa1 (Acessório)" in x for x in lista) and any("sai junto" in x for x in lista)
    assert not m.barras and not CH.lista(e) and PL not in {p.nome for p in S.planos_do_modelo(m)}
    j.desfazer()                                                       # Ctrl+Z: o conjunto inteiro volta
    m = j.proj.sap
    assert len(m.barras) == 4 and CH.lista(S.esboco_do_modelo(m)) and D.erros(m) == []


def _tecla(k):
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent
    return QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier)


def test_modo_erro_icone_dica_e_corrigir_quebrando(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    _responder(monkeypatch, "sim")                                     # nenhuma opção: dependentes com erro
    j._arvore_excluir(("plano", PL))
    it = j.arvore.item_de(("esboco", nome))
    assert it.data(0, PAPEL_ERRO) == [f"{nome}: o plano {PL} foi excluído"]
    assert f"o plano {PL} foi excluído" in it.toolTip(0) and it.foreground(0).color().name() == "#d32f2f"
    filho = j.arvore.item_de(("linha", nome, e["linhas"][0]["id"]))
    assert filho is not None and filho.data(0, PAPEL_ERRO) is None
    assert any("erro(s) de referência" in t for t in _log(j))          # aviso no registro
    monkeypatch.setattr(CO.DialogoCorrigir, "perguntar", lambda d: "quebrar")
    j.arvore.itemDoubleClicked.emit(it, 0)                            # duplo clique: corrigir
    QApplication.processEvents()                                       # a árvore é refeita logo depois
    assert D.erros(j.proj.sap) == [] and j.arvore.item_de(("esboco", nome)).data(0, PAPEL_ERRO) is None


def _log(j):
    w = getattr(j, "registro", None) or getattr(j, "txt_log", None)
    if w is not None and hasattr(w, "toPlainText"):
        return w.toPlainText().splitlines()
    return [str(x) for x in getattr(j, "_log_linhas", [])]


def test_erro_nos_pais_e_corrigir_trocando_o_plano(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    _responder(monkeypatch, "sim")
    j._arvore_excluir(("esboco", nome))
    m = j.proj.sap
    ch = next(x["item"] for x in D.erros(m) if x["item"][0] == "membro")
    it = j.arvore.item_de(ch)
    assert it.data(0, PAPEL_ERRO) and it.parent().data(0, PAPEL_ERRO)  # o pai (Membros estruturais) também
    it_ch = j.arvore.item_de(("chapa", "Chapa1"))
    assert "o esboço" in it_ch.toolTip(0)
    e2 = ES.novo(S.esboco_do_modelo(m), "Plano XY (Z = 0)")

    def trocar(d):
        d.cb.setCurrentText(e2)
        return "trocar"
    monkeypatch.setattr(CO.DialogoCorrigir, "perguntar", trocar)
    j._arvore_editar(("chapa", "Chapa1"))
    QApplication.processEvents()
    assert CH.lista(S.esboco_do_modelo(j.proj.sap))[0]["esboco"] == e2
    assert not any(x["item"] == ("chapa", "Chapa1") for x in D.erros(j.proj.sap))


def test_quebrar_e_corrigir_canto_pelo_editor(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j, pilar=True)
    _responder(monkeypatch, "sim", "cb_quebrar")
    j._arvore_excluir(("acessorio", "Tampa1"))                         # sem dependentes: direto, como antes
    assert not ACC.lista(S.esboco_do_modelo(j.proj.sap))
    D.excluir(j.proj.sap, ("barras", (fs[0],)), "erro")
    j.arvore.carregar(j.proj.sap)
    it = j.arvore.item_de(("canto", no0))
    assert f"a barra {fs[0]} não existe mais" in it.toolTip(0) and j.arvore.item_de(("cantos",)).data(0, PAPEL_ERRO)
    monkeypatch.setattr(CO.DialogoCorrigir, "perguntar", lambda d: "editor")
    j.arvore.itemDoubleClicked.emit(it, 0)                            # abre o popup do canto
    assert j.esb.canto_pm and j.esb._canto_no == no0
    j.esb.popup_canto().bt_ok.click()                                  # ✓: grava com as barras que existem
    j.esb.sair_canto()
    j.arvore.carregar(j.proj.sap)
    assert D.erros(j.proj.sap) == [] and j.arvore.item_de(("canto", no0)).data(0, PAPEL_ERRO) is None


def test_quebrar_pelo_dialogo_deixa_sem_erro(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    _responder(monkeypatch, "sim", "cb_quebrar")
    j._arvore_excluir(("esboco", nome))
    m = j.proj.sap
    assert D.erros(m) == [] and len(m.barras) == 4 and not CH.lista(S.esboco_do_modelo(m))


def test_del_sem_dependentes_mantem_o_fluxo(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    chamou = []
    monkeypatch.setattr(CE.DialogoConfirmarExclusao, "perguntar", lambda d: chamou.append(1) or "sim")
    j._arvore_excluir(("canto", no0))                                  # canto: direto, sem diálogo
    assert K.do_no(S.esboco_do_modelo(j.proj.sap), no0) is None and not chamou
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    monkeypatch.setattr("interface.pt.perguntar", lambda *a, **k: QMessageBox.Yes)
    j.proj.sap.padroes["SOLTO"] = type(j.proj.sap.padroes["LIVE"])("SOLTO")
    j._arvore_excluir(("padrao", "SOLTO"))                             # padrão sem combinação: a pergunta de antes
    assert "SOLTO" not in j.proj.sap.padroes and not chamou
    j.proj.sap.materiais["SOBRA"] = dict(j.proj.sap.materiais["A36"])
    j.arvore.carregar(j.proj.sap)
    j._arvore_excluir(("material", "SOBRA"))                           # material sem uso: sai direto
    assert "SOBRA" not in j.proj.sap.materiais and not chamou


def test_varios_itens_sim_para_todos(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    m.padroes["WIND"] = type(m.padroes["LIVE"])("WIND")
    m.combos["C3"] = {"tipo": "Linear Add", "casos": [("WIND", 1.0)]}
    j.arvore.carregar(m)
    vezes = []

    def perguntar(dlg):
        vezes.append(dlg.botoes.keys())
        dlg.cb_dep.setChecked(True)
        return "todos"
    monkeypatch.setattr(CE.DialogoConfirmarExclusao, "perguntar", perguntar)
    for ch in (("padrao", "LIVE"), ("padrao", "WIND")):
        j.arvore.item_de(ch).setSelected(True)
    alvo = chave_del(j.arvore, ("padrao", "LIVE"))
    assert alvo[0] == "varios"
    j._arvore_excluir(alvo)
    assert len(vezes) == 1 and "todos" in vezes[0]                     # uma pergunta só
    assert not ({"LIVE", "WIND"} & set(j.proj.sap.padroes)) and not ({"C1", "C2", "C3"} & set(j.proj.sap.combos))


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_dialogo_sem_texto_cortado(j, tema):
    antes = j.tema
    j.definir_tema(tema)
    try:
        _sem_corte(j)
    finally:
        j.definir_tema(antes)                         # o tema fica salvo: não contaminar os testes seguintes


def _sem_corte(j):
    m, e, nome, fs, no0 = _montar(j)
    d = CE.DialogoConfirmarExclusao(j, m, ("plano", PL), D.dependentes(m, ("plano", PL)), varios=True)
    d.show()
    for w in (d.cb_dep, d.cb_quebrar, d.lb_item, *d.botoes.values()):
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()), w.text()
    lst = d.lista
    for k in range(lst.count()):
        assert lst.viewport().width() >= QFontMetrics(lst.font()).horizontalAdvance(lst.item(k).text()), \
            lst.item(k).text()
    d.close()
    D.excluir(m, ("plano", PL), "erro")
    errs = D.erros(m)
    c = CO.DialogoCorrigir(j, m, ("esboco", nome), errs, D.opcoes_troca(m, ("esboco", nome)), False)
    c.show()
    for w in c.botoes.values():
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()), w.text()
    assert c.lb_erro.width() >= 200
    c.close()


def test_analise_avisa_erros(j, monkeypatch):
    m, e, nome, fs, no0 = _montar(j)
    D.excluir(m, ("padrao", "LIVE"), "erro")
    from interface.janela.conferir_entradas import _avisar_referencias
    linhas = []
    monkeypatch.setattr(j, "log", lambda t: linhas.append(t))
    _avisar_referencias(j)
    assert linhas and "erro de referência" in linhas[0] and "Combinação C1" in linhas[1]
