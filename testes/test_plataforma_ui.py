"""Plataforma na interface (pedido de 17/dez): botão "Plataforma" na aba 3 (é o Andaime na forma "Plataforma sobre
esboço" — a Forma troca o painel nas três direções), clique numa linha do contorno fechado, prévia e texto que
acompanham os valores, campos que habilitam conforme a escolha, ✓ cria com abraçadeiras, Ctrl+Z, clicar num tubo
abre a feature, Delete tira tubo marcado e nenhum texto do painel cortado nos temas claro e escuro."""
import os

import numpy as np
import pytest

from nucleo import andaime_plataforma as AP
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401

L_ = [(0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (2000, 2000, 0), (2000, 4000, 0), (0, 4000, 0)]
PRINTS = os.environ.get("OPENFRIM_PRINTS", "")


def _contorno(j, P=L_):
    e = S.esboco_do_modelo(j.proj.sap)
    return [S.nova_linha(e, P[k], P[(k + 1) % len(P)])["id"] for k in range(len(P))]


def _ok(j):
    j.canto._ok()
    return S.esboco_do_modelo(j.proj.sap)["trelicas"][-1]


def _forma(j, forma):
    from PySide6.QtWidgets import QApplication
    j.esb.pfs.definir("forma", forma)
    QApplication.processEvents()


def test_botao_e_forma_trocam_o_painel(j):
    j.ac_plataforma.trigger()
    assert j.esb.ferr_solda == AP.TIPO and j.esb.pfs.valores()["forma"] == AP.TIPO and "plat_esp_t" in j.esb.pfs.campos
    _forma(j, "grade")
    assert j.esb.ferr_solda == "andaime" and "vao_c" in j.esb.pfs.campos and "plat_gc" not in j.esb.pfs.campos
    _forma(j, AP.TIPO)
    assert j.esb.ferr_solda == AP.TIPO
    _forma(j, "envolve")
    assert j.esb.ferr_solda == "envolve" and "env_raio" in j.esb.pfs.campos
    _forma(j, AP.TIPO)
    assert j.esb.ferr_solda == AP.TIPO
    assert "Plataforma" in j.ac_plataforma.text() and "contorno" in j.ac_plataforma.toolTip()


def test_contorno_previa_campos_e_criar(j, monkeypatch):
    _contorno(j)
    m = j.proj.sap
    j.ac_plataforma.trigger()
    e = j.esb
    assert "Clique numa linha" in e.pfs.lb_sel.text()
    _cliques(j, monkeypatch, [2])
    assert e.clique_trelica(0, 0)
    assert "6 lados" in e.pfs.lb_sel.text() and "12,00 m²" in e.pfs.lb_sel.text()
    e.pfs.definir("altura", 3000.0)
    topo = max(max(a[2], b[2]) for a, b, _ in e.segmentos_previa())
    assert topo == pytest.approx(4000.0)                       # piso 3 m + corrimão 1 m
    e.pfs.definir("plat_gc", "sem")
    assert not e.pfs.campos["plat_gc_h"].isEnabled()
    assert max(max(a[2], b[2]) for a, b, _ in e.segmentos_previa()) == pytest.approx(3000.0)
    e.pfs.definir("plat_gc", "com")
    assert e.pfs.campos["plat_esp_t"].isEnabled() and not e.pfs.campos["plat_n_t"].isEnabled()
    e.pfs.definir("plat_modo_t", "quantidade")
    assert e.pfs.campos["plat_n_t"].isEnabled() and not e.pfs.campos["plat_esp_t"].isEnabled()
    e.pfs.definir("modo_c", "lista")
    assert e.pfs.campos["vaos_c"].isEnabled() and not e.pfs.campos["vao_c"].isEnabled()
    e.pfs.definir("modo_c", "iguais")
    j.desenhar()
    assert "trelica_previa" in j.vista.renderer.actors
    n = AP.resumo(e.segmentos_previa())
    assert f"{n['travessa']} travessas" in e.pfs.lb_sel.text()
    t = _ok(j)
    assert t["tipo"] == AP.TIPO and t["altura"] == 3000.0 and "forma" not in t and t["plat_modo_t"] == "quantidade"
    assert isinstance(t["plat_n_t"], int) and sum(LT.eh_ligacao(m, f) for f in t["barras"]) > 50
    j.desfazer()
    assert not S.esboco_do_modelo(j.proj.sap)["trelicas"]


def test_linhas_do_retangulo_uma_a_uma(j, monkeypatch):
    """Duas linhas paralelas (não se tocam) = retângulo, como no Andaime."""
    e = S.esboco_do_modelo(j.proj.sap)
    S.nova_linha(e, (0, 0, 0), (4000, 0, 0))
    S.nova_linha(e, (0, 2400, 0), (4000, 2400, 0))
    j.ac_plataforma.trigger()
    _cliques(j, monkeypatch, [0, 1])
    j.esb.clique_trelica(0, 0)
    assert "1 linha(s)" in j.esb.pfs.lb_sel.text() and "FECHADO" in j.esb.pfs.lb_sel.text()
    j.esb.clique_trelica(0, 0)
    assert "4 lados" in j.esb.pfs.lb_sel.text() and "9,60 m²" in j.esb.pfs.lb_sel.text()
    assert len(_ok(j)["linhas"]) == 2


def test_tubo_abre_a_feature_e_delete_tira(j, monkeypatch):
    _contorno(j)
    j.ac_plataforma.trigger()
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    t = _ok(j)
    m = j.proj.sap
    j.ac_trelica.trigger()                                     # outra ferramenta, clique num tubo da plataforma
    tubo = next(f for f in t["barras"] if not LT.eh_ligacao(m, f))
    _cliques(j, monkeypatch, [], [tubo, tubo])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == AP.TIPO and j.esb._fs["editar"] == t["nome"]
    assert j.esb.pfs.valores()["forma"] == AP.TIPO and "Editando" in j.esb.pfs.lb_sel.text()
    assert j.esb.clique_trelica(0, 0)                          # editando: o clique marca o tubo
    assert j.esb._fs["tubos_sel"]
    assert j.esb.apagar_tubos_marcados() and len(t["removidos"]) == 1
    j.esb.pfs.definir("altura", 2500.0)
    j.esb.aplicar_solda()
    assert t["altura"] == 2500.0 and len(t["removidos"]) == 1


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_nenhum_texto_do_painel_cortado(j, monkeypatch, tema):
    """Rótulos quebram linha (nada cortado) e os campos cabem na largura do PropertyManager, nos dois temas."""
    from PySide6.QtWidgets import QApplication, QLabel
    j.resize(1366, 768)
    j.show()
    j.definir_tema(tema)
    try:
        _contorno(j)
        j.ac_plataforma.trigger()
        _cliques(j, monkeypatch, [0])
        j.esb.clique_trelica(0, 0)
        QApplication.processEvents()
        pfs = j.esb.pfs
        for lb in pfs.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
                assert lb.visibleRegion().boundingRect().height() >= min(lb.height(), lb.sizeHint().height()) - 1 or \
                    lb.wordWrap(), lb.text()
        for w in pfs.campos.values():
            assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
        if PRINTS:
            j.desenhar()
            QApplication.processEvents()
            j.grab().save(os.path.join(PRINTS, f"plataforma_{tema}.png"))
            pfs.grab().save(os.path.join(PRINTS, f"plataforma_painel_{tema}.png"))
    finally:
        j.definir_tema("claro")                               # o tema fica salvo: não contamina os outros testes


def test_icone_proprio(j):
    from interface.icones import icone
    img = icone("plataforma").pixmap(32, 32).toImage()
    outra = icone("andaime").pixmap(32, 32).toImage()
    assert not img.isNull() and img != outra
    assert np.count_nonzero([img.pixelColor(x, y).alpha() for x in range(32) for y in range(32)]) > 60
