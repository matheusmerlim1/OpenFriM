"""Vista em corte na interface: ferramenta Vista em corte (2 cliques numa ortogonal), arrastar, apagar com a linha,
desfazer, PDF (nucleo/detalhe/corte)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import QPointF  # noqa: E402

from nucleo.detalhe import ampliado as AM  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def test_vista_em_corte_na_tela(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    su = next(v for v in ed.des.folhas[1].vistas if v.id == "superior")
    ed.ferramentas.ativar("corte")
    ed.ferramentas.clique_papel(*AM.no_papel(su, 100.0, 1000.0))
    x1, y1 = AM.no_papel(su, 6900.0, 1000.0)
    ed.ferramentas.clique_papel(x1, y1 + 1.5)                            # quase horizontal: fica horizontal
    c = ed.estado["chamadas"][0]
    assert c["tipo"] == "corte" and c["numero"] == "A" and c["a"][1] == pytest.approx(c["b"][1])
    it = ed.cena.itens["vista:s:1"]
    assert it.dados["nome"] == "frontal" and "chamada:1" in ed.cena.itens
    p0 = it.posicao_papel()
    it.setPos(it.pos() + QPointF(10, 0))
    ed.soltou(it)
    assert ed.estado["vistas"]["s:1"]["pos"] == pytest.approx([p0[0] + 10, p0[1]])
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "c.pdf"), pedir_senha=lambda: None))
    assert "CORTE A-A" in doc[1].get_text()
    ed.cena.clearSelection()
    ed.cena.itens["vista:s:1"].setSelected(True)
    ed._tecla(0x01000007)
    assert not ed.estado["chamadas"] and "chamada:1" not in ed.cena.itens
    ed.desfazer()
    assert "vista:s:1" in ed.cena.itens
    ed.ferramentas.ativar("corte")
    ed.ferramentas.clique_papel(5.0, 5.0)                                # fora de vista: nada
    assert len(ed.estado["chamadas"]) == 1
