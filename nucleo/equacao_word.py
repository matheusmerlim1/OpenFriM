"""Equações de verdade no Word (OMML, o formato do editor de equações do Office) a partir de texto simples.

Mesma sintaxe do gerador SMath (nucleo/smath): `f.a` = f com índice a, `/` = fração, `^` = expoente, `sqrt(x)` = raiz,
`'MPa` = unidade, e `=` encadeado para mostrar a substituição:  eq(p, "f.a = P/A = 125000/4940 = 25.3'MPa").
Números saem com vírgula decimal. Se a expressão não for entendida, sai como texto (nunca quebra o relatório).
"""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

from .smath.expressao import No, analisar

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OPS = {"*": "·", "-": "−", "<=": "≤", ">=": "≥", "≤": "≤", "≥": "≥", "<": "<", ">": ">", "+": "+", "≡": "=", "≠": "≠"}
GREGO = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ", "lambda": "λ", "chi": "χ",
         "phi": "φ", "Omega": "Ω", "sigma": "σ", "tau": "τ", "pi": "π", "psi": "ψ", "nu": "ν"}


def _r(texto: str, normal: bool = False) -> str:
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if normal else ""
    return f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr>' \
           f'<m:t xml:space="preserve">{escape(texto)}</m:t></m:r>'


def _num(v: str) -> str:
    try:
        f = float(v)
    except ValueError:
        return v
    if "e" in v.lower():
        return v.replace(".", ",")
    inteiro, _, dec = v.partition(".")
    neg = inteiro.startswith("-")
    inteiro = inteiro.lstrip("-")
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.insert(0, inteiro)
    s = (" " if f >= 1e4 or f <= -1e4 else "").join(grupos)          # espaço fino nos milhares (só ≥ 10 000)
    return ("-" if neg else "") + s + ("," + dec if dec else "")


def _nome(v: str) -> str:
    linha = v.count("'")
    base, _, ind = v.rstrip("'").partition(".")
    base = GREGO.get(base, base)
    ind = GREGO.get(ind, ind)
    plica = "′" * linha
    if ind:
        return f"<m:sSub><m:e>{_r(base + plica)}</m:e><m:sub>{_r(ind)}</m:sub></m:sSub>"
    return _r(base + plica)


def _d(dentro: str) -> str:
    return f"<m:d><m:e>{dentro}</m:e></m:d>"


def omml_no(no: No) -> str:
    t = no.tipo
    if t == "num":
        return _r(_num(no.valor), normal=True)
    if t == "name":
        return _nome(no.valor)
    if t == "unit":
        return _r(" " + no.valor.lstrip("'"), normal=True)
    if t == "str":
        return _r(no.valor.strip('"'), normal=True)
    if t == "paren":
        return _d(omml_no(no.filhos[0]))
    if t == "un":
        return _r("−") + omml_no(no.filhos[0])
    if t == "bin":
        a, b = no.filhos
        if no.valor == "/":
            return f"<m:f><m:num>{omml_no(a.sem_parenteses())}</m:num><m:den>{omml_no(b.sem_parenteses())}</m:den></m:f>"
        if no.valor == "^":
            return f"<m:sSup><m:e>{omml_no(a)}</m:e><m:sup>{omml_no(b.sem_parenteses())}</m:sup></m:sSup>"
        if no.valor == "*" and b.tipo == "unit":                   # 500'MPa → "500 MPa"
            if a.tipo == "bin" and a.valor == "*" and a.filhos[1].tipo == "unit":   # 'kN*'m → "kN·m"
                return omml_no(a) + _r("·" + b.valor.lstrip("'"), normal=True)
            return omml_no(a) + omml_no(b)
        return omml_no(a) + _r(OPS.get(no.valor, no.valor)) + omml_no(b)
    if t == "func":
        if no.valor == "sqrt":
            return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{omml_no(no.filhos[0].sem_parenteses())}</m:e></m:rad>'
        args = _r("; ").join(omml_no(f.sem_parenteses()) for f in no.filhos)
        return f'<m:func><m:fName>{_r(no.valor, normal=True)}</m:fName><m:e>{_d(args)}</m:e></m:func>'
    raise ValueError(t)


_IGUAL = re.compile(r"(?<![<>=!])=(?!=)")


def omml(expr: str) -> str:
    """'a = b/c = 3' → conteúdo de <m:oMath> (cada trecho entre '=' analisado à parte)."""
    partes = [p.strip() for p in _IGUAL.split(expr)]
    out = []
    for k, p in enumerate(partes):
        if k:
            out.append(_r(" = "))
        try:
            out.append(omml_no(analisar(p)))
        except (SyntaxError, ValueError):
            out.append(_r(p, normal=True))
    return "".join(out)


def eq(paragrafo, expr: str, sufixo: str = ""):
    """Acrescenta a equação (em linha) ao parágrafo do python-docx; sufixo = texto normal depois (ex.: ' → OK')."""
    from docx.oxml import parse_xml
    xml = f'<m:oMath xmlns:m="{M}" xmlns:w="{W}">{omml(expr)}</m:oMath>'
    paragrafo._p.append(parse_xml(xml))
    if sufixo:
        paragrafo.add_run(sufixo)
    return paragrafo


def bloco(doc, expr: str, sufixo: str = "", recuo_cm: float = 1.0):
    """Parágrafo só com a equação (recuado), como nas memórias de cálculo."""
    from docx.shared import Cm, Pt
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(recuo_cm)
    p.paragraph_format.space_after = Pt(4)
    return eq(p, expr, sufixo)
