"""Andaime na interface (continuação de test_andaime_ui — dividido na rodada 55 de organização, 389 linhas): feature
na árvore (editar/excluir), Delete no tubo clicado, texto do painel, torre sobre o andaime, cor do tubo clicado e
prévia do Incluir tubo. Os testes são os mesmos, movidos sem mudança; os auxiliares vêm de test_andaime_ui."""
import pytest

from nucleo import esboco as S
from testes.test_andaime_ui import _andaime, _barra, _cliques, _no
from testes.test_chapas import app, j  # noqa: F401


def test_feature_na_arvore_editar_e_excluir(j, monkeypatch):
    """Pedido de 15/dez: depois de criado, o Andaime fica na árvore da esquerda (como no FeatureManager) — duplo clique
    abre a configuração de novo, Del exclui com as barras."""
    m = j.proj.sap
    _andaime(j, monkeypatch)                                                  # a árvore se atualiza sozinha
    its = [it for it in j.arvore._todos() if it.data(0, 0x0100) == ("trelica", "Andaime-1")]
    assert len(its) == 1 and its[0].text(0).startswith("Andaime-1") and "62 barra(s)" in its[0].text(0)
    j.esb.ferr_solda = None
    j.arvore._duplo(its[0], 0)                                                # duplo clique: abre o PropertyManager
    assert j.esb.ferr_solda == "andaime" and j.esb._fs["editar"] == "Andaime-1"
    j.esb.pfs.definir("altura", 6000.0)
    j.esb.aplicar_solda()
    t = S.esboco_do_modelo(m)["trelicas"][0]
    assert t["altura"] == 6000.0 and max(c[2] for c in m.juntas.values()) == 6000.0
    j._arvore_excluir(("trelica", "Andaime-1"))                               # Del
    assert not S.esboco_do_modelo(m)["trelicas"] and not m.barras
    j.arvore.carregar(m)
    assert not [it for it in j.arvore._todos() if (it.data(0, 0x0100) or ("",))[0] == "trelica"]
    j.desfazer()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"]) == 1


