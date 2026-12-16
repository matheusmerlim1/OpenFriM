"""Pedidos de 16/dez: linha alinhada vira H/V mesmo grudando num ponto; Ponto sobre a linha divide a linha; Cortar
(tesoura) com o trecho que sai em vermelho e cortando arrastando; aba própria de Treliça e pau de carga; balão com
mini animação nos ícones; Excluir perfil (Membro estrutural) pela árvore, pelo Del e marcação ao clicar na barra."""
import os

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo import esboco_geo as G
from nucleo import modelador as M
from nucleo import arvore_modelo as A

PL = S.plano_base("XZ")


def _uv(p):
    return PL.para_2d(p)


# ---- núcleo ---------------------------------------------------------------------------------------------------------
def test_hv_alinhada():
    assert C.hv_alinhada((0, 0), (2000, 0)) == "H"
    assert C.hv_alinhada((0, 0), (0.3, -1500)) == "V"
    assert C.hv_alinhada((0, 0), (1000, 40)) == ""
    assert C.hv_alinhada((5, 5), (5.2, 5.1)) == ""                        # curta demais


def test_ponto_sobre_a_linha_divide():
    m = M.novo_modelo()
    G.linha(m, PL, (0, 0), (3000, 0))
    C.criar(m, PL, "ponto", [(1000, 0)])
    ls = sorted((round(_uv(l["a"])[0]), round(_uv(l["b"])[0])) for l in m.esboco["linhas"])
    assert ls == [(0, 1000), (1000, 3000)] and len(m.esboco["pontos"]) == 1
    C.criar(m, PL, "ponto", [(500, 800)])                                 # longe das linhas: só o ponto
    assert len(m.esboco["linhas"]) == 2 and len(m.esboco["pontos"]) == 2


def test_trecho_aparar_e_o_que_o_aparar_tira():
    m = M.novo_modelo()
    h = G.linha(m, PL, (0, 0), (3000, 0))
    G.linha(m, PL, (1000, -500), (1000, 500))
    G.linha(m, PL, (2000, -500), (2000, 500))
    tr = G.trecho_aparar(m, PL, f"L{h['id']}", PL.para_3d((1500, 0)))
    assert np.allclose([_uv(q) for q in tr], [(1000, 0), (2000, 0)])
    tr = G.trecho_aparar(m, PL, f"L{h['id']}", PL.para_3d((2600, 0)))     # ponta: do cruzamento ao fim
    assert np.allclose([_uv(q) for q in tr], [(2000, 0), (3000, 0)])
    n = len(m.esboco["linhas"])
    assert G.trecho_aparar(m, PL, "L999", PL.para_3d((0, 0))) is None
    assert len(m.esboco["linhas"]) == n                                   # a prévia não mexe no modelo
    c = G.circulo(m, PL, (5000, 0), (5500, 0))
    assert len(G.trecho_aparar(m, PL, f"A{c['id']}", PL.para_3d((5500, 0)))) > 50   # sem corte: o círculo inteiro


def test_excluir_membro_mantem_as_linhas():
    m = M.novo_modelo()
    G.linha(m, PL, (0, 0), (3000, 0))
    G.linha(m, PL, (0, 0), (0, 2000))
    from nucleo.esboco_modelo.membros import membro_estrutural
    membro_estrutural(m, [0], "W250X38.5")
    membro_estrutural(m, [1], "W200X15")
    gm = A.grupos_membros(m)
    assert len(gm) == 2
    f = next(iter(m.barras))
    ch = A.chave_membro(m, f)
    r = A.excluir_membro(m, ch)
    assert r["barras"] and r["linhas"] == 1
    assert all(b["secao"] != ch[0] for b in m.barras.values())
    assert len(m.esboco["linhas"]) == 2                                   # o esboço fica, sem perfil
    assert sum(1 for ln in m.esboco["linhas"] if not ln["perfil"]) == 1
    assert A.excluir_membro(m, ("nada", 10, 0.0)) == {"barras": [], "linhas": 0}


def test_roteiro_das_animacoes():
    from interface.dica_roteiro import ROTEIROS, duracao, estado, tem_demo
    r = ROTEIROS["linha"]
    cur, n, clic, fim = estado(r, 0.0)
    assert n == 0 and not clic and not fim
    cur, n, clic, fim = estado(r, 0.8)                                    # 1º clique
    assert n == 1 and clic and cur == r.alvos[0]
    cur, n, clic, fim = estado(r, duracao(r) - 0.1)
    assert n == 2 and fim
    assert estado(r, duracao(r) + 0.01)[1] == 0                           # recomeça em laço
    assert tem_demo("linha") and tem_demo("tesoura") and not tem_demo("tabela") and not tem_demo(None)


