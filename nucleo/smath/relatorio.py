"""Gerador de relatórios (.sm) para o SMath Studio.

Dois problemas das versões anteriores são resolvidos aqui:

1. **Área recolhível que não funcionava.**  No arquivo do SMath uma área NÃO é um
   par de marcadores soltos (início/fim lado a lado).  Ela é UMA região que
   contém, dentro dela, o cabeçalho ``<area>``, todas as regiões escondidas e,
   por último, uma região com ``<area terminator="true"/>``::

       <region top="729">
         <area collapsed="true"><title>…</title></area>
         <region top="756"> … conteúdo … </region>
         <region top="810"><area terminator="true"/></region>
       </region>

   Além disso o plugin AreaRegion precisa constar em ``<dependencies>``.

2. **Informações amontoadas.**  O SMath posiciona cada região pelo ``top``
   gravado no arquivo e não reorganiza sobreposições.  Aqui cada elemento tem a
   altura estimada (frações, potências, raízes e textos longos aumentam a
   altura) e o próximo elemento é colocado abaixo, alinhado à grade de 9 px do
   SMath.  As coordenadas são sempre gravadas como se as áreas estivessem
   abertas — é assim que o próprio SMath salva; ao recolher, ele desloca o resto.
"""

from __future__ import annotations

import re
import uuid
from collections import deque
from contextlib import contextmanager
from pathlib import Path
from xml.sax.saxutils import escape

from .expressao import No, analisar

GRADE = 9                 # grade do SMath em px
LARGURA_PAGINA = 750      # largura útil de uma A4 retrato com margens padrão
ESPACO = 9                # espaço vertical entre regiões
VERSAO_SMATH = "1.5.0.9678"
VERSAO_PLUGINS = "1.75.9678.0"
MAX_THREADS_FIGURA = 8    # figuras em paralelo (r34; Pillow solta o GIL; 800 figuras: 4 → 2,4 s, 8 → 1,6 s)
MB_FIGURA = 60.0          # memória de uma figura em trabalho (1600 × 1000 RGBA + reduzida + PNG)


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


