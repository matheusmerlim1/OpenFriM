"""Interface como o SOLIDWORKS (pedido de 09/dez): CommandManager com abas na ordem do trabalho (Esboço → Perfil →
Fixações e cargas → Análise e ajustes), árvore do modelo (planos com as linhas do esboço, membros estruturais com
perfil/alinhamento — clique realça, duplo clique edita), alinhamento do perfil e canto ✓ ✗ sem caixa (ícones na vista)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402

from nucleo import esboco as S  # noqa: E402
from nucleo import esboco_geo as G  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XZ = "Plano XZ (Y = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    j.resize(1400, 900)
    yield j
    j.modificado = False
    j.close()


def _portico(j):
    m = j.proj.sap
    pl = S.plano_base("XZ")
    for a, b in (((0, 0), (0, 3000)), ((0, 3000), (4000, 3000)), ((4000, 3000), (4000, 0))):
        G.linha(m, pl, a, b)
    return m


def test_command_manager_abas_na_ordem_do_trabalho(j):
    assert list(j.cm.paginas) == ["1 Esboço", "2 Perfil", "3 Fixações e cargas", "4 Análise e ajustes",
                                  "5 Resultados", "6 Referência"]
    assert j.cm.abas.shape() == QtWidgets.QTabBar.RoundedSouth                 # abas embaixo, como no SOLIDWORKS
    esb = j.cm.paginas["1 Esboço"].botoes
    assert {"Esboço", "Linha", "Retângulo", "Círculo", "Aparar", "Cota inteligente", "Relações"} <= set(esb)
    assert esb["Retângulo"].menu() is not None                                 # variantes no ▾
    assert [a.text() for a in esb["Retângulo"].menu().actions()] == ["Retângulo", "Retângulo pelo centro",
                                                                      "Retângulo por 3 pontos"]
    # atalhos valem com qualquer aba aberta (as ações estão na janela)
    atalhos = {a.shortcut().toString() for a in j.actions()}
    assert {"S", "L", "R", "D", "T", "M", "F5", "F6"} <= atalhos
    j.cm.mostrar("4 Análise e ajustes")
    j._acoes_cm["Linha de centro"].trigger()                                   # clicou na ferramenta: pede o plano
    assert not j.esb.ativo and j.esb.escolhendo == "linha_centro" and j.cm.atual() == "1 Esboço"
    j.arvore.escolheu.emit(("plano", XZ))                                       # clicou no plano da árvore: entra
    assert j.esb.ativo and j.esb.ferramenta == "linha_centro" and j.esb.plano.nome == XZ
    j.esb.sair(True)
    j._acoes_cm["Membro estrutural"].trigger()
    assert j.esb.membro and j.cm.atual() == "2 Perfil"


def _atores_canto(j):
    return {n for n in ("canto_ok", "canto_x", "canto_dica") if n in j.vista.renderer.actors}


def test_canto_confirmacao_sem_caixa_desenhado_na_vista(j):
    """Regressão (09/dez): o ✓ ✗ era um QWidget nativo sobre o VTK → caixa preta. Agora são ícones 2D da própria vista,
    esmaecidos e sem fundo, ancorados no canto superior direito; com o mouse em cima ficam fortes e clicáveis."""
    from interface.esboco_ui import CantoConfirmacao
    c = j.canto
    assert not isinstance(c, QtWidgets.QWidget)                                # nada de janela por cima da vista
    j.esb.entrar(plano=XZ)
    assert c.modo == "esboco" and _atores_canto(j) == {"canto_ok", "canto_x"}
    at = j.vista.renderer.actors["canto_x"]
    assert at.GetProperty().GetOpacity() == pytest.approx(CantoConfirmacao.OPACO)
    pos = at.GetPositionCoordinate()
    assert pos.GetCoordinateSystemAsString() == "Normalized Viewport" and pos.GetValue()[:2] == (1.0, 1.0)
    for tam in ((1000, 700), (600, 400)):                                      # acompanha o tamanho da vista
        w, h = tam
        assert c.icone_em(w - c.MARGEM - c.TAM / 2, h - c.MARGEM - c.TAM / 2, tam) == "x"
        xo = w - c.MARGEM - c.TAM - c.ESPACO - c.TAM / 2
        assert c.icone_em(xo, h - c.MARGEM - c.TAM / 2, tam) == "ok"
        assert c.icone_em(w / 2, h / 2, tam) is None
    w, h = j.vista.renderer.GetSize()
    assert c.passar(w - c.MARGEM - c.TAM / 2, h - c.MARGEM - c.TAM / 2)         # hover: forte e com dica
    assert j.vista.renderer.actors["canto_x"].GetProperty().GetOpacity() == 1.0 and "canto_dica" in _atores_canto(j)
    j.desenhar()                                                               # redesenho mantém os ícones
    assert {"canto_ok", "canto_x"} <= _atores_canto(j)
    xo = w - c.MARGEM - c.TAM - c.ESPACO - c.TAM / 2
    assert c.clicar(xo, h - c.MARGEM - c.TAM / 2)                              # ✓ sai do esboço
    assert not j.esb.ativo and c.modo is None and not _atores_canto(j)


def test_arvore_mostra_planos_com_as_linhas_e_edita_no_duplo_clique(j):
    m = _portico(j)
    j.arvore.carregar(m)
    it = j.arvore.item_de(("plano", XZ))
    assert it is not None and "3 linha(s)" in it.text(0) and it.childCount() == 3
    for nome in ("Plano XY (Z = 0)", "Plano YZ (X = 0)"):                       # os 3 planos sempre, como Top/Front/Right
        assert j.arvore.item_de(("plano", nome)) is not None
    j.arvore.escolheu.emit(("plano", XZ))                                       # clique: realça plano e linhas
    assert j.destaque == ("plano", XZ)
    j.arvore.editar.emit(("plano", XZ))                                         # duplo clique: edita o esboço
    assert j.esb.ativo and j.esb.plano.nome == XZ
    j.esb.sair(True)
    lid = m.esboco["linhas"][1]["id"]
    j.arvore.editar.emit(("linha", XZ, lid))                                    # duplo clique numa linha: já selecionada
    assert j.esb.ativo and j.esb.sel == [1]
    j.esb.sair(True)


def test_membro_com_alinhamento_aparece_na_arvore_e_reabre_para_editar(j):
    m = _portico(j)
    e = j.esb
    e.selecionar([1])
    e.abrir_membro("W250X32.7")
    e._membro_sel([1])
    e.pmb.seletor.escolher(8)                                                   # topo da mesa na linha
    e.pmb.sp_ang.setValue(90)
    j.desenhar()                                                                # prévia 3D do perfil sem erro
    r = e.aplicar_membro()
    assert r["novas"] and all(m.barras[f]["cardinal"] == 8 and m.barras[f]["ang"] == 90 for f in r["novas"])
    j.arvore.carregar(m)
    ch = ("membro", "W250X32.7", 8, 90.0)
    it = j.arvore.item_de(ch)
    assert it is not None and "Topo (meio)" in it.text(0) and "90°" in it.text(0)
    j.arvore.escolheu.emit(ch)
    j.arvore.editar.emit(ch)                                                    # editar: abre com as linhas e o alinhamento
    assert e.membro and e.pmb.seletor.cardinal == 8 and e.pmb.sp_ang.value() == 90
    assert len(e.sel) == 1 and np.allclose(e.linhas[e.sel[0]]["a"][2], 3000)
    e.pmb.seletor.escolher(2)
    e.aplicar_membro()
    assert all(b["cardinal"] == 2 for b in m.barras.values())


def test_perfis_3d_na_vista(j):
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7", cardinal=8)
    j.cb_vista.setCurrentText("Modelo (seções)")
    n0 = len(j.vista.renderer.actors)
    j.ck_perfis.setChecked(False)
    j.desenhar()
    sem = len(j.vista.renderer.actors)
    j.ck_perfis.setChecked(True)
    j.desenhar()
    assert len(j.vista.renderer.actors) == sem + 2 and n0 >= 0                 # sólido + arestas por perfil


def test_seletor_de_insercao_clicavel(app):
    from PySide6.QtCore import QPointF
    from interface.perfil_ui import SeletorInsercao
    s = SeletorInsercao()
    s.resize(200, 200)
    vistos = []
    s.mudou.connect(vistos.append)
    _, pts, tela = s._geo()
    alvo = tela(pts[9])
    assert s._mais_perto(QPointF(alvo.x() + 2, alvo.y())) == 9
    s.escolher(9)
    assert vistos == [9] and s.cardinal == 9
    s.definir(ang=90)
    _, pts, tela = s._geo()
    assert abs(tela(pts[8]).x() - 100) > 30                                      # girou: o "topo" foi para o lado
    s.grab()                                                                     # pinta sem erro


def test_figura_de_utilizacao_na_aba_analise(j, tmp_path, monkeypatch):
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    assert "Figura de utilização" in j.cm.paginas["5 Resultados"].botoes
    # regressão (09/dez): verificar / comparar normas ficam com o resultado (aba 5), não na aba 4
    assert {"Verificar norma", "Comparar normas…"} <= set(j.cm.paginas["5 Resultados"].botoes)
    assert not {"Verificar norma", "Comparar normas…", "Figura de utilização"} & set(
        j.cm.paginas["4 Análise e ajustes"].botoes)
    monkeypatch.setattr("interface.app.QMessageBox.information", lambda *a, **k: None)
    assert j.figura_utilizacao() is None                                       # sem verificação: avisa e não faz
    j.aisc = {f: {"razao": u, "metodo": "ASD", "norma": "AISC 360-16", "secao": "W250X32.7", "combo": "C1",
                  "eq": "H1-1a"} for f, u in zip(m.barras, (0.41, 0.95, 1.2))}
    arq = j.figura_utilizacao(str(tmp_path / "u.png"), mostrar=True)
    from pathlib import Path
    assert Path(arq).exists() and j.figuras[-1][0] == arq and "AISC 360-16" in j.figuras[-1][1]
    j.figura_utilizacao(str(tmp_path / "u.png"))                               # de novo: não duplica no relatório
    assert sum(f[0] == arq for f in j.figuras) == 1
    j._dlg_fig.close()


def test_dialogo_da_figura_escolhe_os_detalhes(j, tmp_path):
    from interface.figura_ui import DialogoFigura
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    fs = list(m.barras)
    m.grupos["Topo"] = [fs[1]]
    U = dict(zip(fs, (0.41, 0.95, 1.2)))
    j._modelo_mudou()
    j._sem_camera = True
    j.desenhar()
    d = DialogoFigura(j, m, U, None, j.barras_na_tela, fs[0])
    assert d.add_grupo("Topo") and d.add_caixa((-1, 1, -1, 3001), "XZ") and d.add_tela()
    assert not d.add_caixa((9e5, 9e5 + 1, 0, 1), "XZ") and "Nenhuma" in d.lb_aviso.text()
    d.bt_sel.click()
    vs = d.vistas()
    assert [v["titulo"] for v in vs] == ["Planta geral", "Detalhe – Topo", "Detalhe", "Detalhe – região da vista",
                                         f"Detalhe – barra {fs[0]}"]
    assert vs[1]["barras"] == [fs[1]] and vs[2]["barras"] == [fs[0]] and set(vs[3]["barras"]) == set(fs)
    d.cb_plano.setCurrentIndex(2)                                               # Elevação XZ para todas
    d.ck_geral.setChecked(False)
    assert all(v["plano"] == "XZ" for v in d.vistas()) and len(d.vistas()) == 4
    j.aisc = {f: {"razao": u, "metodo": "ASD", "norma": "AISC 360-16"} for f, u in U.items()}
    arq = j.figura_utilizacao(str(tmp_path / "u.png"), vistas=d.vistas())
    from pathlib import Path
    assert Path(arq).exists()


def test_barra_de_vista_heads_up_no_alto_da_vista(j):
    """Prints do SW 2023 (09/dez): ícones de vista no alto, no centro da área gráfica; abas dos painéis no alto;
    no esboço nada escrito no alto da vista."""
    from interface import barra_vista as B
    _portico(j)
    j._modelo_mudou()
    j.desenhar()
    nomes = set(j.vista.renderer.actors)
    assert {f"hud_{c}" for c, _, _ in B.BOTOES} <= nomes
    pos = j.vista.renderer.actors["hud_iso"].GetPositionCoordinate()
    assert pos.GetValue()[:2] == (0.5, 1.0)
    w, h = j.vista.renderer.GetSize()
    cx, cy = B.centros()["xz"]
    assert j.hud.passar(w / 2 + cx, h + cy) and "hud_dica" in j.vista.renderer.actors
    assert j.hud.clicar(w / 2 + cx, h + cy) and j.nome_vista() == "*Frontal"
    cam = j.vista.camera_position
    cx, cy = B.centros()["ajustar"]
    assert j.hud.clicar(w / 2 + cx, h + cy)                                    # ajustar mantém a direção
    import numpy as np
    d0 = np.subtract(cam[0], cam[1]); d1 = np.subtract(j.vista.camera_position[0], j.vista.camera_position[1])
    assert np.allclose(d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1))
    assert j.tabPosition(Qt.LeftDockWidgetArea) == QtWidgets.QTabWidget.North
    j.esb.entrar(plano=XZ)
    j.desenhar()
    textos = [a.GetInput() for a in j.vista.renderer.actors.values() if hasattr(a, "GetInput")]
    assert not any(t and "Modelo sem barras" in t for t in textos)
    j.esb.sair(True)


def test_comeca_com_peca_nova_e_planos_na_arvore(app):
    """Regressão (09/dez, print do usuário): sem arquivo a árvore ficava vazia. Como o SW, abre uma peça nova com os
    planos principais prontos para escolher, sem marcar como modificado."""
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        assert j.proj is not None and not j.modificado
        textos = [j.arvore.topLevelItem(i).text(0) for i in range(j.arvore.topLevelItemCount())]
        for p in ("Plano XY", "Plano XZ", "Plano YZ"):
            assert any(p in t for t in textos), textos
    finally:
        j.close()


def test_alca_esconde_e_mostra_o_painel_da_esquerda(j):
    """Alça na borda da árvore (como a do SW): clique esconde, clique de novo mostra."""
    assert not j.esquerda_escondida()
    j.bt_alca.click()
    assert j.esquerda_escondida() and j.bt_alca.text() == "▸"
    j.bt_alca.click()
    assert not j.esquerda_escondida() and j.bt_alca.text() == "◂"


def test_print_da_janela_nao_cobre_a_alca(j, tmp_path):
    """Regressão (09/dez): o print colava a vista 3D sobre o widget central inteiro e apagava a alça do painel."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    j.show()
    QtWidgets.QApplication.processEvents()
    arq = j.print_janela(str(tmp_path / "p.png"))
    img = QImage(arq)
    esc = img.width() / j.width()
    b = j.bt_alca
    c = b.mapTo(j, QPoint(b.width() // 2, b.height() // 2))
    cor = img.pixelColor(int(c.x() * esc), int(c.y() * esc))
    assert (cor.red(), cor.green(), cor.blue()) != (255, 255, 255)           # o botão da alça, não o fundo da vista


def test_cabecalho_fica_abaixo_da_barra_de_vista(j):
    """Regressão (09/dez, print da análise): o texto do alto ("Razão AISC…") ficava por cima da barra de vista."""
    _portico(j)
    j._modelo_mudou()
    j.desenhar()
    from interface import barra_vista as B
    at = j.vista.renderer.actors["cabecalho"]
    assert at.GetInput().strip()
    w, h = j.vista.renderer.GetSize()
    topo_px = at.GetPositionCoordinate().GetValue()[1] * h                     # topo do texto (justificado no alto)
    assert topo_px <= h - B.TOPO - B.TAM                                       # abaixo dos ícones da barra
    j.esb.entrar(plano=XZ)
    j.desenhar()
    assert "cabecalho" not in j.vista.renderer.actors                          # no esboço não há texto no alto
    j.esb.sair(True)


def test_perfil_3d_com_arestas_e_selecao_em_contraste(j, tmp_path):
    """Pedido (09/dez): "não dá pra ver as dimensões do perfil" e "contraste ao selecionar um perfil". Faces com
    normais separadas nas quinas + arestas escuras; a barra selecionada vira sólido azul claro e o resto esmaece."""
    from interface.perfil_ui import COR_SEL_SOLIDO, desenhar_solido, malha_modelo
    from nucleo import modelador as M
    m = j.proj.sap
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000))]
    f1 = M.adicionar_barra(m, n[0], n[1], "W")
    f2 = M.adicionar_barra(m, n[1], n[2], "W")
    malha = malha_modelo(m, [f1])
    import pyvista as pv
    pl = pv.Plotter(off_screen=True)
    desenhar_solido(pl, malha, "orange", nome="t")
    assert {"t", "t_arestas"} <= set(pl.renderer.actors)
    ar = pl.renderer.actors["t_arestas"].GetMapper().GetInput()
    assert ar.GetNumberOfCells() >= 12                                          # contorno do I nas pontas + quinas
    sol = pl.renderer.actors["t"].GetMapper().GetInput()
    assert sol.GetNumberOfPoints() > malha.n_points                             # normais separadas nas quinas
    pl.close()
    j._modelo_mudou()
    j.ck_perfis.setChecked(True)
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.selecionar(f2)
    assert j.barras_realcadas() == {f2}
    j.desenhar()
    at = j.vista.renderer.actors
    assert "perfil_sel" in at and "perfil_sel_arestas" in at
    cor = at["perfil_sel"].GetProperty().GetColor()
    assert np.allclose(cor, pv.Color(COR_SEL_SOLIDO).float_rgb, atol=0.01)
    assert at["perfil_0"].GetProperty().GetOpacity() == pytest.approx(j.OPACO_NAO_SEL)


