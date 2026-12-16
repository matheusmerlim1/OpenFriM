"""Link-cinta na interface (16/dez): opção "Cinta (só tração)" no painel do Link, árvore, salvar/abrir, log, tabela
Cintas (Ctrl+T) e rótulo na vista 3D."""
import os

import numpy as np
import pytest

from nucleo import cintas as CI
from nucleo import modelador as M

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.logs = []
    j.log = lambda t: j.logs.append(t)
    yield j
    j.modificado = False
    j.close()


def _pendurado(j, dz=-1500.0):
    """Nó solto 1,5 m abaixo do 1º nó com barra, pendurado nele por uma cinta: carga de 5 kN para baixo."""
    m = j.proj.sap
    j0 = next(iter(m.juntas))
    b = M.adicionar_no(m, *(m.juntas[j0] + [0, 0, dz]))
    return j0, b


def _criar_cinta(j, a, b, fix_idx=0):
    j.abrir_pm("link")
    j.pm.ck_cinta.setChecked(True)
    j.pm.cb_cinta_fix.setCurrentIndex(fix_idx)
    j.pm.alternar(a)
    j.pm.alternar(b)
    assert j._pm_ok()
    (k,) = CI.cintas(j.proj.sap)
    return k


def test_criar_link_como_cinta_pelo_painel(j):
    a, b = _pendurado(j)
    j.abrir_pm("link")
    pm = j.pm
    assert not pm.ck_cinta.isChecked() and not pm.w_cinta.isVisibleTo(pm)
    assert "só trabalha esticada" in pm.ck_cinta.toolTip() and "1 000 kN" in pm.sp_cinta_ea.toolTip()
    pm.ck_cinta.setChecked(True)
    assert pm.w_cinta.isVisibleTo(pm) and not pm.cb_link.isEnabled() and not any(ck.isEnabled() for ck in pm.ck_link)
    assert pm.sp_cinta_ea.value() == pytest.approx(1000.0) and "7:1" in pm.lb_cinta.text()
    pm.sp_cinta_ea.setValue(800.0)
    pm.alternar(a)
    pm.alternar(b)
    assert j._pm_ok()
    m = j.proj.sap
    (k,) = CI.cintas(m)
    assert m.links[k]["cinta"] == {"fixacao": "enforcada", "EA": 800e3} and m.links[k]["prop"] == CI.PROP
    it = j.arvore.item_de(("link", k))
    assert it is not None and "Cinta só tração, enforcada" in it.text(0) and "M = 0,8" in it.toolTip(0)
    assert any("Link-cinta" in t for t in j.logs)
    j.pm.ck_cinta.setChecked(False)                                    # desmarcar devolve os GDL
    assert j.pm.cb_link.isEnabled()


def test_editar_cinta_pela_arvore_e_tirar(j):
    a, b = _pendurado(j)
    k = _criar_cinta(j, a, b)
    j._arvore_editar(("link", k))
    pm = j.pm
    assert pm.ck_cinta.isChecked() and pm.cb_cinta_fix.currentData() == "enforcada"
    pm.cb_cinta_fix.setCurrentIndex(pm.cb_cinta_fix.findData("manilha"))
    assert j._pm_ok()
    (k2,) = CI.cintas(j.proj.sap)
    assert j.proj.sap.links[k2]["cinta"]["fixacao"] == "manilha"
    j._arvore_editar(("link", k2))
    j.pm.ck_cinta.setChecked(False)
    j.pm.cb_link.setCurrentText("Rígido")
    assert j._pm_ok()
    assert not CI.cintas(j.proj.sap) and len(j.proj.sap.links) == 1


def test_cinta_entre_nos_no_mesmo_lugar_nao_aplica(j):
    m = j.proj.sap
    a = next(iter(m.juntas))
    b = M.adicionar_no(m, *(m.juntas[a] + [0, 0, 50.0]))
    m.juntas[b] = np.array(m.juntas[a], float)
    j.abrir_pm("link")
    j.pm.ck_cinta.setChecked(True)
    j.pm.alternar(a)
    j.pm.alternar(b)
    with pytest.raises(ValueError, match="mesmo lugar"):
        j.pm.aplicar()
    assert not m.links


def test_salvar_e_abrir_com_cinta(j, tmp_path):
    from nucleo.projeto import Projeto
    a, b = _pendurado(j)
    k = _criar_cinta(j, a, b, 1)
    arq = j.proj.salvar(tmp_path / "salvo.$2k")
    m2 = Projeto.abrir(arq).sap
    assert m2.links[k]["cinta"] == {"fixacao": "manilha", "EA": 1e6}


def test_resultados_log_tabela_e_rotulo(j):
    from nucleo.grafico import OpcoesGrafico
    m = j.proj.sap
    a, b = _pendurado(j)
    k = _criar_cinta(j, a, b)
    p = next(iter(m.padroes))
    M.carga_nodal(m, p, b, [0, 0, -5000.0, 0, 0, 0])
    j._modelo_mudou()
    j.grafico = OpcoesGrafico(un_forca="kgf")
    rods = [j.proj.rodar(c, "1a", "interno") for c in j.proj.combos]
    j.logs.clear()
    j._rodaram(rods)
    linha = next(t for t in j.logs if t.startswith(f"Cinta {m.nome_link(k)}"))
    assert "kgf" in linha and "Violeta 1 t" in linha                    # 5 kN / 0,8 = 6,25 kN ≤ 9,81 kN
    assert any("protetor de canto" in t for t in j.logs)
    tabs = {t[0]: t for t in j.tabelas_resultados()}
    nome, cols, lin = tabs["Cintas"]
    assert "T k,máx (kgf)" in cols and lin[0][cols.index("Cinta recomendada")] == "Violeta 1 t"
    d = j.mostrar_tabelas()
    nomes = [d.lista.item(i).text() for i in range(d.lista.count())]
    d.lista.setCurrentRow(next(i for i, n in enumerate(nomes) if n.startswith("Cintas")))
    assert d.tabela.rowCount() == 1 and d.tabela.horizontalHeaderItem(9).text() == "Cinta recomendada"
    d.close()
    j.cb_combo.setCurrentText(rods[0].combo)
    assert j._desenhar_links_modelo(j.vista, j.rodada()) == 1
    r = dict(CI.resultados(j.proj)[0])
    assert CI.rotulo_vista(r, j.grafico).endswith("kgf — Violeta 1 t")
    j.desenhar()


def test_textos_do_painel_da_cinta_nao_cortam(j):
    """Texto cortado (pedido 16/dez): no painel do link, o nome da fixação cabe inteiro no combo, a nota quebra a
    linha sem sumir e o painel não passa da largura da área visível."""
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication, QComboBox, QLabel
    j.resize(1400, 800)
    j.show()
    j.abrir_pm("link")
    pm = j.pm
    pm.ck_cinta.setChecked(True)
    QApplication.processEvents()
    for w in pm.w_cinta.findChildren(QLabel):
        if w.text() and w.isVisible():
            assert QFontMetrics(w.font()).boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= \
                w.height() + 1, w.text()
    for cb in pm.w_cinta.findChildren(QComboBox):
        for i in range(cb.count()):
            larg = QFontMetrics(cb.font()).horizontalAdvance(cb.itemText(i)) + 30
            assert larg <= cb.width(), (cb.itemText(i), cb.width())
    ck = pm.ck_cinta
    assert ck.width() >= QFontMetrics(ck.font()).horizontalAdvance(ck.text())
    assert pm.sp_cinta_ea.width() >= QFontMetrics(pm.sp_cinta_ea.font()).horizontalAdvance("1000000 kN")
