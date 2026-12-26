"""Rodada 38 de tempo: escala de cores do PowerPoint copiada do molde da mesma forma (nucleo/pptx_legenda_molde).

A 1ª escala de cada forma (posição, fator > 1, nº de faixas, nº de linhas de cada texto) é montada forma a forma pelo
python-pptx e guardada; as seguintes são cópias com ids, nomes padrão, textos, cores e alturas trocados. O XML de
cada slide tem de ser o MESMO da montagem forma a forma de antes — com outras formas antes no slide, com um id
livre no meio (o grupo pega o 1º livre, as formas o maior + 1), títulos de várias linhas e valores fora da faixa.
Texto com linha vazia ou caractere de controle: montada como antes (o python-pptx o escreve de outro jeito)."""
from __future__ import annotations

import time

import pytest
from lxml import etree

from nucleo import pptx_analises as PA
from nucleo import pptx_legenda_molde as LM


def _leg(k: int, n: int = 12, acima: bool = False, titulo: str | None = None, maxmin: str | None = None) -> dict:
    lo, hi = -1.0 - k, 3.0 + 0.5 * k
    return {"titulo": titulo if titulo is not None else f"Razão {k} (—)\nELU-{k:02d}",
            "mapa": ("jet", "viridis")[k % 2], "n_cores": n, "lo": lo, "hi": hi, "acima": acima,
            "notas": {lo: f"{lo:.2f}", 0.0: "0", hi / 2: f"{hi / 2:.3f}", hi: f"{hi:.2f}", hi + 7: "fora"},
            "maxmin_txt": maxmin if maxmin is not None else f"Máx.: {hi:.2f}\nMín.: {lo:.2f}"}


def _slides(legs: list, molde: bool) -> list[bytes]:
    from pptx import Presentation
    from pptx.util import Inches
    ap = Presentation()
    LM._MOLDES.clear()
    for k, leg in enumerate(legs):
        s = ap.slides.add_slide(ap.slide_layouts[5])
        s.shapes.title.text = f"Slide {k}"
        caixas = [s.shapes.add_textbox(Inches(1), Inches(1 + j), Inches(2), Inches(0.5)) for j in range(1 + k % 3)]
        if k % 4 == 3:                                     # id livre no meio do slide
            el = caixas[0]._element
            el.getparent().remove(el)
        if molde:
            PA.legenda(s, leg, Inches(10.95), Inches(1.5), Inches(4.3))
        else:                                              # forma a forma, como antes da r38
            g = s.shapes.add_group_shape()
            g.name = "Legenda (escala de cores)"
            PA._legenda_formas(g.shapes, leg, Inches(10.95), Inches(1.5), Inches(4.3))
        s.shapes.add_textbox(Inches(0.2), Inches(7), Inches(1), Inches(0.3)).text_frame.text = "depois"
    LM._MOLDES.clear()
    return [etree.tostring(s._element) for s in ap.slides]


LEGS = [_leg(0), _leg(1), _leg(2), _leg(3, acima=True), _leg(4, acima=True), _leg(5), _leg(6, n=20), _leg(7, n=20),
        _leg(8, titulo="Uma linha só"), _leg(9, titulo="Outra linha"), _leg(10), _leg(11, acima=True),
        _leg(12, maxmin="Máx.: 1\n\nMín.: 0"), _leg(13, titulo="tab\taqui\nx"), _leg(14, titulo="tab\taqui\nx"),
        _leg(15), _leg(16)]


def test_mesmo_xml_da_montagem_forma_a_forma():
    assert _slides(LEGS, True) == _slides(LEGS, False)


def test_copia_do_molde_sem_montar_formas(monkeypatch):
    from pptx import Presentation
    from pptx.util import Inches
    ap = Presentation()
    LM._MOLDES.clear()
    s = ap.slides.add_slide(ap.slide_layouts[5])
    PA.legenda(s, _leg(1), Inches(10.95), Inches(1.5), Inches(4.3))
    montadas = []
    orig = PA._legenda_formas
    monkeypatch.setattr(PA, "_legenda_formas", lambda *a: (montadas.append(1), orig(*a))[1])
    for k in (2, 3, 4):                                    # mesma forma: cópias
        PA.legenda(ap.slides.add_slide(ap.slide_layouts[5]), _leg(k), Inches(10.95), Inches(1.5), Inches(4.3))
    assert not montadas
    PA.legenda(ap.slides.add_slide(ap.slide_layouts[5]), _leg(5, titulo="a\n\nb"), Inches(10.95), Inches(1.5),
               Inches(4.3))                                # linha vazia: montada como antes
    assert montadas == [1]
    LM._MOLDES.clear()


@pytest.mark.parametrize("txt", ["", "a\n", "x\x07y", "a\vb"])
def test_textos_que_o_python_pptx_escreve_diferente_nao_vao_pelo_molde(txt):
    assert LM.textos(_leg(1, titulo=txt), []) is None


def test_mais_rapido():
    legs = [_leg(k % 2 * 2) for k in range(40)]
    _slides(legs[:2], True)
    t = time.perf_counter()
    _slides(legs, False)
    antes = time.perf_counter() - t
    t = time.perf_counter()
    _slides(legs, True)
    depois = time.perf_counter() - t
    assert depois < 0.8 * antes, (depois, antes)
