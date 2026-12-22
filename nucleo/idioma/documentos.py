"""Tradução dos documentos gerados (Word, PowerPoint, figuras do matplotlib) no ponto em que são gravados.

Cada função não faz nada em português. Word/PowerPoint: cada trecho de texto (w:t / a:t) passa por texto() —
tradução do programa ou, sem ela, glossário de nomes do modelo — sem mexer na formatação dos trechos; equações
(m:t) e códigos de campo (SEQ, PAGE) ficam como estão."""
from __future__ import annotations

from nucleo import idioma as I

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}t"


def _trechos(raiz, marca: str) -> int:
    n = 0
    for el in raiz.iter(marca):
        s = el.text
        if s and s.strip():
            novo = I.texto(s)
            if novo != s:
                el.text = novo
                n += 1
    return n


def traduzir_docx(d) -> int:
    """Documento do python-docx traduzido no lugar (corpo, tabelas, cabeçalhos e rodapés). Devolve quantos trechos."""
    if not I.ativo():
        return 0
    n = _trechos(d.element.body, _W)
    for parte in d.part.package.iter_parts():          # cabeçalhos e rodapés que existem (sem criar nenhum)
        nome = str(parte.partname)
        if ("/header" in nome or "/footer" in nome) and getattr(parte, "element", None) is not None:
            n += _trechos(parte.element, _W)
    return n


def traduzir_pptx(ap) -> int:
    """Apresentação do python-pptx traduzida no lugar (caixas de texto, títulos, tabelas)."""
    if not I.ativo():
        return 0
    return sum(_trechos(s._element, _A) for s in ap.slides)


def traduzir_figura(fig) -> int:
    """Figura do matplotlib: títulos, rótulos, legendas e textos traduzidos antes de gravar."""
    if not I.ativo():
        return 0
    from matplotlib.text import Text
    n = 0
    for tx in fig.findobj(Text):
        s = tx.get_text()
        if s and s.strip():
            novo = I.texto(s)
            if novo != s:
                tx.set_text(novo)
                n += 1
    return n
