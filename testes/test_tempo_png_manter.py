"""Documentos do relatório no 2º plano (rodada 37 de tempo): o Word tomava (e soltava) os PNG recém-gravados e o
SMath e o PowerPoint abriam do disco as mesmas figuras — a 1ª abertura de um arquivo novo passa pelo antivírus
(~3 ms; 800 no andaime: ~2,5 s). Dentro de png_fundo.manter() (Relatorio.escrever) os bytes ficam para os três e
saem no fim. O SMath e o PowerPoint saem iguais byte a byte aos de ler do disco. Usuário simulado andaime/iniciante:
documentos no fundo 15,2 → 13,4 s."""
import io
import re

import numpy as np
from PIL import Image

from nucleo import png_fundo as PF
from nucleo import pptx_rapido


def _png(tmp_path, nome, valor):
    p = tmp_path / nome
    PF.gravar(np.full((40, 60, 3), valor, np.uint8), p)        # fora do lote: grava e guarda os bytes
    return p


def test_manter_nao_solta_e_solta_no_fim(tmp_path):
    PF.soltar_bytes()
    p = _png(tmp_path, "a.png", 10)
    dados = p.read_bytes()
    with PF.manter():
        with PF.manter():                                       # aninhado: o de fora manda
            assert PF.tomar(p) == dados and PF.tomar(p) == dados
        assert PF.tomar(p) == dados
    assert PF._bytes == {} and PF.tomar(p) is None              # fim do bloco: saíram
    q = _png(tmp_path, "b.png", 20)
    assert PF.tomar(q) == q.read_bytes() and PF.tomar(q) is None   # fora do bloco: como antes (1× só)


def _pptx(caminhos):
    from pptx import Presentation
    from pptx.util import Emu
    ap = pptx_rapido.acelerar(Presentation())
    s = ap.slides.add_slide(ap.slide_layouts[6])
    for c in caminhos:
        s.shapes.add_picture(str(c), Emu(0), Emu(0))
    buf = io.BytesIO()
    ap.save(buf)
    return buf.getvalue()


def test_pptx_e_smath_iguais_da_memoria_e_do_disco(tmp_path):
    from nucleo.smath.relatorio import Relatorio
    PF.soltar_bytes()
    ps = [_png(tmp_path, f"f{k}.png", 30 * k) for k in range(3)]

    def smath():
        r = Relatorio("t")
        r.imagens([(str(p), f"Figura {k}") for k, p in enumerate(ps)], colunas=2)
        return re.sub(r"<id>[^<]*</id>", "", r.xml())          # o id do documento é novo a cada um
    with PF.manter():
        assert all(k in PF._bytes for k in map(PF._chave, ps))
        mem_pptx, mem_sm = _pptx(ps), smath()
    assert PF._bytes == {}
    disco_pptx, disco_sm = _pptx(ps), smath()                   # nada guardado: lê do disco (o de antes)
    assert mem_sm == disco_sm
    from zipfile import ZipFile
    za, zb = ZipFile(io.BytesIO(mem_pptx)), ZipFile(io.BytesIO(disco_pptx))
    assert za.namelist() == zb.namelist()
    for n in za.namelist():
        if not n.startswith("docProps/core"):                   # data de criação/modificação
            assert za.read(n) == zb.read(n), n
    with Image.open(io.BytesIO(za.read("ppt/media/image1.png"))) as im:
        assert im.size == (60, 40)


def test_escala_de_cores_nao_regravada_no_mesmo_arquivo(tmp_path, monkeypatch):
    from nucleo import pptx_analises as PA
    leg = {"titulo": "Razão", "mapa": "jet", "lo": 0.0, "hi": 1.0, "n_cores": 8, "notas": {0.0: "0", 1.0: "1"},
           "maxmin_txt": "máx. 0,9"}
    arq = tmp_path / "e.png"
    PF.soltar_bytes()
    PA.legenda_png(leg, tmp_path / "x.png")                    # no cache das escalas
    escritas = []
    orig = PF._escrever
    monkeypatch.setattr(PF, "_escrever", lambda d, p: (escritas.append(p), orig(d, p))[1])
    with PF.manter():
        PA.legenda_png(leg, arq)                               # o Word: grava
        PA.legenda_png(leg, arq)                               # o SMath: o mesmo arquivo, já com estes bytes
        assert len(escritas) == 1 and arq.read_bytes() == (tmp_path / "x.png").read_bytes()
    PA.legenda_png(leg, arq)                                   # fora do bloco (bytes soltos): grava como antes
    assert len(escritas) == 2
