"""Área como o Membro estrutural (10/dez): clicar nas barras do contorno (ou dentro do painel) e ✓ cria a área."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nucleo import modelador as M  # noqa: E402


def _grade():
    """Retângulo 3 m × 1 m com um nó no meio de cada lado longo (6 barras no contorno) + travessa no meio."""
    m = M.novo_modelo()
    sec = "W200X26.6"
    m.secoes[sec] = M.secao_catalogo(sec, "A36")
    n = {k: M.adicionar_no(m, *p) for k, p in {"a": (0, 0, 0), "b": (1500, 0, 0), "c": (3000, 0, 0),
                                               "d": (3000, 1000, 0), "e": (1500, 1000, 0), "f": (0, 1000, 0)}.items()}
    br = {k: M.adicionar_barra(m, n[i], n[j], sec) for k, (i, j) in
          {"ab": ("a", "b"), "bc": ("b", "c"), "cd": ("c", "d"), "de": ("d", "e"), "ef": ("e", "f"),
           "fa": ("f", "a"), "be": ("b", "e")}.items()}
    return m, n, br


def test_contornos_das_barras_tira_nos_alinhados():
    m, n, br = _grade()
    cs, av = M.contornos_das_barras(m, [br[k] for k in ("ab", "bc", "cd", "de", "ef", "fa")])
    assert not av and len(cs) == 1 and sorted(cs[0]) == sorted([n["a"], n["c"], n["d"], n["f"]])
    cs, av = M.contornos_das_barras(m, [br[k] for k in ("ab", "bc", "cd")])
    assert not cs and "não fecham" in av[0]


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    pj = Projeto.novo(tmp_path)
    w._carregar(pj)
    yield w
    w.modificado = False
    w.close()


def test_pm_area_por_barras_e_por_painel(j):
    m, n, br = _grade()
    j.proj.sap.__dict__.update(m.__dict__)
    j._modelo_mudou()
    j.abrir_pm("area")
    assert j.pm.g_area.isVisible() or not j.isVisible()
    j.pm.definir_selecao([br[k] for k in ("ab", "be", "ef", "fa")])            # painel da esquerda pelas barras
    assert "1 área(s) fechada(s)" in j.pm.lb_area.text()
    j.pm.ck_area_carga.setChecked(True)
    j.pm.cb_padrao.setCurrentText("SC")
    j.pm.sp_area_q.setValue(5.0)
    assert j._pm_ok()
    mm = j.proj.sap
    assert len(mm.areas) == 1 and sorted(next(iter(mm.areas.values()))["nos"]) == sorted([n["a"], n["b"], n["e"], n["f"]])
    assert mm.padroes["SC"].areas[0].q == pytest.approx(5e-3)
    j.abrir_pm("area")                                                         # painel da direita: clique dentro
    j.vista.ren_win.SetSize(1000, 700)
    j.camera("xy")
    j.vista.reset_camera()
    j.vista.render()
    ren = j.vista.renderer
    ren.SetWorldPoint(2250, 500, 0, 1.0)
    ren.WorldToDisplay()
    x, y = ren.GetDisplayPoint()[:2]
    e = j.painel_na_tela(x, y)
    assert e and e[0] == "painel" and sorted(e[1]) == sorted([n["b"], n["c"], n["d"], n["e"]])
    j.pm.alternar(e)
    assert j._pm_ok() and len(mm.areas) == 2
    j.abrir_pm("area")
    j.pm.alternar(e)                                                           # já tem área: avisa, não duplica
    from PySide6.QtWidgets import QMessageBox
    import unittest.mock as um
    with um.patch.object(QMessageBox, "warning") as w:
        assert not j._pm_ok()
        assert "já têm área" in w.call_args[0][2]
    assert len(mm.areas) == 2


def test_pressao_reparte_igual_e_arvore_mostra_forca(j):
    """10/dez: carga de pressão (p × A repartida igualmente entre as barras) e a árvore mostra a força aplicada."""
    m, n, br = _grade()
    j.proj.sap.__dict__.update(m.__dict__)
    j._modelo_mudou()
    j.abrir_carga_clique("dist", "PRESSAO")                                  # 18/dez: painel de cargas
    j.cc_definir_selecao([br["ab"], br["bc"], br["fa"]])                    # 1,5 m; 1,5 m; 1,0 m
    j.pcc.definir("reparte", "pressao")
    j.pcc.definir("valor", 2.0)
    j.pcc.definir("area", 6.0)                                               # F = 12 kN → 4 kN em cada
    assert "<b>12 kN</b>" in j.pcc.lb_sel.text() and "4 kN em cada" in j.pcc.lb_sel.text()
    assert j.cc_aplicar()
    mm = j.proj.sap
    cs = mm.padroes["PRESSAO"].barras
    forcas = [sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) / 1e3 for c in cs]
    assert forcas == pytest.approx([4.0, 4.0, 4.0])
    from interface.estudo import texto_dist
    assert "→ força 4 kN" in texto_dist(mm, cs[0])
    textos = [j.arvore.topLevelItem(i).text(0) for i in range(j.arvore.topLevelItemCount())]
    def todos(it):
        yield it.text(0)
        for k in range(it.childCount()):
            yield from todos(it.child(k))
    tudo = [t for i in range(j.arvore.topLevelItemCount()) for t in todos(j.arvore.topLevelItem(i))]
    assert any("PRESSAO" in t and "ΣFz = -12 kN" in t for t in tudo), textos
    assert any("total 12 kN" in t for t in tudo)