def test_membro_estrutural_com_material_escolhido(j):
    """Pedido (09/dez): material como no SW — botão Material… abre a biblioteca, escolhe, OK."""
    from nucleo import materiais as MT
    m = _portico(j)
    j.esb.abrir_membro("W250X32.7")
    pmb = j.esb.pmb
    assert pmb.material() == "A36" and "Fy 250" in pmb.lb_material.text()
    a572 = next(x for x in MT.PROPRIOS if x.nome == "ASTM A572 Gr 50")
    vistos = []
    assert pmb.escolher_material(lambda pai, atual, tit: (vistos.append(atual), a572)[1]) is a572
    assert vistos == ["A36"] and pmb.material() == "A572Gr50" and "Fy 345" in pmb.lb_material.text()
    j.esb._membro_sel([0, 1, 2])
    r = j.esb.aplicar_membro()
    assert r["secao"] == "W250X32.7" and m.secoes["W250X32.7"]["Material"] == "A572Gr50"
    j.esb.abrir_membro("W250X32.7")                                            # reabrindo: o material dele
    assert j.esb.pmb.material() == "A572Gr50"
    j.esb.fechar_membro()


def test_editar_material_pela_arvore(j):
    """Botão direito no membro › Editar material… → diálogo → OK troca o material das barras dele."""
    from nucleo import materiais as MT
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    j._modelo_mudou()
    ch = next(j.arvore.topLevelItem(i).child(0).data(0, Qt.UserRole) for i in range(j.arvore.topLevelItemCount())
              if j.arvore.topLevelItem(i).data(0, Qt.UserRole) == ("grupo_pecas",))
    assert ch[0] == "membro"
    s355 = next(x for x in MT.PROPRIOS if x.nome_modelo == "S355")
    novas = j.editar_material(ch, escolher=lambda pai, atual, tit: s355 if atual == "A36" else None)
    assert set(novas.values()) == {"W250X32.7-S355"} and m.materiais["S355"]["Fy"] == 355
    assert {b["secao"] for b in m.barras.values()} == {"W250X32.7-S355"}
    assert j.editar_material(("grupo_pecas",), escolher=lambda *a: None) is None   # Cancelar: nada muda