# ---- interface --------------------------------------------------------------------------------------------------------
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")
from nucleo.projeto import Projeto  # noqa: E402

XZ = "Plano XZ (Y = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def _esboco(j):
    e = j.esb
    e.entrar(plano=XZ)
    e.pe.sp_grade.setValue(500)
    j.vista.camera.focal_point = (2000, 0, 1500)
    j.vista.camera.position = (2000, -40000, 1500)
    j.vista.camera.up = (0, 0, 1)
    j.vista.camera.parallel_scale = 4000
    j.vista.render()
    return e


def _cliques(e, *pts):
    for p in pts:
        e.clique(*_tela(e.j, (p[0], 0, p[1])))


def test_linha_ate_ponto_alinhado_ganha_horizontal(j):
    e = _esboco(j)
    e.pe.ck_grade.setChecked(False)
    e.usar("ponto")
    _cliques(e, (3000, 1000))                                             # ponto para grudar
    e.usar("linha")
    _cliques(e, (0, 1000), (3000, 1000))                                  # 2º clique cai no ponto (encaixe)
    e.fim_cadeia()
    ln = e.linhas[-1]
    ref = f"L{ln['id']}"
    assert any(r["tipo"] == "horizontal" and ref in r["refs"] for r in S.esboco_do_modelo(e.m)["relacoes"])


def test_ponto_na_linha_divide_pela_tela(j):
    e = _esboco(j)
    e.usar("linha")
    _cliques(e, (0, 1000), (4000, 1000))
    e.fim_cadeia()
    e.usar("ponto")
    _cliques(e, (1500, 1000))
    assert len(e.linhas) == 2


def test_tesoura_vermelho_ao_passar_e_corta(j):
    e = _esboco(j)
    e.usar("linha")
    _cliques(e, (0, 1000), (4000, 1000))
    e.fim_cadeia()
    _cliques(e, (1000, 0), (1000, 2000))
    e.fim_cadeia()
    _cliques(e, (3000, 0), (3000, 2000))
    e.fim_cadeia()
    n = len(e.linhas)
    e.j.cm.paginas["1 Esboço"].botoes["Aparar"].click()                   # 16/dez: o Cortar saiu; o Aparar corta
    assert e.ferramenta == "aparar"                                       # clicando e arrastando
    e.mover(*_tela(j, (2000, 0, 1000)))                                   # passa o mouse: trecho vermelho
    tr = e.trecho_vermelho
    assert tr is not None and np.allclose(sorted(round(q[0]) for q in tr), [1000, 3000])
    assert "esb_corte" in j.vista.renderer.actors
    e.clique(*_tela(j, (2000, 0, 1000)))                                  # aperta: corta
    e.mover(*_tela(j, (1000, 0, 1600)))                                   # arrasta por cima da vertical
    e.soltar(*_tela(j, (1000, 0, 1600)))
    assert len(e.linhas) == n + 1                                         # meio saiu: a horizontal virou 2
    v = next(l for l in e.linhas if l["a"][0] == l["b"][0] == 1000)
    assert max(v["a"][2], v["b"][2]) == pytest.approx(1000)               # arrastando: o topo da vertical saiu
    assert not any(min(l["a"][0], l["b"][0]) < 2000 < max(l["a"][0], l["b"][0]) and l["a"][2] == 1000
                   for l in e.linhas)
    e.usar("selecionar")
    assert "esb_corte" not in j.vista.renderer.actors and e.trecho_vermelho is None


def test_aba_trelica_e_botoes_novos(j):
    assert list(j.cm.paginas)[2] == "3 Treliça e pau de carga"
    b = j.cm.paginas["3 Treliça e pau de carga"].botoes
    assert {"Treliça", "Torre", "Andaime", "Contraventamento", "Ajustar tubo", "Cabo"} <= set(b)
    assert b["Contraventamento"].text() == "Contra-\nventamento"         # não corta "Con…nto"
    esb = j.cm.paginas["1 Esboço"].botoes
    assert {"Aparar", "Estender", "Ponto"} <= set(esb) and "Cortar" not in esb      # Cortar removido (16/dez)


