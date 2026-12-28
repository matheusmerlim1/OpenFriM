"""Slides das análises no PowerPoint: uma por resultado (combinação × vista) com 4 imagens (superior, frontal,
perspectiva, isométrica), cada peça editável em separado — título no espaço de título, a linha do resultado numa
caixa de texto, cada imagem com a sua legenda e a escala de cores desenhada com formas do próprio PowerPoint
(faixas coloridas, valores, máx./mín.), agrupadas, em vez de "queimada" na imagem."""
from __future__ import annotations

import functools
import threading

ANGULOS = (("xy", "Superior"), ("xz", "Frontal"), ("perspectiva", "Perspectiva"), ("isometrica", "Isométrica"))
TAMANHO_IMAGEM = (1400, 720)                     # proporção da célula 2×2 do slide


def aparar_margens(arq, folga: float = 0.04) -> tuple[int, int]:
    """Corta o branco em volta do desenho (com uma folga), para o modelo ocupar a imagem no slide."""
    from PIL import Image
    with Image.open(arq) as im:
        rgb = im.convert("RGB")
    out = aparar(rgb, folga)
    if out is not rgb:
        out.save(arq)
    return out.size


def aparar(rgb, folga: float = 0.04):
    """A imagem RGB (PIL) sem o branco em volta (com uma folga); a mesma imagem se for toda branca. Usada direto na
    imagem da tela (interface: imagem_analise(aparar=True)) — o PNG é gravado uma vez só (rodada 13 de tempo)."""
    from PIL import ImageChops                      # r26: |v − 255| = 255 − v (invert) — a mesma caixa, ~12× mais
    caixa = ImageChops.invert(rgb).getbbox()        # rápido que a diferença com uma imagem branca nova
    if not caixa:
        return rgb
    x0, y0, x1, y1 = caixa
    f = int(folga * max(x1 - x0, y1 - y0)) + 4
    return rgb.crop((max(x0 - f, 0), max(y0 - f, 0), min(x1 + f, rgb.width), min(y1 + f, rgb.height)))


def _cores(mapa: str, n: int) -> list[tuple[int, int, int]]:
    """n cores do mapa (do valor menor para o maior), como o VTK/pyvista as usa (r38: as mesmas contas 1× por mapa e
    nº de cores — 2 por escala, 160 escalas no relatório do andaime)."""
    return list(_cores_mapa(mapa, n))


@functools.lru_cache(maxsize=256)
def _cores_mapa(mapa: str, n: int) -> tuple:
    import matplotlib
    cm = matplotlib.colormaps[mapa]
    return tuple(tuple(int(round(255 * c)) for c in cm((k + 0.5) / n)[:3]) for k in range(n))


def _texto(shapes, x, y, w, h, txt, tam=11, negrito=False, alinhar=None, nome=None):
    from pptx.util import Pt
    cx = shapes.add_textbox(x, y, w, h)
    tf = cx.text_frame
    tf.word_wrap = True
    for k, linha in enumerate(str(txt).split("\n")):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        p.text = linha
        p.font.size = Pt(tam)
        p.font.bold = negrito
        if alinhar is not None:
            p.alignment = alinhar
    if nome:
        cx.name = nome
    return cx