def test_editar_perfil_no_membro_estrutural(j):
    """Pedido (09/dez): editar o perfil (dimensões) e recalcular as propriedades — botão Editar… do Membro."""
    m = _portico(j)
    j.esb.abrir_membro("W250X32.7")
    pmb = j.esb.pmb
    vistos = []

    def editar(pai, sec, nome, mat, cat, gama):
        from nucleo import perfil_editavel as E
        vistos.append(nome)
        return "W250-ALTO", E.secao("W250-ALTO", mat, "I", dict(d=300, bf=146, tf=9.14, tw=6.1, r=8))
    assert pmb.editar_perfil(editar) == "W250-ALTO"
    assert vistos == ["W250X32.7"] and pmb.cb_perfil.currentText() == "W250-ALTO"
    assert m.secoes["W250-ALTO"]["t3"] == 300
    j.esb._membro_sel([0, 1, 2])
    r = j.esb.aplicar_membro()
    assert r["secao"] == "W250-ALTO"
    assert {m.barras[f]["secao"] for f in m.barras} == {"W250-ALTO"}
    j.esb.fechar_membro()


def test_editar_perfil_pela_arvore(j):
    """Botão direito no membro › Editar perfil… → seção nova com as propriedades recalculadas nas barras dele."""
    from nucleo import perfil_editavel as E
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    j._modelo_mudou()
    ch = next(j.arvore.topLevelItem(i).child(0).data(0, Qt.UserRole) for i in range(j.arvore.topLevelItemCount())
              if j.arvore.topLevelItem(i).data(0, Qt.UserRole) == ("grupo_pecas",))
    novo = j.editar_perfil(ch, editar=lambda pai, sec, nome, mat, cat, gama: (
        f"{nome}-ED", E.secao(f"{nome}-ED", mat, "I", dict(d=250, bf=200, tf=12, tw=8, r=10))))
    assert novo == "W250X32.7-ED"
    assert {b["secao"] for b in m.barras.values()} == {"W250X32.7-ED"}
    assert m.secoes[novo]["t2"] == 200 and m.secoes[novo]["I22"] > m.secoes["W250X32.7"]["I22"]
    assert j.editar_perfil(ch, editar=lambda *a: None) is None                    # Cancelar: nada muda


