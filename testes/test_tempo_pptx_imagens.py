"""Rodada 34 de tempo: imagens no PowerPoint sem a busca quadrática do python-pptx (nucleo/pptx_rapido).

O mesmo arquivo (cada parte do .pptx byte a byte, menos a data em docProps/core.xml) com e sem o índice — imagens
repetidas reaproveitadas, nomes /ppt/media/imageN iguais — e o índice bem mais rápido com muitas imagens."""
from __future__ import annotations

import time
import zipfile

from PIL import Image

from nucleo.pptx_rapido import acelerar


def _imagens(pasta, n: int) -> list:
    arqs = []
    for k in range(n):
        a = pasta / f"img{k}.png"
        Image.new("RGB", (16, 10), (k % 256, (7 * k) % 256, (k // 256) * 40)).save(a)
        arqs.append(str(a))
    return arqs


def _montar(arqs: list, saida, rapido: bool) -> float:
    from pptx import Presentation
    from pptx.util import Inches
    ap = Presentation()
    if rapido:
        acelerar(ap)
    t = time.perf_counter()
    for k in range(0, len(arqs), 4):
        s = ap.slides.add_slide(ap.slide_layouts[5])
        for j, a in enumerate(arqs[k:k + 4] + [arqs[0]]):          # a 1ª imagem repetida em todo slide
            s.shapes.add_picture(a, Inches(j), Inches(1), Inches(1), Inches(0.6))
    dt = time.perf_counter() - t
    ap.save(str(saida))
    return dt


def _partes(arq) -> dict:
    with zipfile.ZipFile(arq) as z:
        return {n: z.read(n) for n in z.namelist() if n != "docProps/core.xml"}


def test_pptx_igual_com_indice(tmp_path):
    arqs = _imagens(tmp_path, 40)
    _montar(arqs, tmp_path / "a.pptx", False)
    _montar(arqs, tmp_path / "b.pptx", True)
    a, b = _partes(tmp_path / "a.pptx"), _partes(tmp_path / "b.pptx")
    assert a == b
    assert sum(n.startswith("ppt/media/image") for n in a) == 40       # a repetida não vira outra parte


def _com_buraco(arqs, rapido: bool) -> list:
    """Pacote que já tem imagens (image1, image3 — buraco no 2): a nova ocupa o buraco, a repetida não cria parte."""
    from pptx import Presentation
    from pptx.opc.packuri import PackURI
    from pptx.util import Inches
    ap = Presentation()
    s = ap.slides.add_slide(ap.slide_layouts[5])
    for a in arqs[:2]:
        s.shapes.add_picture(a, 0, 0, Inches(1), Inches(1))
    parte = next(p for p in ap.part.package.iter_parts() if p.partname == "/ppt/media/image2.png")
    parte.partname = PackURI("/ppt/media/image3.png")
    if rapido:
        acelerar(ap)
    for a in (arqs[2], arqs[0], arqs[1], arqs[3]):
        s.shapes.add_picture(a, 0, 0, Inches(1), Inches(1))
    return [(sh.image.sha1, sh._element.blip_rId) for sh in s.shapes if sh.shape_type == 13] + \
        sorted((p.partname, p.blob) for p in ap.part.package.iter_parts() if p.partname.startswith("/ppt/media/image"))


def test_indice_reaproveita_buraco_e_existentes(tmp_path):
    arqs = _imagens(tmp_path, 4)
    lento, rapido = _com_buraco(arqs, False), _com_buraco(arqs, True)
    assert rapido == lento
    assert [n for n, _ in lento[-4:]] == [f"/ppt/media/image{k}.png" for k in (1, 2, 3, 4)]


def test_indice_mais_rapido(tmp_path):
    arqs = _imagens(tmp_path, 400)
    lento = _montar(arqs, tmp_path / "a.pptx", False)
    rapido = min(_montar(arqs, tmp_path / f"b{k}.pptx", True) for k in range(2))
    assert rapido < 0.5 * lento, (rapido, lento)
