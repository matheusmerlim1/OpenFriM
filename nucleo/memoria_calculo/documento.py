"""Documento Word da memória (_Doc), numeração de seções e tabelas e imagens da análise."""
from __future__ import annotations
from pathlib import Path
from nucleo.equacao_word import bloco
from nucleo.memoria_calculo.docx_rapido import (  # noqa: F401
    corpo_rapido, figuras_rapidas, ids_rapidos, imagens_rapidas, largura_rapida, rels_rapidas)
from nucleo.memoria_calculo.tabela_layout import (
    _cabecalho_repetido, _fixar_larguras, _sem_quebra, _tabela_inteira, fonte_para_dividir, larguras_conteudo,
    LINHAS_CURTA, LINHAS_DUPLA_FOLHA, ordenar)


# ---- formatação do Word --------------------------------------------------------------------------------------------
class _Doc:
    def __init__(self, titulo_doc: str, numero: str, formato: dict | None = None):
        """formato = opcoes.formato(dados): papel, orientação, fonte, logo, tabelas e figuras (padrão = A4 retrato,
        Arial 10, figuras de 15,5 cm, tabelas longas divididas)."""
        import docx
        from docx.shared import Cm, Pt
        from nucleo.memoria_calculo import opcoes as OP
        from nucleo import xpath_rapido
        xpath_rapido.instalar()                        # r49: XPath do python-docx compilado 1× por expressão
        fm = {**OP.formato(None), **(formato or {})}
        self.d = docx.Document()
        ids_rapidos(self.d)
        imagens_rapidas(self.d)
        rels_rapidas(self.d)
        largura_rapida(self.d)
        corpo_rapido(self.d)
        figuras_rapidas(self.d)                        # tempo-58: XML da figura de um molde
        st = self.d.styles["Normal"]
        st.font.name = fm["fonte"]
        st.font.size = Pt(float(fm["fonte_tam"]))
        st.paragraph_format.space_after = Pt(4)
        if float(fm["espacamento"]) != 1.0:                  # ABNT (padrão): espaço simples do estilo do Word
            st.paragraph_format.line_spacing = float(fm["espacamento"])
        esq, dir_, sup, inf = (float(x) for x in fm["margens"])
        for s in self.d.sections:
            s.left_margin, s.right_margin = Cm(esq), Cm(dir_)
            s.top_margin, s.bottom_margin = Cm(sup), Cm(inf)
            if (fm["papel"], fm["orientacao"]) != ("A4", "retrato"):
                _pagina(s, fm["papel"], fm["orientacao"])
        self.largura_util = OP.largura_util(fm["papel"], fm["orientacao"], fm["margens"])
        self.alinhamento = fm["alinhamento"]
        self.lista_simbolos = None          # dict quando a memória tem a Lista de símbolos (sem "onde:" repetido)
        self.largura_fig = float(fm["largura_fig"])
        self.dividir, self.max_linhas, self.logo = bool(fm["dividir_tabelas"]), int(fm["max_linhas"] or 0), fm["logo"]
        self.n_fig = self.n_tab = 0
        self.titulo_doc, self.numero = titulo_doc, numero
        self.titulo_no_cabecalho = True
        self._campos_ao_abrir()

    def _campos_ao_abrir(self):
        """Word atualiza sumário, listas e Folha X de Y ao abrir (pergunta uma vez)."""
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        st = self.d.settings.element
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        st.append(el)

    def campo(self, paragrafo, codigo: str, texto: str = ""):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        r = paragrafo.add_run()
        for tipo, val in (("begin", None), ("instr", codigo), ("separate", None), ("texto", texto), ("end", None)):
            if tipo == "instr":
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = f" {val} "
                r._r.append(el)
            elif tipo == "texto":
                t = OxmlElement("w:t")
                t.text = val or "(atualize: F9)"
                r._r.append(t)
            else:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tipo)
                r._r.append(el)
        return r

    def cabecalho(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        sec = self.d.sections[0]
        h = sec.header.paragraphs[0]
        h.text = f"MEMÓRIA DE CÁLCULO   {self.numero}"
        h.runs[0].bold = True
        if self.logo and Path(self.logo).is_file():          # logotipo escolhido pelo usuário, à esquerda
            from docx.shared import Cm
            h.insert_paragraph_before().add_run().add_picture(str(self.logo), height=Cm(1.2))
        # 23/dez: com titulo_no_cabecalho falso, só "MEMÓRIA DE CÁLCULO  nº" (opção da capa)
        h2 = sec.header.add_paragraph(self.titulo_doc) if self.titulo_no_cabecalho else None
        if h2 is not None and h2.runs:                                          # título vazio: parágrafo sem run (IndexError)
            h2.runs[0].font.size = h.runs[0].font.size
        f = sec.footer.paragraphs[0]
        f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        f.add_run("Folha ")
        self.campo(f, "PAGE", "1")
        f.add_run(" de ")
        self.campo(f, "NUMPAGES", "1")

    def estilo_id(self, nome: str, tipo):
        """style_id do estilo pelo nome (None = o padrão do tipo), como o python-docx faz a cada p.style = nome —
        lá uma busca XPath em todos os estilos (~1 ms cada, centenas por memória); aqui uma vez por documento (r28).
        Estilo que não existe: KeyError, como lá."""
        g = self.__dict__.setdefault("_estilos", {})
        k = (nome, tipo)
        if k not in g:
            try:
                g[k] = self.d.part.get_style_id(nome, tipo)
            except KeyError as e:
                g[k] = e
        if isinstance(g[k], KeyError):
            raise g[k]
        return g[k]

    def _par_estilo(self, texto, nome: str):
        """document.add_paragraph(texto, style=nome) com o style_id guardado (mesmo XML)."""
        from docx.enum.style import WD_STYLE_TYPE
        p = self.d.add_paragraph(texto)
        p._p.style = self.estilo_id(nome, WD_STYLE_TYPE.PARAGRAPH)
        return p

    def _tabela_grade(self, t):
        """t.style = "Table Grid" com o style_id guardado."""
        from docx.enum.style import WD_STYLE_TYPE
        t._tbl.tblStyle_val = self.estilo_id("Table Grid", WD_STYLE_TYPE.TABLE)

    def titulo(self, texto, nivel=1):
        if not 0 <= nivel <= 9:
            return self.d.add_heading(texto, nivel)               # o erro do python-docx
        return self._par_estilo(texto, "Title" if nivel == 0 else f"Heading {nivel}")

    def par(self, texto="", negrito=False, italico=False):
        p = self.d.add_paragraph()
        if texto:
            r = p.add_run(texto)
            r.bold, r.italic = negrito, italico
        return p

    def item(self, texto):
        return self._par_estilo(texto, "List Bullet")

    def eq(self, expr, sufixo=""):
        return bloco(self.d, expr, sufixo)

    def legenda(self, tipo: str, texto: str, junto: bool = False):
        """'Figura n – texto' / 'Tabela n – texto' com campo SEQ (para as listas automáticas); junto = na mesma folha
        do que vem depois (título da tabela)."""
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if junto:
            p.paragraph_format.keep_with_next = True
        if tipo == "Figura":
            self.n_fig += 1
            n = self.n_fig
        else:
            self.n_tab += 1
            n = self.n_tab
        r = p.add_run(f"{tipo} ")
        r.bold = True
        self.campo(p, f"SEQ {tipo} \\* ARABIC", str(n)).bold = True
        p.add_run(f" – {texto}")
        try:
            from docx.enum.style import WD_STYLE_TYPE
            p._p.style = self.estilo_id("Caption", WD_STYLE_TYPE.PARAGRAPH)
        except KeyError:
            pass
        return n

    def figura(self, arq, texto, largura_cm=None):
        """largura_cm None = o tamanho escolhido no relatório (padrão 15,5 cm)."""
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Cm
        if not arq or not Path(arq).exists():
            return None
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(arq), width=Cm(largura_cm or self.largura_fig))
        return self.legenda("Figura", texto)

    def tabela(self, titulo, cab, linhas, larg=None, fonte=8, dividir: bool | None = None):
        """Tabela com legenda. Longa e estreita (mais de MIN_LINHAS_DIVIDIR linhas e cabendo em meia largura):
        duas tabelas lado a lado, metade das linhas em cada e cabeçalho repetido (dividir=False: sempre inteira)."""
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from nucleo.memoria_calculo.opcoes import limitar
        linhas, fora_ = limitar(ordenar(cab, linhas), self.max_linhas)
        if fora_:
            titulo = f"{titulo} — {len(linhas)} primeiras linhas ({fora_} omitidas)"
        dividir = self.dividir if dividir is None else dividir
        f2 = fonte_para_dividir(cab, linhas, fonte, self.largura_util) if dividir and not larg else None
        if f2:
            return self._tabela_dupla(titulo, cab, linhas, f2)
        self.legenda("Tabela", titulo, junto=True)
        t = self.d.add_table(rows=1, cols=len(cab))   # as linhas: preencher
        self._tabela_grade(t)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        larg = larg or larguras_conteudo(cab, linhas, fonte, self.largura_util)
        from nucleo.docx_tabela import preencher       # mesmo XML, sem o O(n²) de t.cell (18/dez)
        preencher(t, [cab] + linhas, fonte, larg)
        _fixar_larguras(t, larg)
        _cabecalho_repetido(t)                          # cabeçalho em toda folha em que a tabela continua
        _sem_quebra(t, len(linhas) <= LINHAS_CURTA)
        self.d.add_paragraph()
        return t

    def _tabela_dupla(self, titulo, cab, linhas, fonte):
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from nucleo.docx_tabela import preencher, ultimos
        self.legenda("Tabela", titulo, junto=True)
        if len(linhas) > 2 * LINHAS_DUPLA_FOLHA:          # longa: começa em folha nova (o cabeçalho não fica sozinho
            ultimos(self.d)[0].paragraph_format.page_break_before = True   # no pé da folha anterior)
        meio = (len(linhas) + 1) // 2
        larg = larguras_conteudo(cab, linhas, fonte, self.largura_util / 2 - 0.2)
        fora = self.d.add_table(rows=1, cols=2)                    # sem estilo: sem borda
        fora.alignment = WD_TABLE_ALIGNMENT.CENTER
        for k, parte in enumerate((linhas[:meio], linhas[meio:])):
            t = fora.cell(0, k).add_table(rows=1, cols=len(cab))
            self._tabela_grade(t)
            preencher(t, [cab] + parte, fonte, larg)
            _fixar_larguras(t, larg)
            _cabecalho_repetido(t)
            if len(linhas) <= 2 * LINHAS_CURTA:
                _sem_quebra(t, True)
        if len(linhas) <= 2 * LINHAS_CURTA:                          # curta: as duas metades na folha do título
            _sem_quebra(fora, True)                                  # (longa: a linha externa tem de quebrar)
        self.d.add_paragraph()
        return fora

    def quebra(self):
        from docx.enum.text import WD_BREAK
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _pagina(secao, papel: str, orientacao: str):
    """Tamanho do papel e orientação da seção do Word."""
    from docx.enum.section import WD_ORIENT
    from docx.shared import Cm
    from nucleo.memoria_calculo.opcoes import PAPEIS
    w, h = PAPEIS.get(papel, PAPEIS["A4"])
    if orientacao == "paisagem":
        w, h = h, w
        secao.orientation = WD_ORIENT.LANDSCAPE
    secao.page_width, secao.page_height = Cm(w), Cm(h)


