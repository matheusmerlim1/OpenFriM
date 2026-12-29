"""Vista de detalhe ampliada na interface: Chamada de detalhe clicada numa vista cria a vista "DETALHE A" ligada;
arrastar, mudar o raio, propriedades (escala), apagar (sai com a chamada), desfazer e PDF
(nucleo/detalhe/ampliado)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import QPointF  # noqa: E402

from interface.detalhe import acoes, menus  # noqa: E402
from nucleo.detalhe import ampliado as AM  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def test_detalhe_ampliado_na_tela(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)                                                  # vistas ortogonais
    fr = next(v for v in ed.des.folhas[1].vistas if v.id == "frontal")
    ed.ferramentas.ativar("detalhe")
    ed.ferramentas.clique_papel(*AM.no_papel(fr, 4000.0, 3000.0))         # no nó do topo do pilar do meio
    c = ed.estado["chamadas"][0]
    assert c["vista"] == "frontal" and c["numero"] == "A" and c["centro"] == pytest.approx([4000.0, 3000.0])
    it = ed.cena.itens["vista:d:1"]
    assert it.dados["nome"] == "frontal" and "DETALHE A" in [p[4] for p in it.prims if p[0] == "t"][0]
    p0 = it.posicao_papel()
    it.setPos(it.pos() + QPointF(-20, -10))                              # arrastar a vista de detalhe
    ed.soltou(it)
    assert ed.estado["vistas"]["d:1"]["pos"] == pytest.approx([p0[0] - 20, p0[1] + 10])
    ed.desfazer()
    assert "pos" not in (ed.estado["vistas"].get("d:1") or {})
    ed.pedir_texto = lambda *a: str(c["raio_mod"] * 2)
    ed.cena.clearSelection()
    ed.cena.itens["chamada:1"].setSelected(True)
    m = menus.menu_cena(ed)
    next(a for a in m.actions() if a.text() == "Raio do detalhe").trigger()
    assert ed.estado["chamadas"][0]["raio_mod"] == pytest.approx(2 * c["raio_mod"])
    dv = next(v for v in ed.des.folhas[1].vistas if v.id == "d:1")
    assert dv.circulo == pytest.approx(2 * c["raio_mod"])                 # a região ampliada acompanha
    ed.pedir_form = lambda t, v: dict(v, escala="1:5")
    ed.duplo(ed.cena.itens["vista:d:1"])                                 # propriedades da vista: escala
    assert ed.estado["vistas"]["d:1"]["escala"] == 5
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "d.pdf"), pedir_senha=lambda: None))
    assert "DETALHE A" in doc[1].get_text()
    ed.cena.clearSelection()
    ed.cena.itens["vista:d:1"].setSelected(True)
    ed._tecla(0x01000007)                                                # Delete: a vista sai com a chamada
    assert not ed.estado["chamadas"] and "vista:d:1" not in ed.cena.itens
    ed.desfazer()
    assert ed.estado["chamadas"] and "vista:d:1" in ed.cena.itens
    acoes.nova_chamada(ed, ed.des.folhas[1].id, "detalhe", (40.0, 40.0))   # fora de vista: chamada solta
    assert "vista" not in ed.estado["chamadas"][-1] and ed.estado["chamadas"][-1]["numero"] == "B"
