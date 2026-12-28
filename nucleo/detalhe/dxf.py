"""Exportação das folhas do detalhamento para DXF (ezdxf; abre no AutoCAD e nos visualizadores de DXF).

Tudo em mm de papel (as vistas já na escala de cada uma, como o desenho impresso), unidades do arquivo = mm. Cada
folha no espaço do modelo, lado a lado (folha k começa em x = k·(largura + 50)). Camadas: MOLDURA, CARIMBO, VISTAS,
COTAS, BALOES, TABELA, TEXTO. Cotas como linhas + setas (sólidos) + texto; textos em TEXT com o estilo OPENFRIM
(Arial). A imagem do carimbo vai como IMAGE ligada ao arquivo; a assinatura protegida por senha não vai para o DXF
(não fica em claro num arquivo editável)."""
from __future__ import annotations

from pathlib import Path

from nucleo.detalhe import formatos as F, primitivas as PR

ALINHA = {"eb": "BOTTOM_LEFT", "cb": "BOTTOM_CENTER", "db": "BOTTOM_RIGHT", "em": "MIDDLE_LEFT",
          "cm": "MIDDLE_CENTER", "dm": "MIDDLE_RIGHT"}
PESO = {PR.FINA: 13, PR.MEDIA: 25, PR.GROSSA: 50}
PESOS_DXF = (0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211)
ESPACO_FOLHAS = 50.0


def _peso(e: float) -> int:
    if e in PESO:
        return PESO[e]
    v = e * 100                                         # o DXF só aceita os pesos padrão
    return min(PESOS_DXF[1:], key=lambda p: abs(p - v))


def _prims(msp, g, ox, oy):
    from ezdxf.enums import TextEntityAlignment
    at = {"layer": g.camada}
    if g.cor:
        at["true_color"] = int(g.cor.lstrip("#"), 16)
    for p in g.prims:
        t = p[0]
        if t == "l":
            msp.add_line((ox + p[1], oy + p[2]), (ox + p[3], oy + p[4]), dxfattribs=dict(at, lineweight=_peso(p[5])))
        elif t in ("ls", "lc"):
            a2 = dict(at, lineweight=_peso(p[2]))
            if t == "lc":                                   # lote com cor própria (perfil colorido por família)
                a2["true_color"] = int(str(p[3]).lstrip("#"), 16)
            for (x1, y1), (x2, y2) in p[1].reshape(-1, 2, 2):
                msp.add_line((ox + x1, oy + y1), (ox + x2, oy + y2), dxfattribs=a2)
        elif t == "t":
            if not str(p[4]):
                continue
            e = msp.add_text(str(p[4]), height=p[3], rotation=p[6], dxfattribs=dict(at, style="OPENFRIM"))
            e.set_placement((ox + p[1], oy + p[2]), align=TextEntityAlignment[ALINHA.get(p[5], "BOTTOM_LEFT")])
        elif t == "c":
            msp.add_circle((ox + p[1], oy + p[2]), p[3], dxfattribs=dict(at, lineweight=_peso(p[4])))
        elif t == "p":
            pts = [(ox + x, oy + y) for x, y in p[1]]
            if p[2]:
                h = msp.add_hatch(color=7, dxfattribs=at)
                h.paths.add_polyline_path(pts, is_closed=True)
            else:
                msp.add_lwpolyline(pts, close=True, dxfattribs=at)
        elif t == "img" and isinstance(p[5], (str, Path)) and Path(p[5]).is_file():
            _imagem(msp, p, ox, oy, at)


def _imagem(msp, p, ox, oy, at):
    try:
        from PIL import Image
        with Image.open(p[5]) as im:
            w, h = im.size
    except (ImportError, OSError):
        return
    doc = msp.doc
    idef = doc.add_image_def(filename=str(Path(p[5]).resolve()), size_in_pixel=(w, h))
    s = min(p[3] / w, p[4] / h)
    msp.add_image(idef, insert=(ox + p[1] + (p[3] - w * s) / 2, oy + p[2] + (p[4] - h * s) / 2),
                  size_in_units=(w * s, h * s), dxfattribs=at)


def documento(des):
    import ezdxf
    from ezdxf import units
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.styles.add("OPENFRIM", font="arial.ttf")
    for nome in PR.CAMADAS:
        doc.layers.add(nome)
    msp = doc.modelspace()
    ox = 0.0
    for k, fo in enumerate(des.folhas):
        for g, (ax, ay) in PR.absolutas(PR.grupos(des, k)):
            _prims(msp, g, ox + ax, ay)
        ox += F.tamanho(fo.formato)[0] + ESPACO_FOLHAS
    return doc


def exportar(des, arquivo) -> Path:
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    documento(des).saveas(arquivo)
    return arquivo
