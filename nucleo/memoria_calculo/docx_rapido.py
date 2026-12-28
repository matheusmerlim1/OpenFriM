"""Atalhos do python-docx para a memória de cálculo — o mesmo XML, sem as varreduras do documento inteiro que o
python-docx faz a cada figura/tabela/parágrafo (rodadas de tempo 11, 16 e 28; antes em memoria_calculo/documento).

- ids_rapidos: id da figura nova sem procurar o maior @id do XML;
- imagens_rapidas: imagem nova sem o SHA1 de todas as já postas;
- largura_rapida: largura útil da última seção (add_table) sem XPath nos parágrafos;
- corpo_rapido: parágrafo/tabela nova no fim do corpo sem procurar a w:sectPr entre todos os filhos;
- rels_rapidas: relação da figura com o documento sem comparar com todas as relações já postas;
- figuras_rapidas: o XML de cada figura (w:inline + pic:pic) copiado de um molde já lido (tempo-58)."""
from __future__ import annotations


def ids_rapidos(doc) -> None:
    """Id de cada figura nova sem varrer o documento inteiro (rodada 11 de tempo): o python-docx procura o maior
    @id do XML (//@id) a cada imagem — no andaime grande, com tabelas de 17 mil barras, ~0,17 s por figura. Só as
    imagens criam @id sem prefixo (o w:id dos marcadores é outro atributo), cada uma com o próximo número: guardar o
    último dá os mesmos ids."""
    parte = doc.part
    base = type(parte)

    class _ParteIds(base):
        @property
        def next_id(self) -> int:
            n = self.__dict__.get("_prox_id")
            n = base.next_id.fget(self) if n is None else n
            self.__dict__["_prox_id"] = n + 1
            return n
    parte.__class__ = _ParteIds


def largura_rapida(doc) -> None:
    """Tabela nova sem varrer o documento (rodada 28 de tempo): o add_table do python-docx pede a largura útil da
    ÚLTIMA seção, que ele acha por XPath em todos os parágrafos (sectPr dentro de w:p) — ~1,4 ms por tabela e
    crescendo com o documento (passo a passo de cada elemento: 6 tabelas por barra). A última seção é sempre a
    w:sectPr filha do corpo: a mesma Section, a mesma conta (sem ela, a do python-docx)."""
    base = type(doc)

    class _DocLargura(base):
        @property
        def _block_width(self):
            sp = _sectpr_final(self._element.body)
            if sp is None:
                return base._block_width.fget(self)
            from docx.section import Section
            from docx.shared import Emu, Inches
            sec = Section(sp, self._part)
            return Emu((sec.page_width or Inches(8.5)) - (sec.left_margin or Inches(1))
                       - (sec.right_margin or Inches(1)))
    doc.__class__ = _DocLargura


def imagens_rapidas(doc) -> None:
    """Figura nova no Word sem o O(n²) do python-docx (rodada 16 de tempo): a cada imagem ele calcula o SHA1 de
    TODAS as imagens já postas (procura repetida) e lista os números usados para achar o nome livre — 80 figuras =
    3 mil SHA1; a memória de um modelo real tem centenas. O SHA1 de cada imagem guardado (fica a 1ª com o mesmo
    SHA1, como no laço dele) e o próximo número pelo conjunto dos usados: as mesmas partes e os mesmos nomes."""
    partes = doc.part.package.image_parts
    base = type(partes)

    class _Imagens(base):
        def _get_by_sha1(self, sha1: str):
            idx = self.__dict__.setdefault("_por_sha1", {})
            lista = self._image_parts
            for p in lista[self.__dict__.get("_n_sha1", 0):]:
                idx.setdefault(p.sha1, p)
            self._n_sha1 = len(lista)
            return idx.get(sha1)

        def get_or_add_image_part(self, image_descriptor):
            """r26: o PNG recém-gravado pelas figuras vem da memória (png_fundo.tomar), não do disco — a mesma
            Image (bytes e nome do arquivo) do Image.from_file(caminho)."""
            from nucleo import png_fundo as PF
            dados = PF.tomar(image_descriptor) if isinstance(image_descriptor, str) else None
            if dados is None:
                return base.get_or_add_image_part(self, image_descriptor)
            import io
            import os
            from docx.image.image import Image
            image = Image._from_stream(io.BytesIO(dados), dados, os.path.basename(image_descriptor))
            igual = self._get_by_sha1(image.sha1)
            return igual if igual is not None else self._add_image_part(image)

        def _next_image_partname(self, ext: str):
            from docx.opc.packuri import PackURI      # r26: números usados guardados (partes só entram), não
            lista = self._image_parts                                # refeitos a cada figura (1,4 s em 720)
            k = self.__dict__.get("_n_usados", 0)
            if k and (len(lista) < k or lista[k - 1] is not self._ultima):   # alguma parte saiu: recomeça
                self._usados, k, self._livre = set(), 0, 1
            usados = self.__dict__.setdefault("_usados", set())
            usados.update(p.partname.idx for p in lista[k:])
            self._n_usados, self._ultima = len(lista), (lista[-1] if lista else None)
            n = self.__dict__.get("_livre", 1)                      # o menor livre só cresce
            while n in usados:
                n += 1
            self._livre = n
            return PackURI("/word/media/image%d.%s" % (n, ext))
    partes.__class__ = _Imagens


def _sectpr_final(body):
    """A w:sectPr filha do corpo se ela é o ÚLTIMO filho (sempre, num .docx válido) — sem varrer os filhos; None
    senão (quem chama faz como o python-docx)."""
    from docx.oxml.ns import qn
    try:
        ult = body[-1]
    except IndexError:
        return None
    return ult if ult.tag == qn("w:sectPr") else None