def test_balao_animado_no_icone(j):
    from interface import dica_animada as DA
    b = j.cm.paginas["1 Esboço"].botoes["Linha"]
    assert DA.chave_de(b) == "linha"
    assert DA.chave_de(j.cm.paginas["5 Análise e ajustes"].botoes["Rodar"]) == "rodar"
    assert DA.chave_de(j.cm.paginas["5 Análise e ajustes"].botoes["Nós"]) == "generico:tabela"   # abre janela
    bal = DA.BalaoDemo("linha", "Linha", "Linha: clique em dois pontos")
    for t in (0.1, 0.8, 1.2, 2.5):
        bal.tela.t = t
        img = bal.tela.grab().toImage()
        assert not img.isNull() and img.width() > 100
    bal.fechar()
    f = DA.filtro()
    assert f is not None
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtCore import QPoint
    ev = QHelpEvent(QEvent.ToolTip, QPoint(1, 1), QPoint(1, 1))
    assert f.eventFilter(b, ev) is True                                   # a dica comum dá lugar ao balão


def test_clicar_na_barra_marca_o_perfil_e_del_exclui(j):
    from nucleo.esboco_modelo.membros import membro_estrutural
    m = j.proj.sap
    G.linha(m, PL, (0, 0), (3000, 0))
    G.linha(m, PL, (0, 0), (0, 2000))
    membro_estrutural(m, [0], "W250X38.5")
    membro_estrutural(m, [1], "W200X15")
    j.arvore.carregar(m)
    f = next(f for f, b in m.barras.items() if b["secao"] == "W200X15")
    j.selecionar(f)
    it = j.arvore.currentItem()
    assert it is not None and it.data(0, 0x0100)[:2] == ("membro", "W200X15")   # marcado na árvore
    assert j.destaque[:2] == ("membro", "W200X15")
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent, Qt
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    assert all(b["secao"] != "W200X15" for b in m.barras.values()) and len(m.esboco["linhas"]) == 2


def test_menu_da_arvore_tem_excluir_perfil(j, monkeypatch):
    from nucleo.esboco_modelo.membros import membro_estrutural
    m = j.proj.sap
    G.linha(m, PL, (0, 0), (3000, 0))
    membro_estrutural(m, [0], "W250X38.5")
    j.arvore.carregar(m)
    it = next(i for i in j.arvore._todos() if (i.data(0, 0x0100) or ("",))[0] == "membro")
    textos = [x.text() for x in j.arvore.montar_menu(None, it).actions()]
    assert "Excluir perfil (Del)" in textos
    j._arvore_excluir(it.data(0, 0x0100))
    assert not m.barras and len(m.esboco["linhas"]) == 1 and not m.esboco["linhas"][0]["perfil"]


def test_roteiro_da_tesoura_passa_o_mouse_antes_de_cortar():
    """No balão do Cortar, o cursor para sobre a linha (trecho vermelho) antes do clique."""
    from interface.dica_roteiro import MOVER, PASSAR, ROTEIROS, cliques, estado
    r = ROTEIROS["tesoura"]
    assert len(cliques(r)) == 2
    cur, n, clic, _ = estado(r, MOVER + PASSAR / 2)
    assert cur == r.alvos[0] and n == 0 and not clic                     # parado, sem clicar
    assert estado(r, 2 * MOVER + PASSAR - 0.05)[1] == 0                   # ainda não clicou enquanto anda
    assert estado(r, 2 * MOVER + PASSAR + 0.1)[1:3] == (1, True)