def test_fixacao_mostra_previa_do_apoio(j):
    """Pedido (09/dez): ao fixar o ponto, a vista mostra como fica a fixação (o "pezinho"), mudando com o tipo."""
    import pyvista as pv
    from interface.simbolos_apoio import COR_PREVIA
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    j._modelo_mudou()
    no = min(m.juntas, key=lambda k: (m.juntas[k][2], m.juntas[k][0]))         # pé do pilar
    j.abrir_pm("fixacao")
    j.pm.definir_selecao([no])
    at = j.vista.renderer.actors
    assert "previa_apoio" in at and "previa_apoio_hachura" in at               # engaste: base hachurada
    assert np.allclose(at["previa_apoio"].GetProperty().GetColor(), pv.Color(COR_PREVIA).float_rgb, atol=0.01)
    n_eng = at["previa_apoio"].GetMapper().GetInput().GetNumberOfPoints()
    j.pm.cb_apoio.setCurrentText("Rolete Z")                                    # troca o tipo: a prévia muda
    at = j.vista.renderer.actors
    assert at["previa_apoio"].GetMapper().GetInput().GetNumberOfPoints() != n_eng
    assert "previa_apoio_hachura" in at                                         # rolete: chão hachurado + contornos
    z = at["previa_apoio"].GetBounds()
    assert z[5] <= m.juntas[no][2] + 1e-6                                       # todo embaixo do nó
    assert j._pm_ok()
    assert "previa_apoio" not in j.vista.renderer.actors and "apoios" in j.vista.renderer.actors
    j.abrir_pm("fixacao", editando=("fixacao", no))                            # editando: só a prévia no nó
    assert "previa_apoio" in j.vista.renderer.actors and "apoios" not in j.vista.renderer.actors
    j.fechar_pm()


