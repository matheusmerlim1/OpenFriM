"""Lista consolidada na interface do detalhamento: aparece na folha 1 junto da lista de detalhamento e vai para o PDF
e o DXF (nucleo/detalhe/consolidada)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes import test_detalhe_ui as _U  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def test_consolidada_na_tela_pdf_e_dxf(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    ezdxf = pytest.importorskip("ezdxf")
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(0)
    assert "tabela:consolidada" in ed.cena.itens and "tabela:0" in ed.cena.itens
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "c.pdf"), pedir_senha=lambda: None))
    txt = doc[0].get_text()
    assert "LISTA CONSOLIDADA" in txt and "LISTA DE DETALHAMENTO" in txt and "Comprimento total (m)" in txt
    from nucleo.detalhe import dxf
    arq = dxf.exportar(ed.des, tmp_path / "c.dxf")
    textos = [e.dxf.text for e in ezdxf.readfile(arq).modelspace().query('TEXT[layer=="TABELA"]')]
    assert "LISTA CONSOLIDADA" in textos
