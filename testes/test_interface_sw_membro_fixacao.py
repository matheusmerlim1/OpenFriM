"""Interface como o SOLIDWORKS (continuação): perfil 3D, membro estrutural com material e prévia, editar perfil
e material pela árvore, fixações com prévia/realce, alça da direita, verificação, resultado e importar peça soldada."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402

from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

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


def test_verificar_norma_com_varias_marcadas_compara(j, monkeypatch):
    """Pedido (15/dez): clicar em mais de uma norma no Verificar norma → compara as normas marcadas."""
    from interface.comparar_ui import DialogoVerificar
    d = DialogoVerificar(j, j.proj.sap)
    assert len(d.normas()) == 1 and d.bt_ok.text() == "Verificar"
    d.escolher("AISC 360-16")
    d.lista.item(next(i for i in range(d.lista.count()) if d.lista.item(i).data(0x0100) == "NBR 8800:2008")
                 ).setSelected(True)                                           # 2º clique marca outra
    assert d.normas() == ["AISC 360-16", "NBR 8800:2008"] and d.bt_ok.text() == "Comparar 2 normas"
    assert not d.cb_metodo.isEnabled() and d.resposta() == (["AISC 360-16", "NBR 8800:2008"], None)
    d.lista.clearSelection()
    assert not d.bt_ok.isEnabled()
    chamou = []
    monkeypatch.setattr(j, "_pode_rodar", lambda: True)
    monkeypatch.setattr(j, "comparar_normas", lambda ns, fonte="norma", **k: chamou.append((ns, fonte)))
    j.verificar(escolher=lambda pai, sap: (["AISC 360-16", "NBR 8800:2008"], None))
    assert chamou == [(["AISC 360-16", "NBR 8800:2008"], "norma")]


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
    j.abrir_carga_clique("apoio")                                              # fixações também voltam ao modelo
    assert j.cb_vista.currentText() == "Modelo (seções)"
    j.cc_fechar()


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
