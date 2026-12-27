"""XPath do python-docx e do python-pptx compilado uma vez por expressão (rodada 49 de tempo).

Os dois pacotes chamam `elemento.xpath("./*[not(self::w:rPr)]")` (BaseOxmlElement.xpath → lxml com o nsmap) a cada
texto de run, célula, linha de tabela e forma: o lxml compila a expressão de novo a cada chamada (~11 µs; a
compilada roda em ~1 µs). No relatório do andaime eram ~11 700 chamadas no Word e ~10 700 no PowerPoint (~0,4 s e
~0,25 s no perfil). `instalar()` troca o método pelo mesmo XPath do lxml já compilado (etree.XPath com o mesmo
nsmap): a mesma máquina de XPath, o mesmo resultado (listas, textos e números iguais), o mesmo XML gravado.

Os objetos XPath compilados ficam por linha de execução (o Word, o SMath e o PowerPoint podem rodar em linhas
diferentes; o lxml não garante o mesmo objeto XPath em duas linhas ao mesmo tempo)."""
from __future__ import annotations

import threading

_local = threading.local()
_ORIGINAIS: dict = {}               # classe → xpath original (desinstalar, testes)


def _classes() -> list:
    """As BaseOxmlElement dos pacotes instalados (python-docx e python-pptx), com o nsmap de cada um."""
    out = []
    try:
        from docx.oxml import xmlchemy as dx
        from docx.oxml.ns import nsmap as ns_docx
        out.append((dx.BaseOxmlElement, ns_docx, "docx"))
    except ImportError:
        pass
    try:
        from pptx.oxml import xmlchemy as px
        from pptx.oxml.ns import _nsmap as ns_pptx
        out.append((px.BaseOxmlElement, ns_pptx, "pptx"))
    except ImportError:
        pass
    return out


def _compilado(pacote: str, expr: str, nsmap: dict):
    cache = getattr(_local, "cache", None)
    if cache is None:
        cache = _local.cache = {}
    ch = (pacote, expr)
    xp = cache.get(ch)
    if xp is None:
        from lxml import etree
        xp = cache[ch] = etree.XPath(expr, namespaces=nsmap)
    return xp


def _fazer(pacote: str, nsmap: dict):
    def xpath(self, xpath_str: str):
        """XPath com o nsmap do pacote, compilado uma vez (nucleo/xpath_rapido)."""
        return _compilado(pacote, xpath_str, nsmap)(self)
    xpath._ofm_rapido = True
    return xpath


def instalar() -> None:
    """Troca BaseOxmlElement.xpath dos dois pacotes (idempotente)."""
    for cls, nsmap, pacote in _classes():
        atual = cls.__dict__.get("xpath")
        if getattr(atual, "_ofm_rapido", False):
            continue
        _ORIGINAIS[cls] = atual
        cls.xpath = _fazer(pacote, nsmap)


def desinstalar() -> None:
    """Volta o xpath original (testes)."""
    for cls, orig in list(_ORIGINAIS.items()):
        cls.xpath = orig
        del _ORIGINAIS[cls]
