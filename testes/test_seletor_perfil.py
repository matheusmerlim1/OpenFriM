"""Seletor de perfil Tipo › Norma/família › tamanho (pedido de 18/dez: "escolher se é tubo, cantoneira, aí sim as
subcategorias"): tipos certos, paramétricos da treliça no tipo certo, seções do modelo, ordem crescente, setText
posiciona os 3 combos, nome livre aceito, sinal uma vez; painel da Treliça e Combinar com o seletor (Cantoneira ›
L 1.1/2"x1/8" gera a mesma treliça), nenhum texto cortado (print em OPENFRIM_FOTO_DIR, se definido)."""
import os

from interface import seletor_grupos as G
from interface.seletor_perfil import SeletorPerfil
from nucleo import esboco as S
from nucleo import trelica_perfis as TP
from testes.test_chapas import app, j  # noqa: F401

L1 = 'L 1.1/2"x1/8"'
U3 = 'U 3"x1.1/2"x1/8"'


def test_grupos_por_tipo_parametricos_e_ordem(app):  # noqa: F811
    g = G.grupos_por_tipo()
    assert list(g)[:4] == [G.TUBO, G.CAIXAO, G.L, G.L2]
    assert L1 in g[G.L][G.PARAM] and U3 in g[G.U][G.PARAM] and "SHS 50x3" in g[G.CAIXAO][G.PARAM]
    assert all(n.startswith("2L ") for n in g[G.L2][G.PARAM]) and "TUBO 48.3x3.2" in g[G.TUBO][G.PARAM]
    assert "CHATA 50x6" in g[G.CHATA][G.PARAM] and 'BARRA 1/2"' in g[G.BARRA][G.PARAM]
    for tipo, fams in g.items():                                   # tudo paramétrico válido e no tipo certo
        for n in fams.get(G.PARAM, []):
            assert G.DA_FAMILIA[TP.parametrico(n)[0]] == tipo, n
    ls = g[G.L][G.PARAM]
    d = [TP.parametrico(n)[1]["d"] for n in ls]
    assert d == sorted(d)                                           # tamanho crescente
    assert "W (AISC)" in g[G.I] and "W250X32.7" in g[G.I]["W (AISC)"]
    assert all("AISC" in f for f in list(g[G.I])[:4])               # AISC primeiro, as do SOLIDWORKS no fim
    assert G.pol(1.5) == '1.1/2"' and G.pol(0.125) == '1/8"' and G.pol(3) == '3"'


def test_secoes_do_modelo_no_tipo_delas(app):  # noqa: F811
    class M:
        secoes = {"PERFIL-SW-1": {"Shape": "Angle", "t3": 50, "Area": 480},
                  "U 76.2x38.1x3.175": {"Shape": "Channel", "t3": 76.2, "Area": 450}}
    g = G.grupos_por_tipo(M())
    assert g[G.L][G.NO_MODELO] == ["PERFIL-SW-1"] and list(g[G.L])[0] == G.NO_MODELO
    sel = SeletorPerfil(g)
    sel.setText("U 76.2x38.1x3.175")                                # canônico do paramétrico: tipo U, paramétrico
    assert (sel.cb_grupo.currentText(), sel.cb_sub.currentText()) == (G.U, G.PARAM)
    assert sel.text() == "U 76.2x38.1x3.175"
    sel.setText("PERFIL-SW-1")                                      # importado do SOLIDWORKS: No modelo
    assert (sel.cb_grupo.currentText(), sel.cb_sub.currentText()) == (G.L, G.NO_MODELO)


def test_settext_posiciona_digitar_livre_e_sinal_uma_vez(app):  # noqa: F811
    sel = SeletorPerfil(G.grupos_por_tipo(), "Pipe50STD")
    vistos = []
    sel.textChanged.connect(vistos.append)
    sel.setText(L1)
    assert (sel.cb_grupo.currentText(), sel.cb_sub.currentText(), sel.text()) == (G.L, G.PARAM, L1)
    assert vistos == [L1]
    sel.setText(L1)                                                 # mesmo nome: sem sinal
    assert vistos == [L1]
    sel.setText("w250x32.7")                                        # maiúsculas como no catálogo
    assert sel.text() == "W250X32.7" and sel.cb_grupo.currentText() == G.I and len(vistos) == 2
    sel.cb_grupo.setCurrentText(G.U)                                # trocou o tipo: 1º tamanho do U, 1 sinal
    assert sel.cb_sub.currentText() == G.PARAM and sel.text() == sel.perfis_da_lista()[0] and len(vistos) == 3
    sel.cb_sub.setCurrentText("C (AISC)")
    assert sel.text().startswith("C") and len(vistos) == 4
    sel.setText('L 2.3/4"x3/16"')                                   # paramétrico fora da lista: família L
    assert sel.cb_grupo.currentText() == G.L and sel.text() == 'L 2.3/4"x3/16"'
    sel.setText("NOME-QUALQUER")                                    # nome livre: só o texto
    assert sel.text() == "NOME-QUALQUER" and sel.isEditable() and sel.findText(L1) >= 0
    sel.cb_perfil.setEditText("SHS 40x3")                           # digitado
    assert vistos[-1] == "SHS 40x3"