def test_membro_previa_3d_acompanha_tipo_e_tamanho(j):
    """Pedido (09/dez): no Membro estrutural, trocar o tipo ou o tamanho do perfil muda a imagem 3D na hora."""
    _portico(j)
    j.esb.abrir_membro("W250X32.7")
    pmb = j.esb.pmb
    j.esb._membro_sel([1])                                                       # a viga

    def caixa():
        a = j.vista.renderer.actors.get("previa_perfil")
        assert a is not None
        b = a.GetBounds()
        return round(b[1] - b[0], 1), round(b[3] - b[2], 1), round(b[5] - b[4], 1)
    c0 = caixa()
    pmb.cb_perfil.setCurrentText("W610X101")                                     # tamanho
    c1 = caixa()
    assert c1 != c0 and max(c1) >= max(c0)
    tipos = [pmb.cb_tipo.itemText(i) for i in range(pmb.cb_tipo.count())]
    outro = next(t for t in tipos if t != pmb.cb_tipo.currentText())
    pmb.cb_tipo.setCurrentText(outro)                                            # tipo
    assert caixa() != c1
    normas = [pmb.cb_norma.itemText(i) for i in range(pmb.cb_norma.count())]
    n2 = next(n for n in normas if n not in (pmb.cb_norma.currentText(), "No modelo"))
    c2 = caixa()
    pmb.cb_norma.setCurrentText(n2)                                              # norma
    assert pmb.seletor.secao.get("SectionName") == pmb.cb_perfil.currentText() or caixa() != c2
    j.esb.fechar_membro()


