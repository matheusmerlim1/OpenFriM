"""Peças do arquivo .sm do SMath (nucleo.smath.relatorio): a grade de 9 px, a altura estimada do texto, os parágrafos
(traduzidos), a figura em PNG base64, a região posicionada, a unidade marcada e a indentação do XML. Saíram de
nucleo/smath/relatorio.py (rodada 41 de tempo, organização: o módulo estava com 400 linhas), sem mudar nada."""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

GRADE = 9                 # grade do SMath em px


def _grade(y: float) -> int:
    """Arredonda para cima na grade de 9 px."""
    return int(-(-y // GRADE) * GRADE)


def _paragrafos(texto: str, estilo: str = "") -> str:
    attr = f' style="{estilo}"' if estilo else ""
    from nucleo.idioma import texto as _tr            # outro idioma (nucleo/idioma); português: o próprio texto
    return "\n".join(f"<p{attr}>{escape(_tr(linha))}</p>" for linha in texto.split("\n"))


def _altura_texto(texto: str, largura: int, tam_fonte: int = 10) -> int:
    chars_por_linha = max(10, int(largura / (tam_fonte * 0.62)))
    paragrafos = texto.split("\n")
    linhas = sum(max(1, -(-len(p) // chars_por_linha)) for p in paragrafos)
    # entre parágrafos (<p>) o SMath deixa ~30 px, não 16 (medido no SMath 1.5: linhas sobrepostas sem isto)
    linhas += (len(paragrafos) - 1) * 0.95
    return int(8 + linhas * int(tam_fonte * 1.6))


def _figura_b64(dados: bytes, w: int, h: int) -> str:
    """O XML interno da região de figura: a imagem em RGB reduzida a w × h (LANCZOS) e em PNG otimizado, base64."""
    import base64
    import io
    from PIL import Image
    with Image.open(io.BytesIO(dados)) as im:
        im = im.convert("RGB").resize((w, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f'<picture><raw format="png" encoding="base64">{b64}</raw></picture>'


class _Regiao:
    """Uma região já posicionada; sabe se serializar em XML."""

    def __init__(self, top: int, altura: int, xml_interno: str, left: int = 0,
                 largura: int | None = None, extra: str = "", filhos: list["_Regiao"] | None = None):
        self.top, self.altura, self.left = top, altura, left
        self.largura = largura
        self.xml_interno = xml_interno
        self.extra = extra
        self.filhos = filhos

    def xml(self) -> str:
        if not isinstance(self.xml_interno, str):       # figura comprimida numa thread (r34): espera o texto
            self.xml_interno = self.xml_interno.result()
        if self.filhos is not None:  # área: só top, conteúdo aninhado
            corpo = self.xml_interno + "".join(f.xml() for f in self.filhos)
            return f'<region top="{self.top}" color="#000000">{corpo}</region>'
        dims = f' width="{self.largura}"' if self.largura else ""
        return (f'<region left="{self.left}" top="{self.top}"{dims} height="{self.altura}" '
                f'color="#000000" fontSize="10"{self.extra}>{self.xml_interno}</region>')


def _como_unidade(unidade: str) -> str:
    """'kN*m' -> "'kN*'m" : marca cada nome como unidade do SMath."""
    return re.sub(r"(?<!['\w.])([^\W\d][\w°]*)", r"'\1", unidade)


def _indentar(xml: str) -> str:
    """Reformata o XML com indentação de 2 espaços, igual ao que o SMath grava (r38: o mesmo texto do minidom pela
    árvore leve do expat, nucleo/smath/indentar)."""
    from .indentar import bonito
    cabecalho = xml.split("<worksheet", 1)[0].strip()
    xml = re.sub(r">\s+<", "><", xml)
    return cabecalho + "\n" + bonito(xml.encode("utf-8"))