def _abrir(j, monkeypatch, modo="trelica"):
    e = S.esboco_do_modelo(j.proj.sap)
    if not e.get("linhas"):
        S.nova_linha(e, (0, 0, 0), (3000, 0, 0))
    j.ac_trelica.trigger()
    monkeypatch.setattr(j.esb, "linha_na_tela", lambda x, y, tol_px=10.0: 0)
    assert j.esb.clique_trelica(0, 0)
    return j.esb


def test_trelica_escolhe_cantoneira_pelos_combos(j, monkeypatch):
    esb = _abrir(j, monkeypatch)
    cs = esb.pfs.campos
    for p in ("banzo", "montante", "diagonal", "planta"):
        assert isinstance(cs[f"p_{p}"], SeletorPerfil)
    for k, v in dict(tubos=2, h0=300.0, painel=500.0, padrao="warren_m", pontas="nenhuma").items():
        esb.pfs.definir(k, v)
    w = cs["p_banzo"]
    w.cb_grupo.setCurrentText(G.U)                                  # Tipo › Norma › tamanho, pelos combos
    w.cb_sub.setCurrentText(G.PARAM)
    w.cb_perfil.setCurrentText(U3)
    for p in ("montante", "diagonal"):
        w = cs[f"p_{p}"]
        w.cb_grupo.setCurrentText(G.L)
        w.cb_sub.setCurrentText(G.PARAM)
        w.cb_perfil.setCurrentText(L1)
    assert esb.pfs.valores()["p_montante"] == L1
    esb.campos_trelica()
    assert cs["g_banzo"].isEnabled() and cs["i_banzo"].isEnabled()  # U: orientação e ponto no nó
    assert esb.recarregar()
    m = j.proj.sap
    (t,) = S.esboco_do_modelo(m)["trelicas"]
    assert {m.barras[f]["secao"] for f in t["barras"]} == {"U 76.2x38.1x3.175", "L 38.1x38.1x3.175"}
    j.canto._ok()
    j.ac_trelica.trigger()                                          # reabre: o seletor volta no perfil dela
    assert esb.clique_trelica(0, 0)
    w = esb.pfs.campos["p_montante"]
    assert w.text() == t["p_montante"] and w.cb_grupo.currentText() == G.L
    esb.cancelar_pm("solda")


def test_combinar_mostra_o_tipo_reconhecido(j):
    from testes.test_trelica_combinar import CASO_B, soltar
    from nucleo import trelica3d as T3
    m = j.proj.sap
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (1500, 0, 0))
    fs = soltar(m, T3.nova(m, "linha", [ln["id"]], painel=500.0, padrao="warren_m", pontas="nenhuma", **CASO_B))
    j.esb.iniciar_combinar(fs)
    w = j.esb.pfs.campos["p_banzo"]
    assert isinstance(w, SeletorPerfil) and w.text() == "U 76.2x38.1x3.175" and w.cb_grupo.currentText() == G.U
    assert j.esb.pfs.campos["p_diagonal"].cb_grupo.currentText() == G.L
    j.esb.cancelar_pm("solda")


def test_sem_texto_cortado_no_painel(j, monkeypatch):
    from PySide6.QtWidgets import QApplication, QComboBox
    j.resize(1366, 768)
    j.show()
    esb = _abrir(j, monkeypatch)
    esb.pfs.definir("p_banzo", U3)
    esb.pfs.definir("p_montante", L1)
    QApplication.processEvents()
    for w in (esb.pfs.campos[f"p_{p}"] for p in ("banzo", "montante")):
        for cb in w.findChildren(QComboBox):
            assert cb.width() >= cb.minimumSizeHint().width() - 1
            assert cb.view().minimumWidth() >= 240                 # a lista aberta mostra o nome inteiro
    pasta = os.environ.get("OPENFRIM_FOTO_DIR")
    if pasta:
        pfs = esb.pfs
        pfs.resize(380, pfs.sizeHint().height())
        QApplication.processEvents()
        pfs.grab().save(os.path.join(pasta, "seletor_perfil_trelica.png"))
    esb.cancelar_pm("solda")
