"""Exportação das folhas do detalhamento para DXF (ezdxf; abre no AutoCAD e nos visualizadores de DXF).

Tudo em mm de papel (as vistas já na escala de cada uma, como o desenho impresso), unidades do arquivo = mm. Cada
folha no espaço do modelo, lado a lado (folha k começa em x = k·(largura + 50)). Camadas: MOLDURA, CARIMBO, VISTAS,
COTAS, BALOES, TABELA, TEXTO. Cotas como linhas + setas (sólidos) + texto; textos em TEXT com o estilo OPENFRIM
(Arial). A imagem do carimbo vai como IMAGE ligada ao arquivo; a assinatura protegida por senha não vai para o DXF
(não fica em claro num arquivo editável).

Tempo: os lotes de linhas das vistas (~140 mil LINE num galpão) saem como texto (_Lotes): a 1ª linha de cada lote
é criada pelo ezdxf e as outras copiam o texto dela com os handles reservados na mesma ordem — arquivo igual byte a
byte ao de criar todas pelo ezdxf (documento(des) sem lotes, usado pelos testes que consultam as entidades)."""
from __future__ import annotations

from pathlib import Path

from nucleo.detalhe import formatos as F, primitivas as PR

ALINHA = {"eb": "BOTTOM_LEFT", "cb": "BOTTOM_CENTER", "db": "BOTTOM_RIGHT", "em": "MIDDLE_LEFT",
          "cm": "MIDDLE_CENTER", "dm": "MIDDLE_RIGHT"}
PESO = {PR.FINA: 13, PR.MEDIA: 25, PR.GROSSA: 50}
PESOS_DXF = (0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211)
ESPACO_FOLHAS = 50.0
LTSCALE_CENTRO = 5.0          # CENTER do ezdxf (traço 1,25 + 0,25 …) × 5 ≈ traço-ponto de 8 mm do papel


def _peso(e: float) -> int:
    if e in PESO:
        return PESO[e]
    v = e * 100                                         # o DXF só aceita os pesos padrão
    return min(PESOS_DXF[1:], key=lambda p: abs(p - v))


class _Lotes(list):
    """[(handle da 1ª linha, handle da 2ª (int), [[x1, y1, x2, y2], …] das demais)] das linhas que vão como texto
    no arquivo; os handles das demais são reservados de uma vez (os mesmos que o ezdxf daria, na ordem)."""

    def guardar(self, msp, segs, ox, oy, at) -> bool:
        if len(segs) < 2:
            return False
        xy = (segs.reshape(-1, 4) + (ox, oy, ox, oy)).tolist()
        e = msp.add_line(xy[0][:2], xy[0][2:], dxfattribs=at)
        hs = msp.doc.entitydb.handles
        h1 = int(str(hs), 16)
        hs.reset("%X" % (h1 + len(xy) - 1))
        self.append((e.dxf.handle, h1, xy[1:]))
        return True

    def inserir(self, s: str) -> str | None:
        """Texto do DXF com as linhas dos lotes logo depois da 1ª de cada um; None = formato inesperado."""
        partes, cur = [], 0
        for h0, h1, resto in self:
            cab = f"  0\nLINE\n  5\n{h0}\n"
            i = s.find(cab, cur)
            j = s.find("\n  0\n", i) + 1
            if i < 0 or j <= 0:
                return None
            ent = s[i:j]
            k = ent.find("100\nAcDbLine\n") + 13
            if k < 13 or not ent.endswith(" 31\n0.0\n"):
                return None
            meio = ent[len(cab):k]
            partes += [s[cur:j], "".join(f"  0\nLINE\n  5\n{h:X}\n{meio} 10\n{a}\n 20\n{b}\n 30\n0.0\n 11\n{c}\n"
                                         f" 21\n{d}\n 31\n0.0\n" for h, (a, b, c, d) in enumerate(resto, h1))]
            cur = j
        return "".join(partes + [s[cur:]])


def _prims(msp, g, ox, oy, lotes=None):
    from ezdxf.enums import TextEntityAlignment
    at = {"layer": g.camada}
    if g.cor:
        at["true_color"] = int(g.cor.lstrip("#"), 16)
    for p in g.prims:
        t = p[0]
        if t == "l":
            msp.add_line((ox + p[1], oy + p[2]), (ox + p[3], oy + p[4]), dxfattribs=dict(at, lineweight=_peso(p[5])))
        elif t in ("ls", "lc", "le"):
            a2 = dict(at, lineweight=_peso(p[2]))
            if t == "le":                                   # eixo/linha de centro: traço-ponto, camada própria
                a2.update(layer="EIXOS", linetype="CENTER", ltscale=LTSCALE_CENTRO)
            if t == "lc":                                   # lote com cor própria (perfil colorido por família)
                a2["true_color"] = int(str(p[3]).lstrip("#"), 16)
            segs = p[1].reshape(-1, 2, 2)
            if lotes is not None and lotes.guardar(msp, segs, ox, oy, a2):
                continue
            for (x1, y1), (x2, y2) in segs:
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


def documento(des, lotes: _Lotes | None = None):
    import ezdxf
    from ezdxf import units
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.styles.add("OPENFRIM", font="arial.ttf")
    for nome in PR.CAMADAS:
        doc.layers.add(nome)
    doc.layers.get("EIXOS").dxf.linetype = "CENTER"
    msp = doc.modelspace()
    ox = 0.0
    for k, fo in enumerate(des.folhas):
        for g, (ax, ay) in PR.absolutas(PR.grupos(des, k)):
            _prims(msp, g, ox + ax, ay, lotes)
        ox += F.tamanho(fo.formato)[0] + ESPACO_FOLHAS
    return doc


def exportar(des, arquivo) -> Path:
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    lotes = _Lotes()
    doc = documento(des, lotes)
    if not lotes:
        doc.saveas(arquivo)
        return arquivo
    import io
    buf = io.StringIO()
    doc.write(buf)
    texto = lotes.inserir(buf.getvalue())
    if texto is None:                                    # formato do ezdxf mudou: tudo pelo ezdxf, como antes
        doc = documento(des)
        doc.saveas(arquivo)
        return arquivo
    with open(arquivo, "wt", encoding=doc.output_encoding, errors="dxfreplace") as fp:
        fp.write(texto)
    return arquivo
