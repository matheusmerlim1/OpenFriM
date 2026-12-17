"""Mão francesa na interface (pedido de 17/dez): botão próprio na aba 3 Treliça e pau de carga, braço por linha do
esboço / nó / digitado, prévia que acompanha os valores (feixes, pendurais, transversais, repetição), campos que
só valem em certas opções desabilitados, ✓ cria com abraçadeiras, Ctrl+Z, clicar num tubo abre a feature, árvore e
nenhum texto do painel cortado nos temas claro e escuro (prints em OPENFRIM_FOTO_DIR, se definido)."""
import os

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import mao_francesa as MF
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401


def _abrir(j):
    j.ac_mao.trigger()
    assert j.esb.ferr_solda == MF.TIPO and "mf_n_viga" in j.esb.pfs.campos


def _ok(j):
    j.canto._ok()
    return S.esboco_do_modelo(j.proj.sap)["trelicas"][-1]


def test_botao_na_aba_e_icone(j):
    b = j.cm.paginas["3 Treliça e pau de carga"].botoes
    assert "Mão francesa" in b and b["Mão francesa"].text() in ("Mão francesa", "Mão\nfrancesa")
    assert not j.ac_mao.icon().isNull()


def test_digitado_previa_campos_e_criar(j):
    """Sem clicar nada: origem/direção do painel. A prévia acompanha quantidade, pendurais e transversais; ✓ cria
    com as abraçadeiras e Ctrl+Z desfaz."""
    m = j.proj.sap
    _abrir(j)
    e = j.esb
    for k, v in (("mf_comp", 2000.0), ("mf_qtd", 3), ("mf_dist", 1500.0), ("mf_transv", 1)):
        e.pfs.definir(k, v)
    assert MF.resumo(e.segmentos_previa()) == {"viga": 3, "diagonal": 3, "pendural": 3, "transversal": 1}
    e.pfs.definir("mf_pendurais", 2)
    assert MF.resumo(e.segmentos_previa())["pendural"] == 6
    txt = e.pfs.lb_sel.text()
    assert "3 mão(s) francesa(s)" in txt and "braço 2000 mm" in txt and "6 pendural" in txt
    cs = e.pfs.campos
    assert cs["mf_altura"].isEnabled() and not cs["mf_angulo"].isEnabled() and not cs["mf_largura"].isEnabled()
    e.pfs.definir("mf_modo", "angulo")
    e.pfs.definir("mf_faces", "duas")
    assert cs["mf_angulo"].isEnabled() and not cs["mf_altura"].isEnabled() and cs["mf_largura"].isEnabled()
    assert "6 mão(s) francesa(s)" in e.pfs.lb_sel.text()
    e.pfs.definir("mf_pend_pos", "5000")                        # fora do braço: o texto avisa, a prévia some
    assert "pendural fora" in e.pfs.lb_sel.text() and not e.segmentos_previa()
    e.pfs.definir("mf_pend_pos", "")
    j.desenhar()
    assert "trelica_previa" in j.vista.renderer.actors
    t = _ok(j)
    assert t["tipo"] == MF.TIPO and t["mf_qtd"] == 3 and t["mf_faces"] == "duas" and t["afastados"] is True
    assert sum(LT.eh_ligacao(m, f) for f in t["barras"]) == 2 * (3 * (2 * 2 + 1) + 3)
    j.desfazer()
    assert not S.esboco_do_modelo(j.proj.sap)["trelicas"]


def test_braco_pela_linha_tubo_abre_e_arvore(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 3000), (1800, 0, 3000))
    _abrir(j)
    _cliques(j, monkeypatch, [0])
    assert j.esb.clique_trelica(0, 0)
    assert not j.esb.pfs.campos["mf_ox"].isEnabled() and "1800 mm" in j.esb.pfs.lb_sel.text()
    t = _ok(j)
    assert t["linhas"] == [e["linhas"][0]["id"]] and max(c[0] for c in m.juntas.values()) == pytest.approx(1800)
    j.ac_trelica.trigger()                                      # outra ferramenta, clique num tubo da mão francesa
    _cliques(j, monkeypatch, [], [t["barras"][2]])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == MF.TIPO and j.esb._fs["editar"] == t["nome"]
    j.esb.pfs.definir("mf_qtd", 1)
    j.esb.aplicar_solda()
    assert sum(1 for a, b, p in MF.segmentos(t, e["linhas"][0]) if p == "viga") == 1
    its = [it for it in j.arvore._todos() if it.data(0, 0x0100) == ("trelica", t["nome"])]
    assert len(its) == 1 and not its[0].icon(0).isNull()
    j.esb.ferr_solda = None
    j.arvore._duplo(its[0], 0)                                  # duplo clique na árvore: abre a mão francesa
    assert j.esb.ferr_solda == MF.TIPO and j.esb._fs["editar"] == t["nome"]


def test_raiz_num_no(j, monkeypatch):
    from nucleo import modelador as M
    m = j.proj.sap
    n = M.adicionar_no(m, 500.0, 200.0, 4000.0)
    _abrir(j)
    _cliques(j, monkeypatch, [None], [None, n])
    assert j.esb.clique_trelica(0, 0)
    v = j.esb.pfs.valores()
    assert (v["mf_ox"], v["mf_oy"], v["mf_oz"]) == (500.0, 200.0, 4000.0) and "nó" in j.esb.pfs.lb_sel.text()
    t = _ok(j)
    assert any(np.allclose(c, (500, 200, 4000)) for c in m.juntas.values()) and not t["linhas"]


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_nenhum_texto_do_painel_cortado(j, tema):
    """Rótulos quebram linha (nada cortado), campos com a largura mínima, nos temas claro e escuro."""
    from PySide6.QtWidgets import QApplication, QLabel
    antes = j.tema
    j.definir_tema(tema)
    try:
        _sem_corte(j, tema)
    finally:
        j.definir_tema(antes)                                   # o tema fica salvo na configuração: volta


def _sem_corte(j, tema):
    from PySide6.QtWidgets import QApplication, QLabel
    j.resize(1366, 768)
    j.show()
    _abrir(j)
    QApplication.processEvents()
    pfs = j.esb.pfs
    for lb in pfs.findChildren(QLabel):
        if lb.isVisible() and lb.text():
            assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
    for w in pfs.campos.values():
        assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
    bt = j.cm.paginas["3 Treliça e pau de carga"].botoes["Mão francesa"]
    assert bt.width() >= bt.sizeHint().width() - 1
    pasta = os.environ.get("OPENFRIM_FOTO_DIR")
    if pasta:
        j.cm.mostrar("3 Treliça e pau de carga") if hasattr(j.cm, "mostrar") else None
        QApplication.processEvents()
        j.grab().save(os.path.join(pasta, f"mao_francesa_{tema}.png"))
