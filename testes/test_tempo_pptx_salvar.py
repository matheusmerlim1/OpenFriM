"""Rodada 39 de tempo — .pptx gravado sem comprimir de novo as imagens (nucleo/pptx_salvar), como o .docx (r28): as
mesmas partes, na mesma ordem e com o mesmo conteúdo do save do python-pptx; PNG guardados (ZIP_STORED), XML
comprimido; o arquivo abre de novo no python-pptx."""
import zipfile

import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from nucleo.docx_salvar import JA_COMPRIMIDAS
from nucleo.pptx_salvar import salvar


def _apresentacao(tmp_path):
    ap = Presentation()
    rng = np.random.default_rng(39)
    for k in range(3):
        s = ap.slides.add_slide(ap.slide_layouts[5])
        s.shapes.title.text = f"Análise {k} — ação"
        arq = tmp_path / f"f{k}.png"
        Image.fromarray(rng.integers(0, 255, (120, 200, 3), dtype=np.uint8)).save(arq)
        s.shapes.add_picture(str(arq), Inches(1), Inches(1.5))
    return ap


def test_mesmas_partes_png_guardados(tmp_path):
    ap = _apresentacao(tmp_path)
    ap.save(str(tmp_path / "a.pptx"))
    salvar(ap, str(tmp_path / "b.pptx"))
    za, zb = zipfile.ZipFile(tmp_path / "a.pptx"), zipfile.ZipFile(tmp_path / "b.pptx")
    assert za.namelist() == zb.namelist()
    assert all(za.read(n) == zb.read(n) for n in za.namelist())
    tipos = {i.filename: i.compress_type for i in zb.infolist()}
    pngs = [n for n in tipos if n.endswith(".png")]
    assert len(pngs) == 3 and all(tipos[n] == zipfile.ZIP_STORED for n in pngs)
    assert all(t == (zipfile.ZIP_STORED if n.lower().endswith(JA_COMPRIMIDAS) else zipfile.ZIP_DEFLATED)
               for n, t in tipos.items())                 # a miniatura .jpeg do modelo também fica guardada
    de_novo = Presentation(str(tmp_path / "b.pptx"))
    assert [s.shapes.title.text for s in de_novo.slides] == [f"Análise {k} — ação" for k in range(3)]
