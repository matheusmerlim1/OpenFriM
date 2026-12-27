"""XPath do python-docx e do python-pptx compilado uma vez por expressão e qn guardado (rodada 49 de tempo).

Os dois pacotes chamam `elemento.xpath("./*[not(self::w:rPr)]")` (BaseOxmlElement.xpath → lxml com o nsmap) a cada
texto de run, célula, linha de tabela e forma: o lxml compila a expressão de novo a cada chamada (~11 µs; a
compilada roda em ~1 µs). No relatório do andaime eram ~11 700 chamadas no Word e ~10 700 no PowerPoint (~0,4 s e
~0,25 s no perfil). `instalar()` troca o método pelo mesmo XPath do lxml já compilado (etree.XPath com o mesmo
nsmap): a mesma máquina de XPath, o mesmo resultado (listas, textos e números iguais), o mesmo XML gravado.

Os objetos XPath compilados ficam por linha de execução (o Word, o SMath e o PowerPoint podem rodar em linhas
diferentes; o lxml não garante o mesmo objeto XPath em duas linhas ao mesmo tempo).

Também o `qn("w:rPr")` (nome com prefixo → nome Clark do lxml) usado pelo xmlchemy dos dois pacotes a cada filho
lido ou inserido (first_child_found_in percorre todos os sucessores possíveis do filho novo): ~460 mil chamadas no
Word do andaime. É função pura do texto: guardada num dicionário (o mesmo texto; nome sem prefixo continua dando o
erro do original, que não é guardado).

E o first_child_found_in(*sucessores) do insert_element_before (cada filho novo: rPr, pPr, keepNext, …): o original
faz um find(qn(t)) para CADA sucessor possível (até ~40) até achar; agora os filhos existentes (poucos) são
percorridos uma vez com a ordem de cada nome na lista — o filho do nome mais cedo na lista, o 1º desse nome no
documento: o mesmo elemento que o original devolve."""
from __future__ import annotations

import threading

_local = threading.local()
_ORIGINAIS: dict = {}               # classe → xpath original (desinstalar, testes)
_QN_ORIGINAIS: dict = {}            # módulo xmlchemy → qn original
_FILHO_ORIGINAIS: dict = {}         # classe → first_child_found_in original


def _modulos() -> list:
    """(módulo xmlchemy, nsmap, nome) dos pacotes instalados (python-docx e python-pptx)."""
    out = []
    try:
        from docx.oxml import xmlchemy as dx
        from docx.oxml.ns import nsmap as ns_docx
        out.append((dx, ns_docx, "docx"))
    except ImportError:
        pass
    try:
        from pptx.oxml import xmlchemy as px
        from pptx.oxml.ns import _nsmap as ns_pptx
        out.append((px, ns_pptx, "pptx"))
    except ImportError:
        pass
    return out


def _qn_guardado(original):
    nomes: dict = {}

    def qn(tag: str) -> str:
        """qn do pacote com os nomes já convertidos guardados (nucleo/xpath_rapido)."""
        v = nomes.get(tag)
        if v is None:
            v = nomes[tag] = original(tag)
        return v
    qn._ofm_rapido = True
    return qn


def _primeiro_filho(original, qn_mod):
    ordens: dict = {}

    def first_child_found_in(self, *tagnames):
        """O filho do 1º nome de tagnames presente (nucleo/xpath_rapido): uma passada nos filhos."""
        ordem = ordens.get(tagnames)
        if ordem is None:
            try:
                ordem = {}
                for k, t in enumerate(tagnames):
                    ordem.setdefault(qn_mod.qn(t), k)
            except Exception:  # noqa: BLE001 — nome inválido: o original (erro igual, na hora dele)
                return original(self, *tagnames)
            ordens[tagnames] = ordem
        melhor, achado = len(tagnames), None
        for filho in self:
            k = ordem.get(filho.tag)
            if k is not None and k < melhor:
                melhor, achado = k, filho
                if k == 0:
                    break
        return achado
    first_child_found_in._ofm_rapido = True
    return first_child_found_in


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
    """Troca BaseOxmlElement.xpath/first_child_found_in e o qn do xmlchemy dos dois pacotes (idempotente)."""
    for mod, nsmap, pacote in _modulos():
        cls = mod.BaseOxmlElement
        atual = cls.__dict__.get("xpath")
        if not getattr(atual, "_ofm_rapido", False):
            _ORIGINAIS[cls] = atual
            cls.xpath = _fazer(pacote, nsmap)
        if not getattr(mod.qn, "_ofm_rapido", False):
            _QN_ORIGINAIS[mod] = mod.qn
            mod.qn = _qn_guardado(mod.qn)
        atual = cls.__dict__.get("first_child_found_in")
        if not getattr(atual, "_ofm_rapido", False):
            _FILHO_ORIGINAIS[cls] = atual
            cls.first_child_found_in = _primeiro_filho(atual, mod)


def desinstalar() -> None:
    """Volta o xpath original (testes)."""
    for cls, orig in list(_ORIGINAIS.items()):
        cls.xpath = orig
        del _ORIGINAIS[cls]
    for mod, orig in list(_QN_ORIGINAIS.items()):
        mod.qn = orig
        del _QN_ORIGINAIS[mod]
    for cls, orig in list(_FILHO_ORIGINAIS.items()):
        cls.first_child_found_in = orig
        del _FILHO_ORIGINAIS[cls]
