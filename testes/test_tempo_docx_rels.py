"""Rodada 38 de tempo: relação de cada figura com o documento do Word sem a busca linear do python-docx
(nucleo/memoria_calculo/docx_rapido.rels_rapidas). O get_or_add dele compara com TODAS as relações já postas (835
figuras do andaime: 311 mil comparações). Com o índice, o .docx tem de sair IGUAL — mesmas relações, mesmos rId, o
mesmo document.xml — com figuras repetidas, relação externa (hiperlink) no meio e relação tirada no meio."""
from __future__ import annotations

import io
import zipfile

from PIL import Image

from nucleo.memoria_calculo import docx_rapido as DR


def _png(tmp_path, k: int) -> str:
    arq = tmp_path / f"f{k}.png"
    Image.new("RGB", (20 + k, 10), (k * 7 % 256, 40, 90)).save(arq)
    return str(arq)


def _doc(tmp_path, rapido: bool, tirar: bool = False) -> dict:
    import docx
    d = docx.Document()
    DR.ids_rapidos(d)
    DR.imagens_rapidas(d)
    if rapido:
        DR.rels_rapidas(d)
    figs = [_png(tmp_path, k) for k in range(12)]
    for k in range(40):
        d.add_paragraph(f"figura {k}")
        d.add_picture(figs[(k * 5) % 12])                 # repetidas: a mesma parte e a mesma relação
        if k == 10:
            d.part.relate_to("https://exemplo.invalido/x", docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK,
                             is_external=True)
        if tirar and k == 20:                              # relação tirada no meio (índice refeito)
            rid = next(r for r, rel in d.part.rels.items() if not rel.is_external and "image" in rel.reltype)
            del d.part.rels[rid]
    buf = io.BytesIO()
    d.save(buf)
    z = zipfile.ZipFile(buf)
    return {n: z.read(n) for n in z.namelist() if n != "docProps/core.xml"}


def test_docx_igual_ao_do_python_docx(tmp_path):
    assert _doc(tmp_path, True) == _doc(tmp_path, False)


def test_docx_igual_com_relacao_tirada_no_meio(tmp_path):
    assert _doc(tmp_path, True, tirar=True) == _doc(tmp_path, False, tirar=True)


def test_sem_varrer_as_relacoes(tmp_path, monkeypatch):
    import docx
    from docx.opc.rel import Relationships
    d = docx.Document()
    DR.imagens_rapidas(d)
    DR.rels_rapidas(d)
    vezes = []
    orig = Relationships._get_matching
    monkeypatch.setattr(Relationships, "_get_matching", lambda *a, **k: (vezes.append(1), orig(*a, **k))[1])
    for k in range(30):
        d.add_picture(_png(tmp_path, k))
    assert not vezes