# ---- o documento ---------------------------------------------------------------------------------------------------
class _Numero:
    """Numeração das seções da memória: só conta as que entram (o conteúdo do relatório é escolhido)."""

    def __init__(self):
        self.n, self.k = 0, 0

    def sec(self, t: str) -> str:
        self.n, self.k = self.n + 1, 0
        return f"{self.n}. {t}"

    def sub(self, t: str) -> str:
        self.k += 1
        return f"{self.n}.{self.k}. {t}"


def imagens_analise(doc: _Doc, a: dict):
    """Uma análise (combinação × resultado): título, linha do resultado, as 4 vistas em 2×2 com o nome de cada ângulo
    e a escala de cores ao lado (a mesma do PowerPoint)."""
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt
    from nucleo.pptx_analises import legenda_da_analise
    from nucleo.estado_arquivo import existe
    vistas = [(n, arq) for n, arq in a.get("vistas", []) if arq and existe(arq)]
    if not vistas:
        return
    doc.titulo(a["titulo"], 2)
    if a.get("cab"):
        doc.par(a["cab"])
    from nucleo.docx_tabela import ultimos
    for p in ultimos(doc.d, 2):                     # título e texto ficam na página das imagens
        p.paragraph_format.keep_with_next = True
    leg = legenda_da_analise(a)
    linhas = (len(vistas[:4]) + 1) // 2
    t = doc.d.add_table(rows=linhas, cols=3 if leg else 2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, (nome, arq) in enumerate(vistas[:4]):
        c = t.cell(k // 2, k % 2)
        c.width = Cm(7.0)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(arq), width=Cm(6.8))
        q = c.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = q.add_run(nome)
        r.italic = True
        r.font.size = Pt(8)
    if leg:
        c = juntar_coluna(t, 2, linhas) if linhas > 1 else t.cell(0, 2)
        c.width = Cm(2.8)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(leg, width=Cm(2.6))
    _tabela_inteira(t)
    doc.legenda("Figura", f"{a['titulo']} — vistas superior, frontal, em perspectiva e isométrica")


def juntar_coluna(t, col: int, n: int):
    """t.cell(0, col).merge(t.cell(n - 1, col)) numa coluna ainda vazia (r49): o merge do python-docx procura a
    extensão da junção pelas células da tabela inteira (_span_dimensions, ~1 ms por figura de análise; 160 no Word do
    andaime) e só põe w:vMerge "restart" na de cima e "continue" (<w:vMerge/>) nas demais — o conteúdo das de baixo,
    vazias, não muda de lugar. Mesmo XML; com alguma célula da coluna já escrita, o merge dele."""
    from docx.oxml.simpletypes import ST_Merge
    from docx.table import _Cell
    tcs = [t.cell(i, col)._tc for i in range(n)]
    if any(tc.vMerge is not None or tc.grid_span != 1 for tc in tcs) or any(not tc._is_empty for tc in tcs[1:]):
        return t.cell(0, col).merge(t.cell(n - 1, col))
    tcs[0].vMerge = ST_Merge.RESTART
    for tc in tcs[1:]:
        tc.vMerge = ST_Merge.CONTINUE
    return _Cell(tcs[0], t)
