"""Interface como o SOLIDWORKS (continuação): perfil 3D, membro estrutural com material e prévia, editar perfil
e material pela árvore, fixações com prévia/realce e alça da direita (verificação, resultado e importar peça
soldada: test_interface_sw_membro_analise)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402

from nucleo import esboco as S  # noqa: E402

XZ = "Plano XZ (Y = 0)"
from testes.test_interface_solidworks import _portico, app, j  # noqa: E402,F401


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
    m.secoes["W2"] = M.secao_catalogo("W250X32.7", "A36")
    n3 = M.adicionar_no(m, 4000, 0, 0)
    M.adicionar_barra(m, n[2], n3, "W2")                                        # outro perfil: fica apagado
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
    assert j.barras_realcadas() == {f2}                         # clique marca só a barra clicada (fd0723b, 16/dez)
    j.desenhar()
    at = j.vista.renderer.actors
    assert "perfil_sel" in at and "perfil_sel_arestas" in at
    cor = at["perfil_sel"].GetProperty().GetColor()
    assert np.allclose(cor, pv.Color(COR_SEL_SOLIDO).float_rgb, atol=0.01)
    nsel = [k for k in at if k.startswith("perfil_") and k[7:].isdigit()]
    assert nsel and at[nsel[0]].GetProperty().GetOpacity() == pytest.approx(j.OPACO_NAO_SEL)


def test_membro_estrutural_com_material_escolhido(j):
    """Pedido (09/dez): material como no SW — botão Material… abre a biblioteca, escolhe, OK."""
    from nucleo import materiais as MT
    m = _portico(j)
    j.esb.abrir_membro("W250X32.7")
    pmb = j.esb.pmb
    assert pmb.material() == "A36" and "Fy 248.2" in pmb.lb_material.text()          # A36 do SAP: 36 ksi
    a572 = next(x for x in MT.PROPRIOS if x.nome == "ASTM A572 Gr 50")
    vistos = []
    assert pmb.escolher_material(lambda pai, atual, tit: (vistos.append(atual), a572)[1]) is a572
    assert vistos == ["A36"] and pmb.material() == "A572Gr50" and "Fy 344.7" in pmb.lb_material.text()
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
    j.abrir_carga_clique("apoio")                                              # botão Fixação (painel de cargas)
    j.cc_definir_selecao([no])
    at = j.vista.renderer.actors
    assert "previa_apoio" in at                                                # estilo SAP2000: arame (09/dez)
    assert np.allclose(at["previa_apoio"].GetProperty().GetColor(), pv.Color(COR_PREVIA).float_rgb, atol=0.01)
    n_eng = at["previa_apoio"].GetMapper().GetInput().GetNumberOfPoints()
    j.pcc.definir("apoio", "Rolete Z")                                         # troca o tipo: a prévia muda
    at = j.vista.renderer.actors
    assert at["previa_apoio"].GetMapper().GetInput().GetNumberOfPoints() != n_eng
    z = at["previa_apoio"].GetBounds()
    assert z[5] <= m.juntas[no][2] + 1e-6                                       # todo embaixo do nó
    assert j.cc_aplicar()
    assert "previa_apoio" not in j.vista.renderer.actors and "apoios" in j.vista.renderer.actors
    j.abrir_carga_clique(editando=("fixacao", no))                             # editando: só a prévia no nó
    assert "previa_apoio" in j.vista.renderer.actors and "apoios" not in j.vista.renderer.actors
    assert j.pcc.valores()["apoio"] == "Rolete Z"
    j.cc_fechar()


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
    j.abrir_carga_clique("apoio")
    at = j.vista.renderer.actors
    assert "pontos_fixacao" in at                                              # todos os nós como pontos
    viga = next(f for f, b in m.barras.items()
                if abs(m.juntas[b["i"]][2] - 3000) < 1 and abs(m.juntas[b["j"]][2] - 3000) < 1)
    # clique longe dos nós, em cima da barra → a linha inteira (as duas pontas)
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: None if alvo == "nos" else viga)
    assert j.cc_entidade(10, 10) == ("barra", viga)
    j.cc_apertou(10, 10, False)
    j.cc_soltou(10, 10)
    b = m.barras[viga]
    assert j.cc_sel == [b["i"], b["j"]]
    assert "2 nó(s)" in j.pcc.lb_sel.text()
    assert "previa_apoio" in j.vista.renderer.actors                           # prévia nas duas pontas
    j.cc_alternar(("barra", viga))                                             # clicar de novo na linha tira as duas
    assert j.cc_sel == []
    j.cc_alternar(("barra", viga))
    j.pcc.definir("apoio", "Rótula (fixo)")
    assert j.cc_aplicar()
    from nucleo.modelador import APOIOS
    assert m.restricoes[b["i"]] == APOIOS["Rótula (fixo)"] == m.restricoes[b["j"]]
    monkeypatch.undo()


def test_fixacao_realca_o_que_esta_sob_o_cursor(j):
    m = _portico(j)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    j._modelo_mudou()
    j.abrir_carga_clique("apoio")
    no = next(iter(m.juntas))
    t = j._cc_tela()[no]
    j.cc_moveu(*t)                                                             # o mouse passa sobre o nó
    assert j._pm_sob == no and "sob_cursor" in j.vista.renderer.actors
    j._pm_sob = ("barra", next(iter(m.barras)))
    j.desenhar()
    assert {"sob_cursor", "sob_cursor_pontas"} <= set(j.vista.renderer.actors)
    j.cc_fechar()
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