def legenda(slide, leg: dict, x, y, h):
    """Escala de cores como formas agrupadas: título, faixas, valores das marcas, '> 1' (fator) e máx./mín.
    r34: a caixa do grupo é recalculada uma vez, no fim (o python-pptx a refazia a cada forma, varrendo todas as
    anteriores: ~2/3 do tempo do PowerPoint do andaime) — a mesma caixa, que só depende das formas. r38: a escala da
    mesma forma de uma anterior sai do molde dela (nucleo/pptx_legenda_molde) — o mesmo XML."""
    from pptx.util import Inches
    from . import pptx_legenda_molde as LM
    n = min(int(leg.get("n_cores") or 0) or 16, 24)
    lo, hi = leg["lo"], leg["hi"]
    linhas = LM.textos(leg, [(v, t) for v, t in sorted(leg["notas"].items()) if lo - 1e-9 <= v <= hi + 1e-9])
    chave = LM.forma(leg, n, linhas, x, y, h) if linhas is not None else None
    if chave is not None:
        cores, topo, hf = _cores(leg["mapa"], n), y + Inches(0.75), int(h / n)
        ys = [topo + int((hi - v) / ((hi - lo) or 1) * hf * n) - Inches(0.13) for v in sorted(leg["notas"])
              if lo - 1e-9 <= v <= hi + 1e-9]
        g = LM.copiar(slide, chave, linhas, ["%02X%02X%02X" % cores[n - 1 - k] for k in range(n)], ys)
        if g is not None:
            return g
    g = slide.shapes.add_group_shape()
    g.name = "Legenda (escala de cores)"
    sh = g.shapes
    sh._recalculate_extents = _nada                       # atributo da instância: só neste grupo
    try:
        _legenda_formas(sh, leg, x, y, h)
    finally:
        del sh._recalculate_extents
        sh._recalculate_extents()
    if chave is not None:
        LM.guardar(chave, g)
    return g


def _nada() -> None:
    return None


def _legenda_formas(sh, leg: dict, x, y, h) -> None:
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR
    from pptx.util import Emu, Inches
    _texto(sh, x, y, Inches(2.2), Inches(0.55), leg["titulo"], 11, True, nome="Legenda — título")
    topo = y + Inches(0.75)
    larg = Inches(0.35)
    n = min(int(leg.get("n_cores") or 0) or 16, 24)
    cores = _cores(leg["mapa"], n)
    hf = int(h / n)
    if leg.get("acima"):                                  # fator > 1 (cor própria, como no SAP)
        r = sh.add_shape(MSO_SHAPE.RECTANGLE, x, topo - Inches(0.3), larg, Inches(0.22))
        r.fill.solid()
        r.fill.fore_color.rgb = RGBColor(255, 0, 255)
        r.line.fill.background()
        r.name = "Legenda — acima de 1"
        _texto(sh, x + larg + Inches(0.08), topo - Inches(0.36), Inches(0.9), Inches(0.3), "> 1", 10)
    for k in range(n):                                    # de cima (maior) para baixo (menor)
        c = cores[n - 1 - k]
        r = sh.add_shape(MSO_SHAPE.RECTANGLE, x, topo + k * hf, larg, Emu(hf))
        r.fill.solid()
        r.fill.fore_color.rgb = RGBColor(*c)
        r.line.fill.background()
        r.name = f"Legenda — faixa {k + 1}"
    lo, hi = leg["lo"], leg["hi"]
    for v, txt in sorted(leg["notas"].items()):
        if not lo - 1e-9 <= v <= hi + 1e-9:
            continue
        yy = topo + int((hi - v) / ((hi - lo) or 1) * hf * n)
        cx = _texto(sh, x + larg + Inches(0.08), yy - Inches(0.13), Inches(1.5), Inches(0.26), txt, 10)
        cx.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        cx.text_frame.margin_top = cx.text_frame.margin_bottom = 0
        cx.name = f"Legenda — valor {txt}"
    _texto(sh, x, topo + hf * n + Inches(0.12), Inches(2.2), Inches(0.5), leg["maxmin_txt"], 10,
           nome="Legenda — máx./mín.")


