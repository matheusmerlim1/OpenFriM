"""Na interface: a vista em corte sai com as seções hachuradas (tela e PDF) e o círculo da chamada de detalhe muda de
raio arrastado pela borda (a vista ampliada acompanha; desfazer volta) — núcleo: test_detalhe_corte_hachura."""
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtWidgets import QGraphicsSceneMouseEvent  # noqa: E402

from interface.detalhe import acoes  # noqa: E402
from nucleo.detalhe import ampliado as AM, chamadas as CH  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def _ev(tipo, x, y):
    ev = QGraphicsSceneMouseEvent(tipo)
    ev.setScenePos(QPointF(x, -y))                          # papel (y para cima) → cena
    ev.setButton(Qt.LeftButton)
    ev.setButtons(Qt.LeftButton)
    return ev


def _arrastar(it, a, b):
    it.mousePressEvent(_ev(QEvent.GraphicsSceneMousePress, *a))
    it.mouseMoveEvent(_ev(QEvent.GraphicsSceneMouseMove, *b))
    it.mouseReleaseEvent(_ev(QEvent.GraphicsSceneMouseRelease, *b))


def test_corte_hachurado_na_tela_e_no_pdf(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    sup = next(v for v in ed.des.folhas[1].vistas if v.id == "superior")
    a, b = AM.no_papel(sup, -500.0, 1000.0), AM.no_papel(sup, 7500.0, 1000.0)
    assert acoes.novo_corte(ed, ed.des.folhas[1].id, sup, a, b)
    sv = next(v for v in ed.des.folhas[1].vistas if v.nome == "frontal" and v.id.startswith("s:"))
    assert sv.geo.secoes
    it = ed.cena.itens["vista:" + sv.id]
    n = sum(len(p[1]) for p in it.prims if p[0] == "ls")
    assert n > len(sv.geo.contorno) + len(sv.geo.eixos)                 # contorno + eixos + hachura
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "h.pdf"), pedir_senha=lambda: None))
    assert "CORTE A-A" in doc[1].get_text()


def test_arrastar_borda_do_circulo_muda_o_raio(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    fr = next(v for v in ed.des.folhas[1].vistas if v.id == "frontal")
    ed.ferramentas.ativar("detalhe")
    ed.ferramentas.clique_papel(*AM.no_papel(fr, 4000.0, 3000.0))
    r0 = ed.estado["chamadas"][0]["raio_mod"]
    it = ed.cena.itens["chamada:1"]
    px, py = it.dados["ponta"]
    ra = it.dados["raio"]
    sx, sy = it.dados["pos"]
    ang = math.atan2(sy - py, sx - px) + math.pi                       # do lado oposto ao símbolo
    borda = (px + ra * math.cos(ang), py + ra * math.sin(ang))
    assert it.na_borda(QPointF(borda[0], -borda[1]))
    assert not it.na_borda(QPointF(px, -py))                           # o centro não é a borda
    fora = (px + 2 * ra * math.cos(ang), py + 2 * ra * math.sin(ang))
    _arrastar(it, borda, fora)                                         # raio dobra
    c = ed.estado["chamadas"][0]
    assert c["raio_mod"] == pytest.approx(2 * r0, rel=1e-6)
    assert c["pos"] == pytest.approx([sx, sy])                         # o símbolo não andou
    dv = next(v for v in ed.des.folhas[1].vistas if v.id == "d:1")
    assert dv.circulo == pytest.approx(2 * r0, rel=1e-6)               # a vista ampliada acompanha
    ed.desfazer()
    assert ed.estado["chamadas"][0]["raio_mod"] == pytest.approx(r0)
    it = ed.cena.itens["chamada:1"]
    _arrastar(it, (sx, sy), (sx + 10.0, sy))                           # pelo símbolo: só move
    c = ed.estado["chamadas"][0]
    assert c["raio_mod"] == pytest.approx(r0) and c["pos"] == pytest.approx([sx + 10.0, sy])


def test_chamada_solta_muda_o_raio_no_papel(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    acoes.nova_chamada(ed, ed.des.folhas[1].id, "detalhe", (40.0, 40.0))
    cid = "chamada:" + str(ed.estado["chamadas"][-1]["id"])
    it = ed.cena.itens[cid]
    ra = it.dados.get("raio") or CH.RAIO
    _arrastar(it, (40.0 - ra, 40.0), (40.0 - ra - 4.0, 40.0))
    assert ed.estado["chamadas"][-1]["raio"] == pytest.approx(ra + 4.0)
