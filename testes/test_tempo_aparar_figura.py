"""Rodada 13 de tempo (23/dez): figura com o branco cortado (cargas da memória, imagens do PowerPoint) recortada na
memória e gravada UMA vez (imagem_analise(aparar=True)) — antes o screenshot gravava o PNG e aparar_margens o lia e
gravava de novo. O PNG sai igual byte a byte."""
from PIL import Image

from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def test_png_recortado_uma_vez_igual_ao_de_antes(j, tmp_path, monkeypatch):  # noqa: F811
    from nucleo.pptx_analises import aparar_margens
    portico(j, "NBR 8800:2008")
    antes, novo = tmp_path / "antes.png", tmp_path / "novo.png"
    j.imagem_analise(antes, "SC", "Cargas", camera="iso", marcar={"valores": True}, setas_memoria=True)
    aparar_margens(antes)
    from nucleo import png_fundo as PF               # r26: comprimido 1× por png_fundo (arquivo + cache)
    gravados = []
    cod = PF.codificar
    monkeypatch.setattr(PF, "codificar", lambda im: (gravados.append(1), cod(im))[1])
    j.imagem_analise(novo, "SC", "Cargas", camera="iso", marcar={"valores": True}, setas_memoria=True, aparar=True)
    assert len(gravados) == 1
    assert novo.read_bytes() == antes.read_bytes()
    with Image.open(novo) as im:
        assert im.size != (1600, 1000)                                  # recortado


def test_figuras_da_memoria_e_do_pptx_recortadas_pela_imagem():
    from pathlib import Path
    txt = (Path(__file__).resolve().parents[1] / "interface" / "janela" / "imagens_figura.py").read_text("utf-8")
    assert "aparar_margens" not in txt and txt.count("aparar=True") == 2