def test_membro_previa_nao_fica_escondida_pelo_perfil_antigo(j):
    """Linha que já é membro, perfil trocado por um menor: o sólido antigo some enquanto a prévia está à mostra."""
    m = _portico(j)
    j.esb.abrir_membro("W610X101")
    j.esb._membro_sel([1])
    j.esb.aplicar_membro()
    j.cb_vista.setCurrentText("Modelo (seções)")
    viga = set(j.esb.barras_em_previa()) if j.esb.membro else set()
    j.esb.abrir_membro("W610X101")
    j.esb._membro_sel([1])
    viga = j.esb.barras_em_previa()
    assert viga and all(m.barras[f]["secao"] == "W610X101" for f in viga)
    j.esb.pmb.cb_perfil.setCurrentText("W150X13")
    at = j.vista.renderer.actors
    prev = at["previa_perfil"].GetBounds()
    assert prev[5] - prev[4] < 200                                             # W150 na prévia
    for k, a in at.items():                                                    # nenhum sólido do modelo na viga
        if k.startswith("perfil_") and not k.endswith("_arestas"):
            b = a.GetBounds()
            assert not (b[4] > 2600 and b[5] < 3400 and b[1] - b[0] > 3000), k
    j.esb.fechar_membro()
    assert j.esb.barras_em_previa() == set()


