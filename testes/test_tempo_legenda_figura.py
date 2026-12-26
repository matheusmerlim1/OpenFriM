"""Rodada 34 de tempo: escala de cores das análises (nucleo/pptx_analises).

- PNG (Word e SMath): a figura e os eixos do matplotlib são criados uma vez por tamanho e reaproveitados (criar os
  eixos custava ~7 ms por escala; 160 no relatório do andaime) e as faixas entram sem o cálculo do limite dos dados
  (eixos fixos) — o PNG tem de ser byte a byte o da receita de antes (figura nova do pyplot e add_patch), também
  traduzido e com a faixa "> 1".
- PowerPoint: a caixa do grupo da escala é recalculada uma vez no fim, não a cada forma — o mesmo XML do slide."""
from __future__ import annotations

import io
import time

import pytest

from nucleo import legenda_cache as LC
from nucleo import pptx_analises as PA


def _leg(k: int, acima: bool = False) -> dict:
    hi = 1.0 + k
    return {"titulo": f"M3 (kN·m) {k}", "mapa": "jet" if k % 2 else "viridis", "n_cores": 10 + k % 7, "lo": -2.0,
            "hi": hi, "acima": acima, "notas": {-2.0: "-2", 0.0: "0", hi: f"{hi:.2f}", hi + 5: "fora"},
            "maxmin_txt": f"Máx.: {hi:.2f}  Mín.: -2"}


def _antiga(leg: dict, altura_px: int = 520) -> bytes:
    """A receita de antes da r34 (figura nova do pyplot a cada escala, add_patch)."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.patches import Rectangle
    n = min(int(leg.get("n_cores") or 0) or 16, 24)
    cores = PA._cores(leg["mapa"], n)
    lo, hi = leg["lo"], leg["hi"]
    dpi = 100
    fig = plt.figure(figsize=(2.6, altura_px / dpi), dpi=dpi)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 2.6)
    ax.set_ylim(0, altura_px / dpi)
    ax.axis("off")
    H = altura_px / dpi
    ax.text(0.1, H - 0.08, leg["titulo"], va="top", ha="left", fontsize=10, fontweight="bold")
    topo, base = H - 0.85, 0.75
    hf = (topo - base) / n
    if leg.get("acima"):
        ax.add_patch(Rectangle((0.1, topo + 0.08), 0.35, 0.2, color=(1, 0, 1)))
        ax.text(0.55, topo + 0.18, "> 1", va="center", fontsize=9)
    for k in range(n):
        ax.add_patch(Rectangle((0.1, base + k * hf), 0.35, hf, color=tuple(c / 255 for c in cores[k])))
    for v, txt in sorted(leg.get("notas", {}).items()):
        if lo - 1e-9 <= v <= hi + 1e-9:
            ax.text(0.55, base + (v - lo) / ((hi - lo) or 1) * (topo - base), txt, va="center", fontsize=9)
    ax.text(0.1, base - 0.1, leg.get("maxmin_txt", ""), va="top", fontsize=9)
    from nucleo.idioma.documentos import traduzir_figura
    traduzir_figura(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, facecolor="white")
    plt.close(fig)
    return buf.getvalue()


@pytest.mark.parametrize("idioma", [None, "en"])
def test_png_da_escala_igual_ao_de_antes(tmp_path, idioma):
    from nucleo import idioma as I
    I.definir(idioma)
    try:
        LC._memo.clear()
        for k, (acima, alt) in enumerate(((False, 520), (True, 520), (False, 400), (True, 520), (False, 520))):
            leg = _leg(k, acima)
            arq = PA.legenda_png(leg, tmp_path / f"l{k}.png", altura_px=alt)
            assert open(arq, "rb").read() == _antiga(leg, alt), (k, idioma)
        fig, ax, _ = PA._EIXOS[(520, 100)]                    # r38: os artistas ficam (só os da última forma)
        assert len(ax.texts) == 1 + 3 + 1 and len(ax.patches) == 10 + 4 % 7      # a 5ª: sem "> 1"
    finally:
        I.definir(None)
        LC._memo.clear()


def test_png_da_escala_mais_rapido(tmp_path):
    legs = [_leg(k, k % 3 == 0) for k in range(24)]
    PA.legenda_png(_leg(99), tmp_path / "aquece.png")
    _antiga(_leg(98))

    def nova():
        LC._memo.clear()
        t = time.perf_counter()
        for k, leg in enumerate(legs):
            PA.legenda_png(leg, tmp_path / f"n{k}.png")
        return time.perf_counter() - t

    def antiga():
        t = time.perf_counter()
        for leg in legs:
            _antiga(leg)
        return time.perf_counter() - t
    rap, lenta = min(nova() for _ in range(3)), min(antiga() for _ in range(3))
    LC._memo.clear()
    assert rap < 0.95 * lenta, (rap, lenta)


def _slides(n: int, de_uma_vez: bool) -> tuple[list, float]:
    from pptx import Presentation
    from pptx.util import Inches
    ap = Presentation()
    t = time.perf_counter()
    for k in range(n):
        s = ap.slides.add_slide(ap.slide_layouts[5])
        if de_uma_vez:
            PA.legenda(s, _leg(k, k % 2 == 0), Inches(10.95), Inches(1.5), Inches(4.3))
        else:                                                 # como antes: caixa refeita a cada forma
            g = s.shapes.add_group_shape()
            g.name = "Legenda (escala de cores)"
            PA._legenda_formas(g.shapes, _leg(k, k % 2 == 0), Inches(10.95), Inches(1.5), Inches(4.3))
    dt = time.perf_counter() - t
    from lxml import etree
    return [etree.tostring(s._element) for s in ap.slides], dt


def test_escala_no_pptx_mesmo_xml_e_mais_rapida():
    antes, t_antes = _slides(30, False)
    depois, t_depois = _slides(30, True)
    assert depois == antes
    assert b"chOff" in depois[0] and b"chExt" in depois[0]
    assert t_depois < 0.7 * t_antes, (t_depois, t_antes)