def test_editando_andaime_clique_no_tubo_e_delete_tira(j, monkeypatch):
    """Pedido de 15/dez: com o andaime aberto para editar, clicar numa linha (tubo) e apertar Delete tira o tubo."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [], [t["barras"][0], t["barras"][5]])
    assert j.esb.clique_trelica(0, 0) and j.esb._fs["editar"] == "Andaime-1"   # 1º clique: abre a feature
    assert j.esb.clique_trelica(0, 0)                                           # 2º: marca o tubo
    alvo = t["barras"][5]
    assert alvo in j.esb._fs["tubos_sel"] and "Delete tira" in j.esb.pfs.lb_sel.text()
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    assert len(t["barras"]) == 61 and len(m.barras) == 61 and j.esb.ferr_solda == "andaime"   # continua editando
    j.esb.pfs.definir("altura", 4000.0)
    j.esb.aplicar_solda()                                                       # ✓ refaz: o tubo continua fora
    assert len(S.esboco_do_modelo(m)["trelicas"][0]["barras"]) == 61
    j.desfazer()
    j.desfazer()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["barras"]) == 62


def test_painel_do_andaime_nao_corta_o_texto(j, monkeypatch):
    """Pedido de 15/dez: o PropertyManager do Andaime (listas longas) cortava o texto à direita."""
    from PySide6.QtWidgets import QApplication
    j.resize(1400, 800)
    j.show()
    _andaime(j, monkeypatch)
    j.ac_andaime.trigger()
    QApplication.processEvents()
    pfs = j.esb.pfs
    assert pfs.minimumSizeHint().width() < 520                                  # antes as listas passavam de 700


def test_torre_sobre_o_andaime_usando_o_topo_como_base(j, monkeypatch):
    """Pedido de 15/dez: Torre (ou Andaime) clicando num tubo do topo de um andaime — o contorno do topo vira a base
    e a torre sobe dali, presa nos nós do andaime, sem apoio novo; Esc antes do ✓ não deixa linhas sobrando."""
    import numpy as np
    from nucleo import andaime as A
    m = j.proj.sap
    t = _andaime(j, monkeypatch)                                               # 7,5 × 1,2 × 4 m
    topo = next(f for f in t["barras"] if m.juntas[m.barras[f]["i"]][2] == m.juntas[m.barras[f]["j"]][2] == 4000)
    cantos = A.contorno_barras(m, topo)
    assert len(cantos) == 4 and {tuple(c) for c in cantos} == {(x, y, 4000.0) for x in (0.0, 7500.0)
                                                                 for y in (0.0, 1200.0)}
    e = S.esboco_do_modelo(m)
    n_linhas, n_apoios = len(e["linhas"]), len(m.restricoes)
    j.ac_torre.trigger()
    _cliques(j, monkeypatch, [], [topo])
    assert j.esb.clique_trelica(0, 0) and len(e["linhas"]) == n_linhas + 4
    j.esb.fechar_solda()                                                       # Esc: a base copiada sai
    assert len(e["linhas"]) == n_linhas
    j.ac_torre.trigger()
    _cliques(j, monkeypatch, [], [topo])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("altura", 3000.0)
    j.esb.pfs.definir("painel", 1500.0)
    assert j.esb.pfs.valores()["apoio"] == "nenhum" and j.esb.segmentos_previa()
    j.canto._ok()
    torre = next(x for x in e["trelicas"] if x["tipo"] == "torre")
    zs = [m.juntas[m.barras[f][q]][2] for f in torre["barras"] for q in ("i", "j")]
    assert min(zs) == 4000.0 and max(zs) == 7000.0 and len(m.restricoes) == n_apoios   # sobe do topo, sem apoio novo
    pes = {n for n, c in m.juntas.items() if c[2] == 4000.0}
    assert all(any(np.allclose(m.juntas[n], c) for n in pes) for c in cantos)  # mesmos nós do andaime (ligada)
    assert len([n for n, c in m.juntas.items() if np.allclose(c, cantos[0])]) == 1


def test_tubo_clicado_muda_de_cor(j, monkeypatch):
    """Pedido de 16/dez: a barra clicada no Ajustar tubo muda de cor (azul, mais grossa) em vez de só ganhar a
    bolinha; tirando a seleção ou fechando a ferramenta, volta ao normal."""
    m = j.proj.sap
    _andaime(j, monkeypatch)
    f = _barra(m, (0, 0, 0), (0, 0, 2000))
    j.ac_tubo.trigger()
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)
    atores = j.vista.renderer.actors
    assert "solda_barras" in atores and "solda_sel" not in atores
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)                                                   # clique de novo tira
    assert "solda_barras" not in j.vista.renderer.actors
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)
    j.esb.fechar_solda()
    j.desenhar()
    assert "solda_barras" not in j.vista.renderer.actors


def test_incluir_tubo_mostra_o_tubo_antes_do_ok(j, monkeypatch):
    """Pedido de 16/dez: no Incluir tubo, com os dois pontos dados, a vista mostra o tubo que vai entrar (cilindro com o
    Ø do PropertyManager quando Estrutura: perfis está ligado; senão, a linha); some ao aplicar."""
    m = j.proj.sap
    _andaime(j, monkeypatch)
    j.ck_perfis.setChecked(True)
    j.ac_incluir_tubo.trigger()
    _cliques(j, monkeypatch, [], [_no(m, (0, 0, 2000)), _no(m, (2500, 1200, 2000))])
    j.esb.clique_tubo(0, 0)
    assert "tubo_novo" not in j.vista.renderer.actors                         # um ponto só: ainda não
    j.esb.clique_tubo(0, 0)
    ator = j.vista.renderer.actors["tubo_novo"]
    b = ator.GetBounds()
    assert b[5] - b[4] == pytest.approx(48.3, abs=2)                          # cilindro Ø48,3 deitado em Z = 2000
    j.ck_perfis.setChecked(False)
    j.desenhar()
    assert "tubo_novo" in j.vista.renderer.actors
    j.esb.aplicar_solda()
    j.desenhar()
    assert "tubo_novo" not in j.vista.renderer.actors
    j.ck_perfis.setChecked(True)          # a janela é compartilhada: não deixar o perfil 3D desligado p/ outros testes