def test_fixacao_em_linha_e_pontos_realcados(j, monkeypatch):
    """Pedido (09/dez): fixar a LINHA (como a aresta no SOLIDWORKS), não só o ponto; os pontos aparecem realçados."""
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    j._modelo_mudou()
    j.abrir_pm("fixacao")
    at = j.vista.renderer.actors
    assert "pontos_fixacao" in at                                              # todos os nós como pontos
    viga = next(f for f, b in m.barras.items()
                if abs(m.juntas[b["i"]][2] - 3000) < 1 and abs(m.juntas[b["j"]][2] - 3000) < 1)
    # clique longe dos nós, em cima da barra → a linha inteira
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: None if alvo == "nos" else viga)
    assert j.entidade_pm(10, 10) == ("barra", viga)
    j.pm.alternar(j.entidade_pm(10, 10))
    b = m.barras[viga]
    assert j.pm.nos_selecionados() == [b["i"], b["j"]]
    assert "Linha (barra" in j.pm.lista.item(0).text()
    assert viga in j.barras_realcadas()
    assert "previa_apoio" in j.vista.renderer.actors                           # prévia nas duas pontas
    j.pm.cb_apoio.setCurrentText("Rótula (fixo)")
    assert j._pm_ok()
    from nucleo.modelador import APOIOS
    assert m.restricoes[b["i"]] == APOIOS["Rótula (fixo)"] == m.restricoes[b["j"]]
    monkeypatch.undo()


def test_fixacao_realca_o_que_esta_sob_o_cursor(j):
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    j._modelo_mudou()
    j.abrir_pm("fixacao")
    no = next(iter(m.juntas))
    j._pm_sob = no
    j.desenhar()
    assert "sob_cursor" in j.vista.renderer.actors
    j._pm_sob = ("barra", next(iter(m.barras)))
    j.desenhar()
    assert {"sob_cursor", "sob_cursor_pontas"} <= set(j.vista.renderer.actors)
    j.fechar_pm()
    assert j._pm_sob is None and "sob_cursor" not in j.vista.renderer.actors


def test_alca_esconde_e_mostra_o_painel_da_direita(j):
    """Pedido (09/dez): a alça também do lado direito (entre a vista e o painel Modelo)."""
    j.show()
    QtWidgets.QApplication.processEvents()
    b = j.bt_alca_direita
    assert not j.direita_escondida() and b.text() == "▸"
    vi = j.vista.interactor
    assert b.mapTo(j, b.rect().center()).x() > vi.mapTo(j, vi.rect().topRight()).x()      # à direita da vista
    b.click()
    assert j.direita_escondida() and b.text() == "◂" and not j.ac_direita.isChecked()
    b.click()
    assert not j.direita_escondida() and b.text() == "▸" and j.ac_direita.isChecked()
    j.ac_direita.setChecked(False)                                              # Ctrl+Shift+R: a alça acompanha
    assert b.text() == "◂"
    j.ac_direita.setChecked(True)


def test_verificar_norma_pergunta_a_norma_antes(j, monkeypatch):
    """Pedido (09/dez): ao clicar em Verificar norma, escolhe primeiro a norma e depois verifica."""
    from interface.comparar_ui import DialogoVerificar
    from nucleo.normas import metodo_do_modelo, norma_do_modelo
    m = j.proj.sap
    d = DialogoVerificar(j, m)
    assert d.norma() == norma_do_modelo(m) and d.metodo() == metodo_do_modelo(m)
    d.escolher("NBR 8800:2008")
    assert d.norma() == "NBR 8800:2008" and "NBR 8800" in d.lb_nota.text()
    assert [d.cb_metodo.itemText(i) for i in range(d.cb_metodo.count())] != ["ASD", "LRFD"]
    d.escolher("AISC 360-16", "LRFD")
    assert (d.norma(), d.metodo()) == ("AISC 360-16", "LRFD")
    rodou = []
    monkeypatch.setattr(j, "_pode_rodar", lambda: True)
    monkeypatch.setattr(j, "_em_segundo_plano", lambda *a: rodou.append(a))
    j.verificar(escolher=lambda pai, sap: None)                                  # Cancelar: não verifica
    assert not rodou
    j.verificar(escolher=lambda pai, sap: ("DNV-OS-C101 (LRFD)", None))
    assert norma_do_modelo(m) == "DNV-OS-C101 (LRFD)" and len(rodou) == 1
    assert j.editor.cb_norma.currentText() == "DNV-OS-C101 (LRFD)"               # a aba Norma acompanha
    j.verificar(escolher=lambda pai, sap: ("AISC 360-16", "LRFD"))
    assert norma_do_modelo(m) == "AISC 360-16" and m.preferencias_aco["Provision"] == "LRFD" and len(rodou) == 2


