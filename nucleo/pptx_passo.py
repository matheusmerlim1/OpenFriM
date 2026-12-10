"""Passo a passo da verificação nos slides do PowerPoint: a mesma ficha (como o Steel Stress Check Information do
SAP2000), flambagem e interação de nucleo/passo_a_passo, distribuídas em quantos slides precisar.

O PowerPoint não recebe as equações do Word (OMML); as fórmulas saem como texto com índices e expoentes de verdade
(subscrito/sobrescrito), a partir do mesmo HTML da Referência (referencia.eq_html)."""
from __future__ import annotations

import html as _html
import re

ALTURA_UTIL = 5.75          # polegadas disponíveis abaixo do título
TOPO = 1.25
LINHA_EQ = 0.28
LINHA_TXT = 0.27
LINHA_TAB = 0.28


class DocPptx:
    """Coleta os blocos (mesma interface de DocHtml / _Doc da memória) para depois paginar em slides."""

    def __init__(self):
        self.blocos: list[tuple] = []

    def titulo(self, texto, nivel=1):
        self.blocos.append(("txt", texto, True, False))

    def par(self, texto="", negrito=False, italico=False):
        if texto:
            self.blocos.append(("txt", texto, negrito, italico))

    def item(self, texto):
        self.blocos.append(("txt", "• " + texto, False, False))

    def eq(self, expr, sufixo=""):
        from .referencia import eq_html
        self.blocos.append(("eq", eq_html(expr), sufixo.strip()))

    def tabela(self, titulo, cab, linhas, larg=None, fonte=8):
        self.blocos.append(("tab", titulo, [str(c) for c in cab], [[str(v) for v in lin] for lin in linhas]))


def _altura(b) -> float:
    if b[0] == "tab":
        return 0.32 + LINHA_TAB * (len(b[3]) + 1) + 0.12
    if b[0] == "eq":
        n = len(re.sub(r"<[^>]+>", "", b[1])) + len(b[2])
        return LINHA_EQ * (1 + n // 120)
    return LINHA_TXT * (1 + len(b[1]) // 130)


def _pedacos(h: str):
    """Divide o HTML da equação em (tag, texto): tag '' | 'sub' | 'sup' (sup pode conter sub: achatado)."""
    out = []
    pos = 0
    for m in re.finditer(r"<(sub|sup)>((?:(?!</?\1>).)*?)</\1>", h):
        if m.start() > pos:
            out.append(("", re.sub(r"<[^>]+>", "", h[pos:m.start()])))
        out.append((m.group(1), re.sub(r"<[^>]+>", "", m.group(2))))
        pos = m.end()
    if pos < len(h):
        out.append(("", re.sub(r"<[^>]+>", "", h[pos:])))
    return [(t, x) for t, x in out if x]


def _novo_slide(ap, titulo):
    from pptx.util import Pt
    s = ap.slides.add_slide(ap.slide_layouts[5])
    s.shapes.title.text = titulo
    s.shapes.title.text_frame.paragraphs[0].font.size = Pt(24)
    return s


def slides(ap, titulo: str, doc: DocPptx):
    """Distribui os blocos do doc em slides com o título dado (… (cont.) nos seguintes)."""
    from pptx.util import Inches, Pt
    larg = ap.slide_width - Inches(1.0)
    s, y, caixa, n = None, 0.0, None, 0

    def abrir():
        nonlocal s, y, caixa, n
        n += 1
        s = _novo_slide(ap, titulo if n == 1 else f"{titulo} (cont.)")
        y = 0.0
        caixa = None

    abrir()
    for b in doc.blocos:
        h = _altura(b)
        if y + h > ALTURA_UTIL and y > 0:
            abrir()
        if b[0] == "tab":
            caixa = None
            tt = s.shapes.add_textbox(Inches(0.5), Inches(TOPO + y), larg, Inches(0.3)).text_frame
            tt.text = b[1]
            tt.paragraphs[0].font.size = Pt(12)
            tt.paragraphs[0].font.bold = True
            cab, linhas = b[2], b[3]
            tb = s.shapes.add_table(len(linhas) + 1, len(cab), Inches(0.5), Inches(TOPO + y + 0.32), larg,
                                    Inches(LINHA_TAB) * (len(linhas) + 1)).table
            for i, lin in enumerate([cab] + linhas):
                for j_, v in enumerate(lin):
                    c = tb.cell(i, j_)
                    c.text = v
                    for p in c.text_frame.paragraphs:
                        p.font.size = Pt(10)
                        p.font.bold = i == 0
            y += h
            continue
        if caixa is None:                                  # caixa de texto que cresce até a próxima tabela
            caixa = s.shapes.add_textbox(Inches(0.5), Inches(TOPO + y), larg, Inches(ALTURA_UTIL - y)).text_frame
            caixa.word_wrap = True
            par = caixa.paragraphs[0]
        else:
            par = caixa.add_paragraph()
        if b[0] == "eq":
            par.level = 1
            for tag, txt in _pedacos(b[1]):
                r = par.add_run()
                r.text = _html.unescape(txt)
                r.font.size = Pt(15)
                r.font.name = "Cambria Math"
                if tag:
                    r.font._rPr.set("baseline", "-25000" if tag == "sub" else "30000")
            if b[2]:
                r = par.add_run()
                r.text = "   " + b[2]
                r.font.size = Pt(12)
        else:
            r = par.add_run()
            r.text = b[1]
            r.font.size = Pt(14)
            r.font.bold, r.font.italic = b[2], b[3]
        y += h
    return n


def acrescentar(ap, proj, aisc: dict):
    """Slides do passo a passo: a barra mais solicitada de cada seção (como a memória de cálculo, 10.7)."""
    from .passo_a_passo import barra_completa
    if not aisc:
        return 0
    total = 0
    for sec_nome in dict.fromkeys(r["secao"] for r in sorted(aisc.values(), key=lambda r: -r["razao"])):
        f, r = max(((f, r) for f, r in aisc.items() if r["secao"] == sec_nome), key=lambda kv: kv[1]["razao"])
        doc = DocPptx()
        try:
            barra_completa(doc, proj, f, r)
        except Exception as e:  # noqa: BLE001 — o slide diz o motivo; o resto da apresentação sai
            doc.par(f"(passo a passo indisponível: {e})", italico=True)
        razao = f"{r['razao']:.3f}".replace(".", ",")
        total += slides(ap, f"Barra {f} — {sec_nome} — {r.get('norma', '')}: razão {razao}", doc)
    return total
