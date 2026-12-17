"""Pega viga na interface (pedido de 17/dez): botão "Pega viga" na aba 3, clique na viga de aço já modelada, prévia
com os grampos e os tubos que batem no perfil, texto com o resumo e os avisos, campos que habilitam conforme a
escolha, ✓ cria com abraçadeiras e grampos (links), Ctrl+Z, clicar num tubo abre a feature, Delete tira tubo marcado,
nenhum texto do painel cortado nos temas claro e escuro e ícone próprio."""
import os

import numpy as np

from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import pega_viga as PV
from nucleo import trelica3d as T3
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401

PRINTS = os.environ.get("OPENFRIM_PRINTS", "")


def _viga(j, perfil="W310X38.7"):
    m = j.proj.sap
    s = M.secao_para(m, perfil)
    return M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 3000), M.adicionar_no(m, 6000, 0, 3000), s)


def _ok(j):
    j.canto._ok()
    return S.esboco_do_modelo(j.proj.sap)["trelicas"][-1]


def _escolher(j, monkeypatch, f):
    j.ac_pegaviga.trigger()
    _cliques(j, monkeypatch, [], [f])
    assert j.esb.clique_trelica(0, 0)


def test_botao_viga_previa_campos_e_criar(j, monkeypatch):
    f = _viga(j)
    m = j.proj.sap
    j.ac_pegaviga.trigger()
    e = j.esb
    assert e.ferr_solda == PV.TIPO and "Clique na viga" in e.pfs.lb_sel.text()
    assert "Pega viga" in j.ac_pegaviga.text() and "grampo de viga" in j.ac_pegaviga.toolTip()
    _cliques(j, monkeypatch, [], [f])
    assert e.clique_trelica(0, 0)
    txt = e.pfs.lb_sel.text()
    assert "W310X38.7, 6000 mm" in txt and "9 transversais · 2 longarinas · 6 grampos" in txt and "Sem colisão" in txt
    j.desenhar()
    assert {"trelica_previa", "pegaviga_grampos"} <= set(j.vista.renderer.actors)
    assert "pegaviga_colisao" not in j.vista.renderer.actors
    e.pfs.definir("pv_proj", 50.0)
    assert "AVISO: sem espaço para o grampo" in e.pfs.lb_sel.text()
    e.pfs.definir("pv_proj", 300.0)
    assert not e.pfs.campos["pv_long_esp"].isEnabled()
    e.pfs.definir("pv_long_n", 2)
    assert e.pfs.campos["pv_long_esp"].isEnabled() and "4 longarinas" in e.pfs.lb_sel.text()
    e.pfs.definir("pv_modo", "passa")
    assert not e.pfs.campos["pv_folga_alma"].isEnabled() and "3 transversais" in e.pfs.lb_sel.text()
    e.pfs.definir("pv_modo", "alma")
    e.pfs.definir("pv_esp", 5000.0)
    assert "não cabem no trecho" in e.pfs.lb_sel.text()
    e.pfs.definir("pv_esp", 1000.0)
    t = _ok(j)
    assert t["tipo"] == PV.TIPO and t["pv_long_n"] == 2 and isinstance(t["pv_n"], int) and t["pv_secao"] == "W310X38.7"
    assert sum(LT.eh_ligacao(m, g) for g in t["barras"]) == 12 and len(m.links) == 12
    j.desfazer()
    m = j.proj.sap
    assert not S.esboco_do_modelo(m)["trelicas"] and not m.links and len(m.barras) == 1