def _rodado(j, tmp_path):
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    S.linhas_das_barras(j.proj.sap)
    j.cb_combo.setCurrentText("C1")
    j.cb_motor.setCurrentIndex(1)
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    assert j.mostrando_resultado() and j.esb.linhas


def test_resultado_na_tela_esconde_o_esboco(j, tmp_path):
    """Pedido de 09/dez: com o resultado na tela só aparece o que foi modelado, sem as linhas do esboço."""
    import pyvista as pv
    _rodado(j, tmp_path)
    chamadas = []
    orig = pv.line_segments_from_points
    pv.line_segments_from_points = lambda P: (chamadas.append(len(P)), orig(P))[1]
    try:
        j.esb.desenhar(j.vista)
    finally:
        pv.line_segments_from_points = orig
    assert not chamadas
    j.cb_vista.setCurrentText("Modelo (seções)")                               # no modelo o esboço volta
    assert not j.mostrando_resultado()


def test_membro_estrutural_depois_da_analise(j, tmp_path):
    """Bug de 09/dez: depois de rodar, Membro estrutural abria por baixo da deformada — volta à vista do modelo
    e o clique nas linhas escolhe a linha."""
    _rodado(j, tmp_path)
    j.esb.abrir_membro()
    assert j.esb.membro and j.cb_vista.currentText() == "Modelo (seções)" and not j.mostrando_resultado()
    ln = j.esb.linhas[0]
    r = j.vista.renderer
    r.SetWorldPoint(*((ln["a"] + ln["b"]) / 2), 1)
    r.WorldToDisplay()
    x, y, _ = r.GetDisplayPoint()
    j.esb.clique(x, y)
    assert j.esb.sel == [0]
    j.esb.fechar_membro()
    j.cb_vista.setCurrentText("Deformada")
    j.abrir_pm("fixacao")                                                       # fixações também voltam ao modelo
    assert j.cb_vista.currentText() == "Modelo (seções)"
    j.fechar_pm()


def test_importar_peca_soldada_do_solidworks(j, tmp_path, monkeypatch):
    """Pedido de 09/dez: ler a peça do SOLIDWORKS com as linhas, o perfil e o material de cada membro."""
    from nucleo import sw_com
    from testes.test_leitor_sw import I, U, _corte
    pts = [([0, 0, 0], [0, 0, 3000]), ([0, 0, 3000], [4000, 0, 3000])]
    dados = {"arquivo": str(tmp_path / "Portico.SLDPRT"), "material": "",
             "membros": [{"recurso": "Membro1", "perfil": "I200", "segs": I,
                          "barras": [{"a": a, "b": b, "corte": _corte(I, a, b, 90.0)} for a, b in pts[:1]]},
                         {"recurso": "Membro2", "perfil": "U200X75", "segs": U,
                          "barras": [{"a": a, "b": b, "corte": _corte(U, a, b, 0.0, 8)} for a, b in pts[1:]]}]}
    chamadas = []
    monkeypatch.setattr(sw_com, "disponivel", lambda: True)
    monkeypatch.setattr(sw_com, "ler_peca", lambda arq, pid=None, log=None: (chamadas.append(arq), dados)[1])
    monkeypatch.setattr(j, "_em_segundo_plano", lambda func, fim, *a, **k: fim(func(*a, **k)))
    j.abrir(str(tmp_path / "Portico.SLDPRT"))                                   # Abrir aceita .sldprt
    m = j.proj.sap
    assert chamadas and len(m.barras) == 2 and set(m.secoes) == {"I200", "U200X75"}
    assert j.proj.arquivo.name == "Portico.$2k" and j.modificado
    col = next(b for b in m.barras.values() if b["secao"] == "I200")
    assert col["ang"] == pytest.approx(90.0, abs=0.2)
    viga = next(b for b in m.barras.values() if b["secao"] == "U200X75")
    assert viga["cardinal"] == 8
    assert len(S.esboco_do_modelo(m)["linhas"]) == 2
    j.desenhar()                                                                # perfis 3D pelo contorno lido
    n = len(m.barras)
    j.importar_sw(str(tmp_path / "Outra.SLDPRT"))                               # importar: soma ao modelo aberto
    assert len(m.barras) == n and j.proj.sap is m                               # mesmas linhas: nada duplicado
    assert len(S.esboco_do_modelo(m)["linhas"]) == 2
