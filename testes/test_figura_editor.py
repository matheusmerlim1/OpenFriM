"""Editor da figura de utilização (14/dez: "agora faça o editor da figura de utilização"): arrastar valores e títulos,
editar textos, ocultar, zoom e mover a vista, tamanho/fonte/casas, desfazer, salvar e usar no relatório — e a figura
gravada sai com as edições."""
import os

import pytest

pytest.importorskip("matplotlib")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from matplotlib.backend_bases import MouseEvent  # noqa: E402

from nucleo import figura_razao as F  # noqa: E402
from testes.test_figura_razao import _plataforma  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def ed(app):
    from interface.figura_editor import EditorFigura
    m, U, vigas, pil = _plataforma()
    usados = []
    e = EditorFigura(None, {"m": m, "razoes": U, "vistas": None, "norma": "AISC 360-16", "metodo": "ASD",
                            "combos": ["C1", "C2"]}, ao_usar=lambda op, vs: usados.append((op, vs)) or "u.png")
    e._usados, e._vigas = usados, vigas
    yield e
    e.close()


def _texto(e, gid):
    return next(t for t in e.figura.findobj(lambda a: getattr(a, "get_gid", lambda: None)() == gid))


def _centro(e, artista):
    e.canvas.draw()
    bb = artista.get_window_extent(e.canvas.get_renderer())
    return (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2


def _ev(e, nome, x, y, botao=1, duplo=False):
    return MouseEvent(nome, e.canvas, x, y, button=botao, dblclick=duplo)


def test_nucleo_aplica_as_opcoes():
    m, U, vigas, _ = _plataforma()
    ch = F.chave_rotulo(0, vigas[4])
    fig = F.montar_figura(m, U, opcoes={"titulo": "Plataforma P1", "posicoes": {ch: [3000.0, 3500.0]},
                                        "textos": {"v0:titulo": "Planta da plataforma", "nota": "Nota minha"},
                                        "ocultos": [F.chave_rotulo(0, vigas[0])], "casas": 3, "u_min": 0.4,
                                        "limites": {"v0": [-500, 6500, -500, 2500]}, "largura_cm": 20})
    gids = {t.get_gid(): t for t in fig.findobj(lambda a: getattr(a, "get_gid", lambda: None)())}
    assert gids["titulo"].get_text() == "Plataforma P1" and gids["nota"].get_text() == "Nota minha"
    assert gids["v0:titulo"].get_text() == "Planta da plataforma"
    assert tuple(gids[ch].xyann) == (3000.0, 3500.0) and gids[ch].get_text() == "1,200"   # movido: chamada até a barra
    assert F.chave_rotulo(0, vigas[0]) not in gids                                        # oculto (e U = 0,11 < 0,4)
    assert F.chave_rotulo(0, vigas[1]) in gids                                            # 0,41 ≥ 0,4
    assert abs(fig.get_size_inches()[0] * 2.54 - 20) < 1e-6
    assert tuple(gids["v0"].get_xlim()) == (-500, 6500)


def test_arrastar_valor_grava_a_posicao_com_chamada(ed, tmp_path):
    ch = F.chave_rotulo(0, ed._vigas[4])
    t = _texto(ed, ch)
    x, y = _centro(ed, t)
    ed.mouse.apertou(_ev(ed, "button_press_event", x, y))
    ed.mouse.moveu(_ev(ed, "motion_notify_event", x + 60, y + 40))
    ed.mouse.soltou(_ev(ed, "button_release_event", x + 60, y + 40))
    assert ch in ed.op["posicoes"]
    t2 = _texto(ed, ch)
    assert hasattr(t2, "xyann") and tuple(t2.xyann) == tuple(ed.op["posicoes"][ch])      # refeita com a chamada
    arq = ed.salvar_como(str(tmp_path / "u.svg"))
    assert arq.exists() and "1,20" in arq.read_text(encoding="utf-8")


def test_arrastar_titulo_da_vista_e_desfazer(ed):
    t = _texto(ed, "v0:titulo")
    x, y = _centro(ed, t)
    ed.mouse.apertou(_ev(ed, "button_press_event", x, y))
    ed.mouse.moveu(_ev(ed, "motion_notify_event", x - 80, y - 30))
    ed.mouse.soltou(_ev(ed, "button_release_event", x - 80, y - 30))
    px, py = ed.op["posicoes"]["v0:titulo"]
    assert px < 0.5 and py < 1.02                                                    # em coordenadas da vista
    ed.desfazer()
    assert "v0:titulo" not in ed.op["posicoes"]


def test_roda_da_zoom_e_arrastar_o_fundo_move(ed):
    ax = next(a for a in ed.figura.axes if a.get_gid() == "v0")
    x0, x1 = ax.get_xlim()
    bb = ax.get_window_extent()
    cx, cy = (bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2
    from matplotlib.backend_bases import MouseEvent as ME
    ev = ME("scroll_event", ed.canvas, cx, cy, button="up", step=1)
    ed.mouse.rodou(ev)
    lim = ed.op["limites"]["v0"]
    assert lim[1] - lim[0] < (x1 - x0) * 0.9                                          # aproximou
    ax = next(a for a in ed.figura.axes if a.get_gid() == "v0")
    canto = (bb.x0 + 3, bb.y0 + 3)                                                    # fundo da vista, longe dos textos
    ed.mouse.apertou(_ev(ed, "button_press_event", *canto))
    assert ed.mouse.panorama is not None
    ed.mouse.moveu(_ev(ed, "motion_notify_event", canto[0] + 50, canto[1]))
    ed.mouse.soltou(_ev(ed, "button_release_event", canto[0] + 50, canto[1]))
    assert ed.op["limites"]["v0"][0] < lim[0]                                         # arrastou para a direita
    ed.bt_enq.click()
    assert ed.op["limites"] == {}


def test_campos_do_painel_mudam_a_figura(ed):
    ed.ed_titulo.setText("Utilização — plataforma")
    ed.ed_titulo.editingFinished.emit()
    assert _texto(ed, "titulo").get_text() == "Utilização — plataforma"
    ed.sp_larg.setValue(30.0)
    assert abs(ed.figura.get_size_inches()[0] * 2.54 - 30.0) < 1e-6
    ed.sp_casas.setValue(3)
    assert _texto(ed, F.chave_rotulo(0, ed._vigas[4])).get_text() == "1,200"
    ed.lista.item(0).setText("Planta do convés")
    assert _texto(ed, "v0:titulo").get_text() == "Planta do convés" and ed.op["textos"]["v0:titulo"] == "Planta do convés"
    ed.ck_rot.setChecked(False)
    assert not any(str(t.get_gid()).startswith("v0:b") for t in ed.figura.findobj(lambda a: hasattr(a, "get_gid")))
    ed.ck_cb.setChecked(False)
    assert len(ed.figura.axes) == 1                                                   # sem a barra de cores


def test_ocultar_valor_e_mostrar_de_novo(ed):
    ch = F.chave_rotulo(0, ed._vigas[2])
    ed.guardar()
    ed.op["ocultos"].append(ch)
    ed.mudou()
    assert not any(t.get_gid() == ch for t in ed.figura.findobj(lambda a: hasattr(a, "get_gid")))
    ed.bt_oc.click()
    assert ed.op["ocultos"] == [] and _texto(ed, ch)


def test_usar_no_relatorio_entrega_as_opcoes(ed):
    ed.ed_titulo.setText("T")
    ed.ed_titulo.editingFinished.emit()
    ed.bt_usar.click()
    op, vs = ed._usados[-1]
    assert op["titulo"] == "T" and vs[0]["titulo"] == "Planta geral"