def _no_fim(body, el):
    """insert_element_before(el, "w:sectPr") do python-docx: antes da w:sectPr do corpo, ou no fim."""
    sp = _sectpr_final(body)
    if sp is not None:
        sp.addprevious(el)
    else:
        body.insert_element_before(el, "w:sectPr")
    return el


def corpo_rapido(doc) -> None:
    """Parágrafo e tabela novos no corpo sem a busca linear da w:sectPr (rodada 28 de tempo): o python-docx insere
    cada um "antes da sectPr" procurando-a entre TODOS os filhos do corpo — O(n) por parágrafo, O(n²) no documento
    (passo a passo de cada elemento: dezenas de milhares de parágrafos). A sectPr do corpo é o último filho: o mesmo
    lugar, o mesmo XML."""
    from docx.document import _Body
    from docx.oxml.table import CT_Tbl
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    class _CorpoRapido(_Body):
        def _add_paragraph(self):
            return Paragraph(_no_fim(self._element, self._element._new_p()), self)

        def add_table(self, rows, cols, width):
            return Table(_no_fim(self._element, CT_Tbl.new_tbl(rows, cols, width)), self)
    base = type(doc)

    class _DocCorpo(base):
        @property
        def _body(self):
            b = self.__dict__.get("_corpo_rapido")
            if b is None:
                b = self.__dict__["_corpo_rapido"] = _CorpoRapido(self._element.body, self)
            return b
    doc.__class__ = _DocCorpo


def rels_rapidas(doc) -> None:
    """Relação nova do documento (cada figura) sem a busca linear do python-docx (rodada 38 de tempo): get_or_add
    compara o tipo e o destino com TODAS as relações já postas — O(n²) na memória (835 figuras do andaime: 311 mil
    comparações, ~0,2 s). Índice (tipo, destino) → a 1ª relação, como no laço dele, posto em dia com as relações
    novas (entram no fim); relação tirada ou trocada no meio → índice refeito. A parte do python-docx compara pela
    identidade: fora do índice = nenhuma igual, a nova vai direto (add_relationship com o _next_rId, como ele). A
    mesma relação e o mesmo rId."""
    from itertools import islice
    rels = doc.part.rels
    base = type(rels)

    class _Rels(base):
        def get_or_add(self, reltype, target_part):
            d = self.__dict__
            n, ult = d.get("_n_idx", 0), d.get("_ult_idx")
            if not n or n > len(self) or next(islice(self.values(), n - 1, None)) is not ult:
                d["_idx"], n = {}, 0                                 # 1ª vez ou saiu alguma: recomeça
            idx = d["_idx"]
            for r in islice(self.values(), n, None):
                if not r.is_external:
                    idx.setdefault((r.reltype, id(r.target_part)), r)
                ult = r
            d["_n_idx"], d["_ult_idx"] = len(self), ult
            r = idx.get((reltype, id(target_part)))
            if r is None:                                            # nenhuma igual (a parte compara pela
                r = self.add_relationship(reltype, target_part, self._next_rId)   # identidade): nova, como ele
                idx[(reltype, id(target_part))] = r
                d["_n_idx"], d["_ult_idx"] = len(self), r
                return r
            if r.target_part is target_part and self.get(r.rId) is r:
                return r
            d["_n_idx"] = 0                                          # imprevisto: o laço dele e índice refeito
            return base.get_or_add(self, reltype, target_part)
    rels.__class__ = _Rels


_MOLDES: dict = {}


def _molde(nome: str, xml):
    """Cópia do elemento lido 1× de xml() (deepcopy do lxml: a mesma classe do python-docx, o mesmo XML)."""
    import copy
    m = _MOLDES.get(nome)
    if m is None:
        from docx.oxml.parser import parse_xml
        m = _MOLDES[nome] = parse_xml(xml())
    return copy.deepcopy(m)


def _inline(shape_id: int, rId: str, filename: str, cx, cy):
    """CT_Inline.new_pic_inline do python-docx com os dois parse_xml trocados por cópias do molde — as mesmas
    atribuições, na mesma ordem (o mesmo XML; testes/test_tempo_r58_relatorio)."""
    from docx.oxml.shape import CT_Inline, CT_Picture
    pic = _molde("pic", CT_Picture._pic_xml)
    pic.nvPicPr.cNvPr.id = 0                      # pic_id: "Word doesn't seem to use this, but does not omit it"
    pic.nvPicPr.cNvPr.name = filename
    pic.blipFill.blip.embed = rId
    pic.spPr.cx = cx
    pic.spPr.cy = cy
    inline = _molde("inline", CT_Inline._inline_xml)
    inline.extent.cx = cx
    inline.extent.cy = cy
    inline.docPr.id = shape_id
    inline.docPr.name = "Picture %d" % shape_id
    inline.graphic.graphicData.uri = "http://schemas.openxmlformats.org/drawingml/2006/picture"
    inline.graphic.graphicData._insert_pic(pic)
    return inline


def figuras_rapidas(doc) -> None:
    """Figura nova sem ler o XML do w:inline e do pic:pic a cada uma (tempo-58: 2 parse_xml por figura, ~1 150
    figuras no Word do andaime). Mesmo id, nome, rId e tamanho que o new_pic_inline do python-docx."""
    parte = doc.part
    base = type(parte)

    class _ParteFiguras(base):
        def new_pic_inline(self, image_descriptor, width=None, height=None):
            rId, image = self.get_or_add_image(image_descriptor)
            cx, cy = image.scaled_dimensions(width, height)
            shape_id, filename = self.next_id, image.filename
            return _inline(shape_id, rId, filename, cx, cy)
    parte.__class__ = _ParteFiguras