def slide_analise(ap, titulo: str, cab: str, vistas: list[tuple[str, str]], leg: dict | None):
    """Um slide: título, linha do resultado, até 4 imagens (2×2) com legenda própria e a escala de cores à direita."""
    import io
    from PIL import Image
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Inches, Pt
    from .png_fundo import tomar
    s = ap.slides.add_slide(ap.slide_layouts[5])          # só título
    s.shapes.title.text = titulo
    s.shapes.title.text_frame.paragraphs[0].font.size = Pt(26)
    t = s.shapes.title                                    # posição completa (só top/height zera a largura)
    t.left, t.top, t.width, t.height = Inches(0.4), Inches(0.2), ap.slide_width - Inches(0.8), Inches(0.75)
    if cab:
        _texto(s.shapes, Inches(0.4), Inches(1.0), Inches(12.5), Inches(0.4), cab, 12, nome="Resultado (texto)")
    x0, y0, W, H = Inches(0.35), Inches(1.45), Inches(10.3), Inches(5.9)
    cw, ch = W // 2, H // 2
    leg_txt = Inches(0.3)
    for k, (nome, arq) in enumerate(vistas[:4]):
        cx, cy = x0 + (k % 2) * cw, y0 + (k // 2) * ch
        dados = tomar(str(arq))                           # r37: o PNG recém-gravado, da memória (sem antivírus)
        with Image.open(io.BytesIO(dados) if dados else arq) as im:
            w, h = im.size
        esc = min((cw - Inches(0.1)) / w, (ch - leg_txt - Inches(0.05)) / h)
        lw, lh = int(w * esc), int(h * esc)
        pic = s.shapes.add_picture(str(arq), Emu(int(cx + (cw - lw) / 2)), Emu(int(cy)), Emu(lw), Emu(lh))
        pic.name = f"Imagem — {nome}"
        _texto(s.shapes, cx, cy + lh, cw, leg_txt, nome, 11, True, PP_ALIGN.CENTER, nome=f"Legenda da imagem — {nome}")
    if leg:
        legenda(s, leg, Inches(10.95), Inches(1.5), Inches(4.3))
    return s


def legenda_png(leg: dict, arq, altura_px: int = 520) -> str:
    """A mesma escala de cores (faixas, valores das marcas, '> 1', máx./mín.) como imagem PNG — para o Word e o
    SMath, onde não há formas editáveis como no PowerPoint. A mesma escala já feita vem do cache (nucleo.legenda_cache,
    r26): os mesmos bytes."""
    from pathlib import Path
    from . import legenda_cache as LC
    from .png_fundo import _escrever, guardar_bytes, ja_gravado
    from . import legenda_processo as LP              # tempo-58: a cópia da escala para este arquivo (outra
    LP.esperar_copia(arq)                              # análise, mesma escala), se mandada, termina antes
    ch = LC.chave(leg, altura_px)
    dados = LC.ler(ch)
    if dados is not None:
        if not ja_gravado(arq, dados):                 # r37: o mesmo arquivo do Word, no SMath: não regrava
            _escrever(dados, Path(arq))
            guardar_bytes(arq, dados)                  # o Word pega daqui (png_fundo.tomar)
        return str(arq)
    dados, gravados = LP.tomar(ch)
    if dados is None:
        dados = bytes_legenda(leg, altura_px)
    if not LP.gravado(arq, gravados):
        _escrever(dados, Path(arq))
    guardar_bytes(arq, dados)
    LC.gravar(ch, dados, disco=not LP.gravado(LC.arquivo(ch), gravados))
    return str(arq)


def bytes_legenda(leg: dict, altura_px: int = 520) -> bytes:
    """O PNG da escala de cores (sem cache) — aqui ou no processo das escalas (nucleo/legenda_processo, r39)."""
    n = min(int(leg.get("n_cores") or 0) or 16, 24)
    cores = _cores(leg["mapa"], n)
    lo, hi = leg["lo"], leg["hi"]
    dpi = 100
    with _TRAVA:                               # figura compartilhada: uma escala por vez (relatório em 2º plano)
        return _desenhar_legenda(leg, altura_px, dpi, n, cores, lo, hi)


def _desenhar_legenda(leg: dict, altura_px: int, dpi: int, n: int, cores: list, lo: float, hi: float) -> bytes:
    """PNG da escala (matplotlib) na figura reaproveitada. r38: os artistas (título, faixas, valores, máx./mín.)
    também ficam: com a mesma forma (fator > 1, nº de faixas, nº de valores) da escala anterior só os textos, as cores
    e a altura dos valores mudam (criar e tirar os artistas custava ~1/5 da escala); outra forma: refeitos na ordem
    de antes. O PNG é o mesmo, byte a byte."""
    import io
    fig, ax, guard = _eixos_legenda(altura_px, dpi)
    H = altura_px / dpi
    topo, base = H - 0.85, 0.75
    notas = [(v, txt) for v, txt in sorted(leg.get("notas", {}).items()) if lo - 1e-9 <= v <= hi + 1e-9]
    forma = (bool(leg.get("acima")), n, len(notas))
    if guard.get("forma") != forma:
        for a in [*ax.patches, *ax.texts]:
            a.remove()
        guard["forma"], guard["artistas"] = forma, _artistas_legenda(ax, H, forma, topo, base)
    tit, mais, faixas, valores, mm = guard["artistas"]
    tit.set_text(leg["titulo"])
    if mais is not None:
        mais.set_text("> 1")
    for r, c in zip(faixas, cores):
        r.set_color(tuple(x / 255 for x in c))
    for t, (v, txt) in zip(valores, notas):
        t.set_y(base + (v - lo) / ((hi - lo) or 1) * (topo - base))
        t.set_text(txt)
    mm.set_text(leg.get("maxmin_txt", ""))
    from nucleo.idioma.documentos import traduzir_figura
    traduzir_figura(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, facecolor="white")
    return buf.getvalue()


def _artistas_legenda(ax, H: float, forma: tuple, topo: float, base: float) -> tuple:
    """Artistas da escala na ordem de desenho de antes (título, '> 1', faixas de baixo para cima, valores, máx./mín.),
    com textos e cores provisórios (quem chama os troca)."""
    from matplotlib.patches import Rectangle
    acima, n, n_notas = forma
    hf = (topo - base) / n
    tit = ax.text(0.1, H - 0.08, "", va="top", ha="left", fontsize=10, fontweight="bold")
    mais = None
    if acima:                                  # add_artist = add_patch sem o limite dos dados (eixos fixos; r34)
        ax.add_artist(Rectangle((0.1, topo + 0.08), 0.35, 0.2, color=(1, 0, 1)))
        mais = ax.text(0.55, topo + 0.18, "", va="center", fontsize=9)
    faixas = [ax.add_artist(Rectangle((0.1, base + k * hf), 0.35, hf, color=(0, 0, 0))) for k in range(n)]
    valores = [ax.text(0.55, base, "", va="center", fontsize=9) for _ in range(n_notas)]
    mm = ax.text(0.1, base - 0.1, "", va="top", fontsize=9)
    return tit, mais, faixas, valores, mm


_TRAVA = threading.Lock()
_EIXOS: dict = {}          # (altura, dpi) → (figura, eixos, artistas) da escala de cores, reaproveitados (r34, r38)


def _eixos_legenda(altura_px: int, dpi: int):
    """Figura e eixos da escala em PNG, criados uma vez por tamanho (criar eixos custava ~7 ms por escala; 160 no
    relatório do andaime) — sem o pyplot (nada fica registrado); o PNG é o mesmo da figura nova de antes. r38: com
    canvas Agg próprio, o savefig não troca de canvas e o renderizador (e o cache de medidas de texto dele) fica."""
    e = _EIXOS.get((altura_px, dpi))
    if e is None:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        fig = Figure(figsize=(2.6, altura_px / dpi), dpi=dpi)
        FigureCanvasAgg(fig)
        ax = fig.add_axes((0, 0, 1, 1))
        ax.set_xlim(0, 2.6)
        ax.set_ylim(0, altura_px / dpi)
        ax.axis("off")
        e = _EIXOS[(altura_px, dpi)] = (fig, ax, {})
    return e


def arquivo_legenda(a: dict):
    """Onde vai o PNG da escala de cores da análise (ao lado das fotos dela); None = sem escala."""
    import re
    from pathlib import Path
    if not a.get("legenda") or not a.get("vistas"):
        return None
    pasta = Path(a["vistas"][0][1]).parent
    nome = re.sub(r'[\/:*?"<>|]+', " ", a["titulo"]).strip()
    return pasta / f"{nome} - escala de cores.png"


def legenda_da_analise(a: dict) -> str | None:
    """PNG da escala de cores de uma análise ({"titulo", "vistas", "legenda"}), ao lado das imagens dela."""
    arq = arquivo_legenda(a)
    return None if arq is None else legenda_png(a["legenda"], arq)
