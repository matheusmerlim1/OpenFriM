"""Rodada 28 de tempo — o .docx da memória gravado sem comprimir de novo as figuras PNG (nucleo/docx_salvar): o save
do python-docx passava o zlib nas ~300 figuras do galpão (0,34 de 0,44 s). As partes do pacote são as mesmas, na
mesma ordem e com os mesmos bytes do doc.save; só as imagens vão guardadas (ZIP_STORED)."""
import io
import zipfile

import numpy as np
import pytest

docx = pytest.importorskip("docx")
Image = pytest.importorskip("PIL.Image")

from nucleo.docx_salvar import JA_COMPRIMIDAS, salvar  # noqa: E402


def _doc(tmp_path, n=6):
    from docx.shared import Cm
    d = docx.Document()
    d.add_heading("Memória", 1)
    rng = np.random.default_rng(3)
    for k in range(n):
        arq = tmp_path / f"f{k}.png"
        Image.fromarray(rng.integers(0, 255, (120, 160, 3), dtype=np.uint8)).save(arq)
        d.add_picture(str(arq), width=Cm(8))
        t = d.add_table(rows=2, cols=3)
        t.cell(0, 0).text = f"barra {k}"
        d.add_paragraph(f"Figura {k} — ação")
    return d


def _membros(dados: bytes) -> list:
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        return [(i.filename, i.compress_type, z.read(i.filename)) for i in z.infolist()]


def test_mesmas_partes_e_imagens_sem_recompressao(tmp_path):
    a, b = io.BytesIO(), io.BytesIO()
    _doc(tmp_path).save(a)
    salvar(_doc(tmp_path), b)
    ma, mb = _membros(a.getvalue()), _membros(b.getvalue())
    assert [(n, x) for n, _, x in ma if "core.xml" not in n] == [(n, x) for n, _, x in mb if "core.xml" not in n]
    assert [n for n, _, _ in ma] == [n for n, _, _ in mb]
    for nome, tipo, _ in mb:
        esperado = zipfile.ZIP_STORED if nome.endswith(JA_COMPRIMIDAS) else zipfile.ZIP_DEFLATED
        assert tipo == esperado, nome
    assert sum(n.endswith(".png") for n, _, _ in mb) == 6
    lido = docx.Document(io.BytesIO(b.getvalue()))           # abre de novo (python-docx)
    assert len(lido.inline_shapes) == 6 and lido.tables[2].cell(0, 0).text == "barra 2"


def test_sem_as_pecas_do_python_docx_usa_o_save(tmp_path):
    class Falso:
        part = None                                          # doc.part.package → AttributeError
        salvo = None

        def save(self, saida):
            self.salvo = saida
    f = Falso()
    salvar(f, tmp_path / "x.docx")
    assert f.salvo == tmp_path / "x.docx"
