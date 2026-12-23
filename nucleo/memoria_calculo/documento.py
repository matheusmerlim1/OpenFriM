"""Documento Word da memória (_Doc), numeração de seções e tabelas e imagens da análise."""
from __future__ import annotations
import functools
import math
import re
from pathlib import Path
from nucleo.equacao_word import bloco


LARGURA_UTIL_CM = 16.5          # A4 menos as margens (2,5 + 2,0 cm)
MIN_LINHAS_DIVIDIR = 10         # acima disto, tabela estreita vira duas lado a lado
LINHAS_DUPLA_FOLHA = 45        # linhas de cada metade da tabela lado a lado que cabem numa folha
LINHAS_CURTA = 25               # tabela até este nº de linhas não se divide entre folhas (21/dez)


def largura_estimada(cab, linhas, fonte: float) -> float:
    """Largura (cm) da tabela pelo texto mais longo de cada coluna (Arial: ~0,155 cm por caractere a 8 pt)."""
    cw = 0.155 * fonte / 8
    return sum(max(len(str(x)) for x in col) * cw + 0.25 for col in zip(cab, *linhas))


def fonte_para_dividir(cab, linhas, fonte: float, largura: float = LARGURA_UTIL_CM) -> float | None:
    """Fonte com que a tabela cabe em meia largura (a pedida ou 7 pt), ou None (fica inteira)."""
    if len(linhas) <= MIN_LINHAS_DIVIDIR:
        return None
    for f in dict.fromkeys((fonte, min(fonte, 7))):
        if largura_estimada(cab, linhas, f) <= largura / 2 - 0.2:
            return f
    return None


ORDENAR = ("Barra", "Nó", "Apoio", "Elemento", "Junta", "Nó/Barra")   # 1ª coluna: linhas em ordem crescente


def _num(x) -> float:
    m = re.search(r"\d+", str(x))
    return float(m.group()) if m else math.inf


def ordenar(cab, linhas) -> list:
    """Tabela de barras ou nós (1ª coluna em ORDENAR): linhas em ordem crescente do número (21/dez)."""
    if not cab or str(cab[0]).split(" (")[0].strip() not in ORDENAR:
        return list(linhas)
    return sorted(linhas, key=lambda lin: _num(lin[0]) if lin else math.inf)


def _cabecalho_repetido(t):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    trPr = t.rows[0]._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


@functools.lru_cache(maxsize=1 << 16)
def _em(t: str) -> float:
    """Largura do texto em em (Arial): maiúsculas, algarismos e símbolos ~0,67; minúsculas ~0,52; i/l/. ~0,28.
    Guardada por texto (rodada 13 de tempo: as tabelas de barras repetem os mesmos textos milhares de vezes)."""
    return sum(0.28 if c in "il.,:;|'!" else 0.67 if (c.isupper() or c.isdigit() or not c.isalpha()) and c != " "
               else 0.3 if c == " " else 0.52 for c in t)


def larguras_conteudo(cab, linhas, fonte: float, util: float = LARGURA_UTIL_CM) -> list[float]:
    """Largura (cm) de cada coluna pelo conteúdo (21/dez): coluna de texto curto fica estreita e a de texto longo
    ganha o espaço, sem quebrar palavra. Cabe inteira: cada coluna no seu texto mais longo; não cabe: cada uma na
    sua palavra mais longa e a sobra repartida pelo que falta a cada uma para ficar numa linha só."""
    em, pad = 0.0353 * fonte, 0.45                     # 1 em (cm) na fonte; margens da célula + folga
    nat, mini = [], []
    for j, h in enumerate(cab):
        corpo = {str(lin[j]) for lin in linhas if j < len(lin)}     # cada texto uma vez: o máximo é o mesmo
        trechos = [(t, 1.0) for c in corpo for t in c.split("\n")] + [(t, 1.1) for t in str(h).split("\n")]
        nat.append(max(_em(t) * k for t, k in trechos) * em + pad)
        mini.append(max((_em(w) * k for t, k in trechos for w in t.split()), default=1) * em + pad)
    if sum(nat) <= util:
        return nat
    if sum(mini) >= util:
        return [x * util / sum(mini) for x in mini]
    folga = (util - sum(mini)) / sum(n - m for n, m in zip(nat, mini))
    return [m + (n - m) * folga for n, m in zip(nat, mini)]


