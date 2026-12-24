"""Rodada 16: figura nova no Word sem o O(n²) do python-docx (documento.imagens_rapidas) — o SHA1 de cada imagem
uma vez só e o próximo nome livre pelo conjunto dos números usados. Mesmo .docx (partes, nomes, XML) do jeito dele,
com imagens repetidas (a parte é reaproveitada) e nomes reaproveitados."""
import io
import zipfile

import pytest

docx = pytest.importorskip("docx")
Image = pytest.importorskip("PIL.Image")

from docx.parts import image as IP  # noqa: E402

from nucleo.memoria_calculo.documento import ids_rapidos, imagens_rapidas  # noqa: E402


def _png(k: int) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (8 + k % 5, 6), (k * 7 % 256, k * 13 % 256, 90)).save(b, "PNG")
    return b.getvalue()


def _gerar(rapido: bool, imagens) -> bytes:
    d = docx.Document()
    ids_rapidos(d)
    if rapido:
        imagens_rapidas(d)
    for png in imagens:
        d.add_picture(io.BytesIO(png))
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def _conteudo(z: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(z)) as f:
        return {n: f.read(n) for n in f.namelist()}


def test_mesmo_docx_e_sha1_uma_vez_por_imagem(monkeypatch):
    imagens = [_png(k) for k in range(40)] + [_png(3), _png(17), _png(3)]     # repetidas: a mesma parte
    antes = _conteudo(_gerar(False, imagens))
    n = []
    orig = IP.ImagePart.sha1

    def contar(self):
        n.append(1)
        return orig.fget(self)
    monkeypatch.setattr(IP.ImagePart, "sha1", property(contar))
    depois = _conteudo(_gerar(True, imagens))
    assert antes == depois
    assert sum(k.startswith("word/media/") for k in depois) == 40
    assert len(n) == 40                                        # o jeito dele: 40·39/2 + 3·40


def test_nome_livre_reaproveitado_como_no_python_docx():
    d = docx.Document()
    imagens_rapidas(d)
    partes = d.part.package.image_parts
    for k in range(4):
        d.add_picture(io.BytesIO(_png(k)))
    del partes._image_parts[1]                                  # image2 sai: o próximo nome é o 2 de novo
    assert str(partes._next_image_partname("png")) == "/word/media/image2.png"
    assert str(type(partes).__mro__[1]._next_image_partname(partes, "png")) == "/word/media/image2.png"


def test_nome_livre_sem_varrer_todas_as_partes(monkeypatch):
    """r26: os números usados ficam guardados — o nome da figura nova não varre todas as partes já postas (720
    figuras = 1,4 s); os mesmos nomes do python-docx, conferidos no 1º teste."""
    d = docx.Document()
    imagens_rapidas(d)
    partes = d.part.package.image_parts
    base = type(partes).__mro__[1]
    n = []
    orig = base.__iter__
    monkeypatch.setattr(base, "__iter__", lambda self: (n.append(1), orig(self))[1])
    for k in range(60):
        d.add_picture(io.BytesIO(_png(k)))
    assert not n
    assert [str(p.partname) for p in partes._image_parts] == [f"/word/media/image{k}.png" for k in range(1, 61)]