def test_shift_marca_varios_perfis_material_e_exclusao(j, monkeypatch):
    """Pedido de 16/dez: Shift (ou Ctrl) marca vários perfis na árvore; o botão direito troca o material de todos ou
    exclui todos (as linhas ficam no esboço)."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from nucleo.esboco_modelo.membros import membro_estrutural
    m = j.proj.sap
    for k, (b, perfil) in enumerate((((3000, 0), "W250X38.5"), ((0, 2000), "W200X15"), ((3000, 2000), "W150X13"))):
        G.linha(m, PL, (0, 0), b)
        membro_estrutural(m, [k], perfil)
    j.arvore.carregar(m)
    its = [i for i in j.arvore._todos() if (i.data(0, 0x0100) or ("",))[0] == "membro"]
    assert len(its) == 3
    for it in its[:2]:
        it.setSelected(True)
    assert len(j.arvore.membros_marcados()) == 2
    j._arvore_escolheu(its[0].data(0, 0x0100))
    assert j.destaque[0] == "membros" and len(j.barras_realcadas()) == 2   # os dois realçados na vista
    textos = [x.text() for x in j.arvore.montar_menu(None, its[0]).actions()]
    assert "Editar material dos 2 perfis…" in textos and "Excluir os 2 perfis (Del)" in textos

    class Mat:
        nome_modelo, biblioteca, nome = "A572Gr50", "Aço", "A572 Gr 50"

        def props(self):
            return None
    alvo = ("membros", tuple(j.arvore.membros_marcados()))
    j.editar_material(alvo, escolher=lambda *a: Mat())
    mats = {m.secoes[m.barras[f]["secao"]].get("Material") for f in m.barras}
    assert len(mats) == 2                                                 # 2 trocados, o 3º ficou como estava
    j.arvore.carregar(m)
    its = [i for i in j.arvore._todos() if (i.data(0, 0x0100) or ("",))[0] == "membro"]
    for it in its[:2]:
        it.setSelected(True)
    j.arvore.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    assert len(m.barras) == 1 and len(m.esboco["linhas"]) == 3


def test_todos_os_icones_tem_animacao(j):
    """16/dez ("não está funcionando a animação…", "crie a animação para todos os ícones"): todo botão do
    CommandManager tem balão animado — roteiro próprio ou o genérico (clica no ícone, painel, ✓)."""
    from PySide6.QtWidgets import QToolButton
    from interface import dica_animada as DA
    from interface.dica_roteiro import ROTEIROS
    sem, quadros = [], 0
    for nome, pg in j.cm.paginas.items():
        for b in pg.findChildren(QToolButton):
            a = b.defaultAction()
            if a is None or not a.text().strip():
                continue
            ch = DA.chave_de(b)
            if not ch:
                sem.append(a.text())
                continue
            tela = DA._Tela(ch, None, a.icon(), a.text())
            for t in (0.3, 1.5, 3.0):
                tela.t = t
                quadros += not tela.grab().toImage().isNull()
    assert not sem and quadros > 200
    assert len(ROTEIROS) >= 60                                    # os de desenho/perfil/cargas/resultados


def test_faixa_de_comandos_compacta(j):
    """16/dez ("tem espaço vazio em baixo… pode ficar mais compacta"): nenhuma coluna com mais de 3 botões
    pequenos (a de 4 esticava todas as abas) e a faixa fica na altura dos botões grandes."""
    from PySide6.QtWidgets import QToolButton, QWidget
    alturas = [pg.sizeHint().height() for pg in j.cm.paginas.values()]
    assert max(alturas) <= 84                                    # antes: 104 (coluna de 4)
    for pg in j.cm.paginas.values():
        for w in pg.findChildren(QWidget):
            if w.parent() is pg and not isinstance(w, QToolButton):
                assert len([b for b in w.findChildren(QToolButton) if b.parent() is w]) <= 3


def test_texto_do_alto_da_vista_quebra_e_nao_passa_do_canto():
    """16/dez: "Modelo sem barras — …" saía cortado e por baixo do ✓ ✗."""
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtGui import QFont, QFontMetrics
    from interface.janela.layout import quebrar_texto
    txt = "Modelo sem barras — desenhe no Esboço (S) e use Membro estrutural, ou crie na aba Barras"
    q = quebrar_texto(txt, 400, 16)
    f = QFont("Arial")
    f.setPixelSize(16)
    fm = QFontMetrics(f)
    assert q.count("\n") >= 1 and q.replace("\n", " ") == txt
    assert all(fm.horizontalAdvance(l) <= 400 for l in q.split("\n"))
    assert quebrar_texto("curto", 400, 16) == "curto"


def test_botoes_da_faixa_nao_sao_espremidos_em_tela_pequena(j):
    """16/dez ("sempre verifique se o texto está sendo cortado"): em 1366 px a aba Resultados espremia os botões
    grandes (cortava "Deslocamentos", "Esforços"…). Agora o botão nunca fica menor que o texto e a aba rola."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QToolButton
    j.resize(1366, 768)
    j.show()
    for nome in j.cm.paginas:
        j.cm.mostrar(nome)
        QApplication.processEvents()
        for b in j.cm.paginas[nome].findChildren(QToolButton):
            if b.isVisible() and b.toolButtonStyle() == Qt.ToolButtonTextUnderIcon:
                assert b.width() >= b.sizeHint().width() - 1, (nome, b.text())
    j.cm.mostrar("6 Resultados")
    QApplication.processEvents()
    rol = j.cm.pilha.currentWidget()
    assert rol.widget() is j.cm.paginas["6 Resultados"]
    assert j.cm.paginas["6 Resultados"].botoes["Deslocamentos"].text() == "Desloca-\nmentos"


def test_arvore_nao_corta_nome_longo(j):
    """16/dez: nome de membro longo na árvore virava "…" — a coluna cresce com o texto (a árvore rola) e a dica
    mostra o nome inteiro."""
    from PySide6.QtWidgets import QHeaderView
    tr = j.arvore
    assert tr.header().sectionResizeMode(0) == QHeaderView.ResizeToContents and not tr.header().stretchLastSection()
    it = tr.topLevelItem(0)
    it.setToolTip(0, "")
    tr._entrou(it)
    assert it.toolTip(0) == it.text(0)