def _fixar_larguras(t, larg):
    """Grade e largura da tabela iguais às das células (o Word e o LibreOffice usam a grade; layout fixo)."""
    from docx.shared import Cm
    t.autofit = False
    for g, x in zip(t._tbl.tblGrid.gridCol_lst, larg):
        g.w = Cm(x)


def _sem_quebra(t, inteira: bool):
    """Linha não se parte entre folhas; título, cabeçalho e 1ª linha juntos; inteira = a tabela toda na mesma folha."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from copy import deepcopy
    rows = t.rows
    n = len(rows)
    wtrpr, wtc, wcant = qn("w:trPr"), qn("w:tc"), qn("w:cantSplit")
    molde = OxmlElement("w:trPr")
    molde.append(OxmlElement("w:cantSplit"))
    for i, tr in enumerate(t._tbl.iterchildren(qn("w:tr"))):
        trPr = tr.find(wtrpr)
        if trPr is None and len(tr) and tr[0].tag == wtc:     # = get_or_add_trPr (antes das células) + cantSplit
            tr.insert(0, deepcopy(molde))                     # (rodada 13 de tempo: ~9 µs por linha a menos)
        else:
            trPr = tr.get_or_add_trPr()
            if trPr.find(wcant) is None:
                trPr.append(OxmlElement("w:cantSplit"))
        if i < n - 1 and (inteira or i == 0):
            for c in rows[i].cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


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


# ---- formatação do Word --------------------------------------------------------------------------------------------
class _Doc:
    def __init__(self, titulo_doc: str, numero: str, formato: dict | None = None):
        """formato = opcoes.formato(dados): papel, orientação, fonte, logo, tabelas e figuras (padrão = A4 retrato,
        Arial 10, figuras de 15,5 cm, tabelas longas divididas)."""
        import docx
        from docx.shared import Cm, Pt
        from nucleo.memoria_calculo import opcoes as OP
        fm = {**OP.formato(None), **(formato or {})}
        self.d = docx.Document()
        ids_rapidos(self.d)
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
        h2 = sec.header.add_paragraph(self.titulo_doc)
        if h2.runs:                                          # título vazio: parágrafo sem run (IndexError)
            h2.runs[0].font.size = h.runs[0].font.size
        f = sec.footer.paragraphs[0]
        f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        f.add_run("Folha ")
        self.campo(f, "PAGE", "1")
        f.add_run(" de ")
        self.campo(f, "NUMPAGES", "1")

    def titulo(self, texto, nivel=1):
        return self.d.add_heading(texto, nivel)

    def par(self, texto="", negrito=False, italico=False):
        p = self.d.add_paragraph()
        if texto:
            r = p.add_run(texto)
            r.bold, r.italic = negrito, italico
        return p

    def item(self, texto):
        return self.d.add_paragraph(texto, style="List Bullet")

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
            p.style = self.d.styles["Caption"]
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
        t.style = "Table Grid"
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
            t.style = "Table Grid"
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
    vistas = [(n, arq) for n, arq in a.get("vistas", []) if arq and Path(arq).exists()]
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
        c = t.cell(0, 2)
        if linhas > 1:
            c = c.merge(t.cell(linhas - 1, 2))
        c.width = Cm(2.8)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(leg, width=Cm(2.6))
    _tabela_inteira(t)
    doc.legenda("Figura", f"{a['titulo']} — vistas superior, frontal, em perspectiva e isométrica")


def _tabela_inteira(t):
    """A tabela não se divide entre páginas (a escala de cores, célula mesclada, era cortada na quebra)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
    for c in t._cells:
        for p in c.paragraphs:
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.keep_together = True
