"""Andaime envolvendo objeto na interface (pedido de 17/dez): opção "Forma" do botão Andaime troca o painel (sem botão
duplicado), eixo por linha do esboço / barra (coluna) / nó / digitado, prévia que acompanha os valores, objeto
central na vista, ✓ cria com abraçadeiras, clicar num tubo abre a feature e nenhum texto do painel cortado."""
import numpy as np
import pytest

from nucleo import andaime_envolve as AV
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401


def _abrir(j):
    """Andaime → Forma "Em volta de um objeto" → o painel troca (depois do sinal do combo)."""
    from PySide6.QtWidgets import QApplication
    j.ac_andaime.trigger()
    assert j.esb.ferr_solda == "andaime" and j.esb.pfs.valores()["forma"] == "grade"
    j.esb.pfs.definir("forma", AV.TIPO)
    QApplication.processEvents()
    assert j.esb.ferr_solda == AV.TIPO and j.esb.pfs.valores()["forma"] == AV.TIPO


def _ok(j):
    j.canto._ok()
    return S.esboco_do_modelo(j.proj.sap)["trelicas"][-1]


def test_forma_troca_o_painel_e_volta(j):
    from PySide6.QtWidgets import QApplication
    _abrir(j)
    j.esb.pfs.definir("forma", "grade")
    QApplication.processEvents()
    assert j.esb.ferr_solda == "andaime" and "vao_c" in j.esb.pfs.campos


def test_digitado_previa_e_criar(j):
    """Sem clicar nada: centro/direção do painel. A prévia acompanha os montantes; ✓ cria com as abraçadeiras."""
    m = j.proj.sap
    _abrir(j)
    e = j.esb
    for k, v in (("altura", 6000.0), ("nivel", 1500.0), ("env_raio", 900.0)):
        e.pfs.definir(k, v)
    assert AV.resumo(e.segmentos_previa()) == {"montante": 16, "longarina": 20, "diagonal": 16}
    e.pfs.definir("montantes", 6)
    assert AV.resumo(e.segmentos_previa())["montante"] == 24
    assert "6 montantes" in e.pfs.lb_sel.text() and "folga até o objeto" in e.pfs.lb_sel.text()
    j.desenhar()
    assert "trelica_previa" in j.vista.renderer.actors and "envolve_objeto" in j.vista.renderer.actors
    e.pfs.definir("env_raio", 300.0)                          # objeto Ø600: o andaime bate
    assert "BATE NO OBJETO" in e.pfs.lb_sel.text()
    e.pfs.definir("env_modo", "folga")
    assert not e.pfs.campos["env_raio"].isEnabled() and e.pfs.campos["env_folga"].isEnabled()
    t = _ok(j)
    assert t["tipo"] == AV.TIPO and t["montantes"] == 6 and "forma" not in t
    assert sum(LT.eh_ligacao(m, f) for f in t["barras"]) == 2 * (30 + 24) and len(m.restricoes) == 6
    j.desfazer()
    assert not S.esboco_do_modelo(j.proj.sap)["trelicas"]


def test_eixo_pela_barra_coluna(j, monkeypatch):
    """Clique numa coluna (barra): eixo, altura e Ø do objeto pela seção; raio pela folga."""
    m = j.proj.sap
    sec = M.secao_para(m, "Pipe100STD")
    f = M.importar_linhas(m, [(np.array([3000.0, 0, 0]), np.array([3000.0, 0, 8000]))], sec)[0]
    _abrir(j)
    _cliques(j, monkeypatch, [None], [f])
    assert j.esb.clique_trelica(0, 0)
    v = j.esb.pfs.valores()
    assert v["env_modo"] == "folga" and v["altura"] == pytest.approx(8000.0) and v["env_cx"] == pytest.approx(3000.0)
    assert v["env_obj_d"] == pytest.approx(m.secoes[m.barras[f]["secao"]]["t3"])
    assert "barra" in j.esb.pfs.lb_sel.text()
    t = _ok(j)
    assert len(t["barras"]) > 100 and not t["linhas"]


def test_eixo_pela_linha_e_tubo_abre_a_feature(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (1000, 0, 7000))                # eixo inclinado
    _abrir(j)
    _cliques(j, monkeypatch, [0])
    assert j.esb.clique_trelica(0, 0)
    assert not j.esb.pfs.campos["env_cx"].isEnabled()          # eixo vem da linha
    assert j.esb.pfs.valores()["altura"] == pytest.approx(float(np.hypot(1000, 7000)), abs=0.5)
    t = _ok(j)
    assert t["linhas"] == [e["linhas"][0]["id"]]
    j.ac_trelica.trigger()                                     # outra ferramenta, clique num tubo da envolvente
    _cliques(j, monkeypatch, [], [t["barras"][3]])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == AV.TIPO and j.esb._fs["editar"] == t["nome"]
    assert j.esb.pfs.valores()["forma"] == AV.TIPO             # a forma fica a da feature
    j.esb.pfs.definir("montantes", 3)
    j.esb.aplicar_solda()
    assert len(j.proj.sap.restricoes) == 3


def test_nenhum_texto_do_painel_cortado(j):
    """Rótulos quebram linha (nada cortado) e o painel cabe na largura do PropertyManager."""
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
        assert w.isVisible() and w.width() >= min(w.minimumSizeHint().width(), 60) - 1