def test_tubo_abre_a_feature_colisao_em_vermelho_e_delete(j, monkeypatch):
    f = _viga(j)
    _escolher(j, monkeypatch, f)
    t = _ok(j)
    m = j.proj.sap
    g = PV.geometria(t)
    a, x1, e3, e2, _ = g["quadro"]
    T3.incluir_tubo(m, PV.mundo((2500, -300, -100), x1, e3, e2, a), PV.mundo((2500, 300, -100), x1, e3, e2, a),
                    "travessa", nome=t["nome"])                # tubo incluído à mão atravessando a alma
    assert "atravessa a alma" in t["_aviso"]
    j.ac_trelica.trigger()                                     # outra ferramenta, clique num tubo do pega viga
    tubo = next(x for x in t["barras"] if not LT.eh_ligacao(m, x))
    _cliques(j, monkeypatch, [], [tubo, tubo])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == PV.TIPO and j.esb._fs["editar"] == t["nome"]
    assert "atravessa a alma" in j.esb.pfs.lb_sel.text()
    j.desenhar()
    assert "pegaviga_colisao" in j.vista.renderer.actors
    assert j.esb.clique_trelica(0, 0)                          # editando: o clique marca o tubo
    assert j.esb._fs["tubos_sel"]
    assert j.esb.apagar_tubos_marcados() and len(t["removidos"]) == 1
    j.esb.pfs.definir("pv_n", 2)
    j.esb.aplicar_solda()
    assert t["pv_n"] == 2 and len(t["removidos"]) == 1


def test_barra_que_nao_e_perfil(j, monkeypatch):
    f = _viga(j, "HSS48.3X3.0")
    j.ac_pegaviga.trigger()
    _cliques(j, monkeypatch, [], [f])
    assert not j.esb.clique_trelica(0, 0)
    assert "Clique na viga" in j.esb.pfs.lb_sel.text()
    assert not j.esb.aplicar_trelica()


def test_nenhum_texto_do_painel_cortado(j, monkeypatch):
    """Rótulos quebram linha (nada cortado) e os campos cabem na largura do PropertyManager, nos temas claro e
    escuro; o tema do usuário (QSettings) volta ao que era."""
    from PySide6.QtWidgets import QApplication, QComboBox, QLabel
    antes = j.tema
    j.resize(1366, 768)
    j.show()
    f = _viga(j)
    try:
        for tema in ("claro", "escuro"):
            j.definir_tema(tema)
            _escolher(j, monkeypatch, f)
            j.esb.pfs.definir("pv_proj", 50.0)                 # com aviso: o texto mais comprido
            QApplication.processEvents()
            pfs = j.esb.pfs
            for lb in pfs.findChildren(QLabel):
                if lb.isVisible() and lb.text():
                    assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
            for w in pfs.campos.values():
                assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
            for w in pfs.findChildren(QComboBox):                # opções inteiras na caixa (sem "…"); no offscreen
                if w.isVisible() and QApplication.platformName() != "offscreen":   # a fonte não tem medida real
                    for k in range(w.count()):
                        assert w.fontMetrics().horizontalAdvance(w.itemText(k)) <= w.width() - 28, w.itemText(k)
            if PRINTS:
                j.desenhar()
                j.vista.renderer.reset_camera()
                QApplication.processEvents()
                j.grab().save(os.path.join(PRINTS, f"pega_viga_{tema}.png"))
                pfs.grab().save(os.path.join(PRINTS, f"pega_viga_painel_{tema}.png"))
                j.esb.pfs.definir("pv_proj", 300.0)
                j.desenhar()
                j.vista.view_yz()                              # olhando ao longo da viga: a seção e os tubos
                j.vista.enable_parallel_projection()
                j.vista.reset_camera()
                j.vista.camera.focal_point = (3000.0, 0.0, 2850.0)
                j.vista.camera.position = (-20000.0, 0.0, 2850.0)
                j.vista.camera.parallel_scale = 420.0
                QApplication.processEvents()
                j.vista.grab().save(os.path.join(PRINTS, f"pega_viga_corte_{tema}.png"))
            j.esb.fechar_solda()
    finally:
        j.definir_tema(antes)                                  # o tema fica salvo: volta ao do usuário


def test_icone_proprio(j):
    from interface.icones import icone
    img = icone("pega_viga").pixmap(32, 32).toImage()
    outras = [icone(n).pixmap(32, 32).toImage() for n in ("plataforma", "andaime", "abracadeira")]
    assert not img.isNull() and all(img != o for o in outras)
    assert np.count_nonzero([img.pixelColor(x, y).alpha() for x in range(32) for y in range(32)]) > 60
