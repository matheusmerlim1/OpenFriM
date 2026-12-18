"""Combinar em treliça na interface (pedido de 18/dez): botão da aba 3, botão direito na vista e na árvore abrem o
PAINEL DA TRELIÇA preenchido com o que foi reconhecido nas barras (prévia sobre as barras originais); clique põe/tira
barra; ✓ cria a Treliça editável (reabre no painel da Treliça); Ctrl+Z desfaz a combinação inteira; o que não é
treliça é recusado sem criar nada; nenhum texto do painel cortado."""
from PySide6.QtWidgets import QApplication, QLabel

from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo.arvore_modelo import chave_membro
from testes.test_chapas import app, j  # noqa: F401
from testes.test_trelica_combinar import CASO_B, soltar

BASE = dict(painel=500.0, padrao="warren_m", pontas="nenhuma")


def _soltas(j, **par):
    m = j.proj.sap
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (1500, 0, 0))
    t = T3.nova(m, "linha", [ln["id"]], **{**BASE, **par})
    return soltar(m, t)


def test_botao_cliques_previa_combinar_e_desfazer(j, monkeypatch):
    m = j.proj.sap
    fs = _soltas(j, **CASO_B)
    j.ac_combinar.trigger()                                    # sem seleção: painel aberto, esperando os cliques
    esb = j.esb
    assert esb.ferr_solda == "combinar" and "clique nas barras" in esb.pfs.lb_sel.text()
    fila = list(fs)
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, tipo: fila.pop(0) if tipo == "barras" else None)
    for _ in fs[:-1]:
        assert esb.clique_trelica(0, 0)
    assert "não é uma treliça regular" in esb.pfs.lb_sel.text() and not esb.segmentos_previa()
    assert esb.clique_trelica(0, 0)                            # a última barra: reconhece
    v = esb.pfs.valores()
    assert int(v["tubos"]) == 2 and v["p_banzo"] == "U 76.2x38.1x3.175" and v["padrao"] == "warren_m"
    assert "plana de 2 banzos" in esb.pfs.lb_sel.text() and len(esb.segmentos_previa()) > 0
    j.desenhar()
    assert "trelica_previa" in j.vista.actors and "trelica_perfis" in j.vista.actors
    assert esb.aplicar_solda()
    (t,) = T3.lista(S.esboco_do_modelo(m))
    assert t["nome"] == "Treliça-1" and set(t["barras"]) == set(m.barras) and esb.ferr_solda is None
    assert len(t["barras"]) == len(fs)
    j.ac_trelica.trigger()                                     # editável no painel da Treliça
    monkeypatch.setattr(esb, "linha_na_tela", lambda x, y, tol_px=10.0: next(
        k for k, ln in enumerate(esb.linhas) if ln["id"] == t["linhas"][0]))
    assert esb.clique_trelica(0, 0) and esb.pfs.valores()["p_diagonal"] == t["p_diagonal"]
    esb.cancelar_pm("solda")
    j.desfazer()                                               # Ctrl+Z: as barras soltas voltam
    assert not T3.lista(S.esboco_do_modelo(j.proj.sap)) and set(fs) <= set(j.proj.sap.barras)


def test_arvore_e_botao_direito_preenchem_a_escolha(j):
    m = j.proj.sap
    fs = _soltas(j, **CASO_B)
    chaves = sorted({("membro",) + chave_membro(m, f) for f in fs})
    j._arvore_acao("combinar", ("membros", tuple(chaves)))
    assert sorted(j.esb._fs["barras"]) == sorted(fs) and j.esb._fs.get("reconhecida")
    j.esb.cancelar_pm("solda")
    mn = j.menu_barra(fs[0])
    ac = next(a for a in mn.actions() if a.text() == "Combinar em treliça…")
    ac.trigger()
    assert sorted(j.esb._fs["barras"]) == sorted(fs) and j.esb._fs.get("reconhecida")
    assert j.esb.recarregar()                                  # Recarregar: o painel passa a editar a Treliça-1
    assert j.esb.ferr_solda == "trelica" and j.esb._fs.get("editar") == "Treliça-1"
    j.canto._ok()
    t = T3.lista(S.esboco_do_modelo(m))[0]
    assert not any(a.text() == "Combinar em treliça…" for a in j.menu_barra(t["barras"][0]).actions())


def test_nao_trelica_nao_cria_nada(j):
    m = j.proj.sap
    fs = _soltas(j, **CASO_B)
    n = len(m.barras)
    j.esb.iniciar_combinar(fs[:2])
    assert "não é uma treliça regular" in j.esb.pfs.lb_sel.text()
    assert not j.esb.aplicar_solda() and len(m.barras) == n and not T3.lista(S.esboco_do_modelo(m))
    j.esb.cancelar_pm("solda")


def test_painel_sem_texto_cortado(j):
    j.resize(1366, 768)
    j.show()
    fs = _soltas(j, **CASO_B)
    j.esb.iniciar_combinar(fs)
    QApplication.processEvents()
    pfs = j.esb.pfs
    for lb in pfs.findChildren(QLabel):
        if lb.isVisible() and lb.text():
            assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
            if lb.wordWrap():
                assert lb.height() >= lb.heightForWidth(lb.width()) - 1, lb.text()
    j.esb.cancelar_pm("solda")