class Relatorio:
    """Monta um relatório SMath região por região, de cima para baixo.

    Exemplo::

        r = Relatorio("Memorial de cálculo", autor="Fulano")
        r.titulo("Dados de entrada")
        r.atribuir("F", "10'kN", "Carga aplicada")
        with r.area("Detalhes", recolhida=True):
            r.texto("Texto que fica escondido")
        r.calcular("σ", "F/A", unidade="MPa")
        r.salvar("memorial.sm")
    """

    def __init__(self, titulo: str | None = None, autor: str = "", casas_decimais: int = 4):
        self.autor = autor
        self.casas_decimais = casas_decimais
        self._y = 0
        self._pilha: list[list[_Regiao]] = [[]]   # pilha de listas (uma por área aberta)
        self._tem_figura = False
        self._pool = None                         # threads das figuras (r34), criadas na 1ª figura
        self._pend: deque = deque()               # figuras ainda em compressão, na ordem
        if titulo:
            self.titulo(titulo, nivel=1)

    # ------------------------------------------------------------ posicionamento
    def _adicionar(self, regiao: _Regiao) -> None:
        self._pilha[-1].append(regiao)
        self._y = _grade(regiao.top + regiao.altura + ESPACO)

    def espaco(self, px: int = 18) -> None:
        """Pula um espaço vertical extra."""
        self._y = _grade(self._y + px)

    # ------------------------------------------------------------ texto
    def titulo(self, texto: str, nivel: int = 2) -> None:
        """Título de seção. nivel=1: caixa com borda centralizada; 2: negrito; 3: negrito menor."""
        tamanho = {1: 14, 2: 12, 3: 10}.get(nivel, 10)
        alinhamento = "center" if nivel == 1 else "left"
        estilo = f"font-size: {tamanho}px; font-weight: bold; text-align: {alinhamento};"
        altura = _altura_texto(texto, LARGURA_PAGINA, tamanho) + (4 if nivel == 1 else 0)
        if nivel <= 2 and self._y:
            self.espaco(9)
        interno = (f'<text lang="por" width="{LARGURA_PAGINA}" fontFamily="Arial" fontSize="10">'
                   f'<content>{_paragrafos(texto, estilo)}</content></text>')
        extra = ' border="true"' if nivel == 1 else ""
        self._adicionar(_Regiao(self._y, altura, interno, largura=LARGURA_PAGINA, extra=extra))

    def texto(self, texto: str, negrito: bool = False, italico: bool = False,
              alinhamento: str = "justify", left: int = 0) -> None:
        """Parágrafo de texto. Use '\\n' para quebrar em vários parágrafos."""
        partes = [f"text-align: {alinhamento};"]
        if negrito:
            partes.append("font-weight: bold;")
        if italico:
            partes.append("font-style: italic;")
        largura = LARGURA_PAGINA - left
        interno = (f'<text lang="por" width="{largura}" fontFamily="Arial" fontSize="10">'
                   f'<content>{_paragrafos(texto, " ".join(partes))}</content></text>')
        self._adicionar(_Regiao(self._y, _altura_texto(texto, largura), interno,
                                left=left, largura=largura))

    def separador(self) -> None:
        """Linha horizontal."""
        self.texto("_" * 100, negrito=True, alinhamento="left")

    # ------------------------------------------------------------ matemática
    def _math(self, rpn: list[str], altura: int, largura: int, descricao: str | None,
              contrato: No | None, resultado: bool, left: int, casas: int | None) -> None:
        partes = []
        if descricao:
            partes.append(f'<description active="true" position="Right" lang="por">'
                          f'<content>{_paragrafos(descricao)}</content></description>')
        partes.append("<input>" + "".join(rpn) + "</input>")
        if contrato is not None:
            partes.append("<contract>" + "".join(contrato.rpn()) + "</contract>")
        if resultado:
            # valor provisório: o SMath recalcula ao abrir a folha
            partes.append('<result action="numeric"><e type="operand">0</e></result>')
        attrs = f' decimalPlaces="{casas}"' if casas is not None else ""
        interno = f"<math{attrs}>" + "".join(partes) + "</math>"
        self._adicionar(_Regiao(self._y, altura, interno, left=left, largura=largura))

    @staticmethod
    def _medidas(*nos: No | None, resultado: bool = False) -> tuple[int, int]:
        asc, desc, larg = 11, 6, 0
        for no in nos:
            if no is None:
                continue
            a, d = no.caixa()
            asc, desc = max(asc, a), max(desc, d)
            larg += no.largura() + 16
        if resultado:
            larg += 70
        return asc + desc + 12, min(LARGURA_PAGINA, larg)

    def atribuir(self, nome: str, expressao: str, descricao: str | None = None,
                 left: int = 0, casas: int | None = None) -> None:
        """Definição sem mostrar resultado:  nome := expressão."""
        alvo, expr = analisar(nome), analisar(expressao)
        rpn = alvo.rpn() + expr.rpn() + ['<e type="operator" args="2">:</e>']
        altura, largura = self._medidas(alvo, expr)
        self._math(rpn, altura, largura, descricao, None, False, left, casas)

    def calcular(self, nome: str, expressao: str, unidade: str | None = None,
                 descricao: str | None = None, left: int = 0, casas: int | None = None) -> None:
        """Definição com resultado:  nome := expressão = valor [unidade]."""
        alvo, expr = analisar(nome), analisar(expressao)
        contrato = analisar(_como_unidade(unidade)) if unidade else None
        rpn = alvo.rpn() + expr.rpn() + ['<e type="operator" args="2">:</e>']
        altura, largura = self._medidas(alvo, expr, contrato, resultado=True)
        self._math(rpn, altura, largura, descricao, contrato, True, left,
                   self.casas_decimais if casas is None else casas)

    def mostrar(self, expressao: str, unidade: str | None = None, descricao: str | None = None,
                left: int = 0, casas: int | None = None) -> None:
        """Só avalia e mostra:  expressão = valor [unidade]."""
        expr = analisar(expressao)
        contrato = analisar(_como_unidade(unidade)) if unidade else None
        altura, largura = self._medidas(expr, contrato, resultado=True)
        self._math(expr.rpn(), altura, largura, descricao, contrato, True, left,
                   self.casas_decimais if casas is None else casas)

    def verificar(self, condicao: str, descricao: str | None = None, left: int = 0) -> None:
        """Mostra uma comparação; o SMath exibe 1 (atende) ou 0 (não atende)."""
        self.mostrar(condicao, descricao=descricao, left=left, casas=0)

    # ------------------------------------------------------------ imagens
    def imagens(self, itens: list[tuple[str, str | None]], colunas: int = 2, largura: int | None = None,
                lateral: tuple[str, int] | None = None) -> None:
        """Imagens PNG embutidas na folha (região de figura do SMath), em linhas de `colunas`, cada uma com a sua
        legenda embaixo. itens = [(arquivo, legenda)]; largura em px de cada imagem (padrão: dividir a página);
        lateral = (arquivo, largura): uma imagem à direita da grade (a escala de cores), do alto da primeira linha."""
        larg = largura or (LARGURA_PAGINA - (lateral[1] + 9 if lateral else 0) - 9 * (colunas - 1)) // colunas
        topo0 = self._y
        if lateral:
            _, h = self._figura(lateral[0], colunas * (larg + 9), topo0, lateral[1])
            fim_lateral = topo0 + h
        for k in range(0, len(itens), colunas):
            linha = itens[k:k + colunas]
            topo, fundo = self._y, self._y
            for j, (arq, leg) in enumerate(linha):
                left = j * (larg + 9)
                _, h = self._figura(arq, left, topo, larg)
                y = topo + h + 4
                if leg:
                    alt = _altura_texto(leg, larg, 9)
                    txt = (f'<text lang="por" width="{larg}" fontFamily="Arial" fontSize="9"><content>'
                           f'{_paragrafos(leg, "text-align: center; font-style: italic;")}</content></text>')
                    self._pilha[-1].append(_Regiao(y, alt, txt, left=left, largura=larg))
                    y += alt
                fundo = max(fundo, y)
            self._y = _grade(fundo + ESPACO)
        if lateral:
            self._y = max(self._y, _grade(fim_lateral + ESPACO))

    def _figura(self, arq, left: int, topo: int, larg: int) -> tuple[int, int]:
        """Uma região de figura (PNG em base64) com no máximo `larg` px de largura. Devolve (largura, altura).
        r34: o tamanho sai do cabeçalho na hora (a posição das regiões seguintes depende dele); reduzir e comprimir
        (~15 ms por figura, 800 no andaime) vai para threads e o texto entra no xml() — os mesmos bytes de antes."""
        import io
        from PIL import Image
        from nucleo.png_fundo import tomar
        from .figuras_antes import tomar as feita_antes
        dados = tomar(arq) or Path(arq).read_bytes()     # r37: o PNG recém-gravado vem da memória (sem antivírus)
        pre = feita_antes(arq, larg, dados)              # r39: reduzida e comprimida durante o Word
        if pre is not None:
            w, h, interno = pre
        else:
            with Image.open(io.BytesIO(dados)) as im:
                largura, altura = im.size
            w = min(larg, largura)
            h = max(1, round(altura * w / largura))
            interno = self._comprimir(dados, w, h)
        self._pilha[-1].append(_Regiao(topo, h, interno, left=left, largura=w))
        self._tem_figura = True
        return w, h

    def _comprimir(self, dados: bytes, w: int, h: int):
        """O texto da região (ou o Future dele, nas threads das figuras)."""
        n = self._threads_figura()
        if n <= 1:
            return _figura_b64(dados, w, h)
        pend = self._pend
        while pend and (pend[0].done() or len(pend) >= 2 * n):   # fila curta: os bytes lidos não acumulam
            pend.popleft().result()
        fut = self._pool_figura(n).submit(_figura_b64, dados, w, h)
        pend.append(fut)
        return fut

    def _threads_figura(self) -> int:
        if self._pool is not None:                     # já decidido na 1ª figura
            return MAX_THREADS_FIGURA
        from nucleo.paralelo import trabalhadores
        return min(MAX_THREADS_FIGURA, trabalhadores(MAX_THREADS_FIGURA, MB_FIGURA))

    def _pool_figura(self, n: int):
        if self._pool is None:
            from concurrent.futures import ThreadPoolExecutor
            self._pool = ThreadPoolExecutor(n, thread_name_prefix="smath_fig")
        return self._pool

    # ------------------------------------------------------------ áreas
    @contextmanager
    def area(self, titulo: str = "", recolhida: bool = True):
        """Área recolhível. Tudo criado dentro do ``with`` fica dentro dela.

        Áreas podem ser aninhadas.
        """
        topo = self._y
        cabecalho = f'<area collapsed="{"true" if recolhida else "false"}"'
        if titulo:
            cabecalho += (f'><title lang="por"><content>{_paragrafos(titulo)}</content></title></area>')
        else:
            cabecalho += " />"
        self._pilha.append([])
        self._y = _grade(topo + 27)          # conteúdo começa abaixo da linha da área
        try:
            yield self
        finally:
            filhos = self._pilha.pop()
            fim = _grade(self._y)
            filhos.append(_Regiao(fim, 0, '<area terminator="true" />', filhos=[]))
            area = _Regiao(topo, 0, cabecalho, filhos=filhos)
            self._pilha[-1].append(area)
            self._y = _grade(fim + 27)

    # ------------------------------------------------------------ saída
    def xml(self) -> str:
        if len(self._pilha) != 1:
            raise RuntimeError("há uma área aberta (with r.area(...)) que não foi fechada")
        try:
            regioes = "".join(r.xml() for r in self._pilha[0])
        finally:
            if self._pool is not None:                 # figuras prontas: threads soltas
                self._pool.shutdown(wait=True, cancel_futures=True)
                self._pool = None
                self._pend.clear()
        figura = (f'\n      <assembly name="PictureRegion" version="{VERSAO_PLUGINS}" '
                  'guid="06b5df04-393e-4be7-9107-305196fcb861" />') if self._tem_figura else ""
        # sem autor, NÃO gravar <metadata lang="por" /> vazio: o SMath abre a folha em branco (conferido no SMath 1.5)
        meta = f'<metadata lang="por"><author>{escape(self.autor)}</author></metadata>' if self.autor else ""
        return f"""<?xml version="1.0" encoding="utf-8" standalone="yes"?>
<?application progid="SMath Studio Desktop" version="{VERSAO_SMATH}"?>
<worksheet xmlns="http://smath.info/schemas/worksheet/1.0">
  <settings ppi="96">
    <identity>
      <id>{uuid.uuid4()}</id>
      <revision>1</revision>
    </identity>
    {meta}
    <calculation>
      <precision>{self.casas_decimais}</precision>
      <exponentialThreshold>5</exponentialThreshold>
      <trailingZeros>false</trailingZeros>
      <significantDigitsMode>false</significantDigitsMode>
      <roundingMode>0</roundingMode>
      <approximateEqualAccuracy>0</approximateEqualAccuracy>
      <fractions>decimal</fractions>
    </calculation>
    <pageModel active="true" viewMode="2" printGrid="false" printAreas="true" simpleEqualsOnly="false" printBackgroundImages="true">
      <paper id="9" orientation="Portrait" width="827" height="1169" />
      <margins left="39" right="39" top="49" bottom="49" />
      <header alignment="Center" color="#a9a9a9">&amp;[DATE] &amp;[TIME] - &amp;[FILENAME]</header>
      <footer alignment="Center" color="#a9a9a9">&amp;[PAGENUM] / &amp;[COUNT]</footer>
      <backgrounds />
    </pageModel>
    <dependencies>
      <assembly name="SMath Core" version="{VERSAO_PLUGINS}" guid="a37cba83-b69c-4c71-9992-55ff666763bd" />
      <assembly name="MathRegion" version="{VERSAO_PLUGINS}" guid="02f1ab51-215b-466e-a74d-5d8b1cf85e8d" />
      <assembly name="TextRegion" version="{VERSAO_PLUGINS}" guid="485d28c5-349a-48b6-93be-12a35a1c1e39" />
      <assembly name="AreaRegion" version="{VERSAO_PLUGINS}" guid="4974b228-4974-44cf-8274-bf2936b4a766" />{figura}
    </dependencies>
  </settings>
  <regions type="content">{regioes}</regions>
</worksheet>
"""

    def salvar(self, caminho: str | Path) -> Path:
        caminho = Path(caminho)
        if caminho.suffix.lower() != ".sm":
            caminho = caminho.with_suffix(".sm")
        # O SMath não abre (folha vazia) XML sem a indentação que ele mesmo usa
        texto = _indentar(self.xml())
        caminho.write_text(texto, encoding="utf-8-sig")   # o SMath grava com BOM
        return caminho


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
