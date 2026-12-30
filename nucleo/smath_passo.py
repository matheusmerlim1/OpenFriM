"""Passo a passo da verificação (nucleo/passo_a_passo) dentro do relatório do SMath, com as contas VIVAS.

O passo a passo escreve equações como texto no estilo do SMath ("F.ex = pi^2*E/(L.c/r.x)^2 = pi^2*200000/60^2 =
548.3'MPa"). Aqui cada uma vira uma região do SMath:

- definição viva  ``F.ex := π²·E/(L.c/r.x)² = ? MPa`` quando a fórmula só usa nomes já definidos na folha, tem a
  unidade do resultado e — conferido antes, com um avaliador de unidades próprio — reproduz o valor do passo a passo.
  Assim o SMath refaz a conta e quem abre a folha pode trocar um dado (E, Fy, L…) e ver o efeito;
- definição com o valor (``Q := 1``), com a fórmula na descrição, quando a fórmula não pode ser viva (usa símbolo
  que a folha não define, unidades fora do SI como ksi, ramo escolhido por condição);
- texto, no resto (tabelas da ficha, frases).

As escolhas de ramo (inelástica × elástica, Lb ≤ Lp…) são as do programa; a folha avisa isso.
"""
from __future__ import annotations

import math
import re

from .smath.expressao import No, analisar
from .idioma import texto as _tr

GREGO = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "lambda": "λ", "chi": "χ", "pi": "π", "phi": "φ",
         "Omega": "Ω", "psi": "ψ", "sigma": "σ", "tau": "τ", "nu": "ν"}
FUNCOES = {"sqrt", "min", "max", "exp", "ln", "abs"}

# unidades usadas no passo a passo: fator para o SI e dimensão (comprimento, massa, tempo)
UNIDADES = {"mm": (1e-3, (1, 0, 0)), "m": (1.0, (1, 0, 0)), "N": (1.0, (1, 1, -2)), "kN": (1e3, (1, 1, -2)),
            "MPa": (1e6, (-1, 1, -2)), "Pa": (1.0, (-1, 1, -2))}
SEM_DIM = (0, 0, 0)
_NOME = r"[^\W\d][\w.]*'?"
_VALOR = re.compile(r"^(-?\d+(?:\.\d+)?(?:e-?\d+)?)((?:'\w+)(?:[*/]'\w+)*(?:\^-?\d+)?)?$")
_COMPARACAO = re.compile(r"\s*(<=|>=|<|>)\s*(-?\d+(?:\.\d+)?)$")


def nome_smath(texto: str) -> str:
    """'lambda.pf' -> 'λ.pf', 'pi' -> 'π' em nomes de variáveis (não mexe em unidades nem números)."""
    def troca(m):
        base, resto = m.group(1), m.group(2)
        return GREGO.get(base, base) + resto
    return re.sub(r"(?<!['\w.])([A-Za-z]+)((?:\.[\w]+)?'?)", troca, texto)


def _nomes(no: No) -> set[str]:
    if no.tipo == "name":
        return {no.valor}
    out = set()
    for f in no.filhos:
        out |= _nomes(f)
    return out


# ---- avaliador com unidades (mesmas contas que o SMath vai fazer) ----------------------------------------------
class Grandeza:
    __slots__ = ("v", "d")

    def __init__(self, v: float, d=SEM_DIM):
        self.v, self.d = float(v), tuple(d)


def _soma_dim(a, b, k=1):
    return tuple(x + k * y for x, y in zip(a, b))


def avaliar(no: No, amb: dict[str, Grandeza]) -> Grandeza:
    t = no.tipo
    if t == "num":
        return Grandeza(float(no.valor))
    if t == "unit":
        f, d = UNIDADES[no.valor]
        return Grandeza(f, d)
    if t == "name":
        if no.valor == "π":
            return Grandeza(math.pi)
        if no.valor not in amb:
            raise KeyError(no.valor)
        return amb[no.valor]
    if t == "paren":
        return avaliar(no.filhos[0], amb)
    if t == "un":
        g = avaliar(no.filhos[0], amb)
        return Grandeza(-g.v, g.d)
    if t == "bin":
        a, b = (avaliar(x, amb) for x in no.filhos)
        op = no.valor
        if op in "+-":
            if a.d != b.d:
                raise ValueError("unidades diferentes numa soma")
            return Grandeza(a.v + b.v if op == "+" else a.v - b.v, a.d)
        if op == "*":
            return Grandeza(a.v * b.v, _soma_dim(a.d, b.d))
        if op == "/":
            return Grandeza(a.v / b.v, _soma_dim(a.d, b.d, -1))
        if op == "^":
            if b.d != SEM_DIM:
                raise ValueError("expoente com unidade")
            return Grandeza(a.v ** b.v, tuple(x * b.v for x in a.d))
        raise ValueError(op)
    if t == "func":
        args = [avaliar(x, amb) for x in no.filhos]
        if no.valor == "sqrt":
            return Grandeza(math.sqrt(args[0].v), tuple(x / 2 for x in args[0].d))
        if no.valor in ("min", "max"):
            if any(a.d != args[0].d for a in args):
                raise ValueError("unidades diferentes em min/max")
            return (min if no.valor == "min" else max)(args, key=lambda g: g.v)
        if no.valor == "abs":
            return Grandeza(abs(args[0].v), args[0].d)
        raise ValueError(no.valor)
    raise ValueError(t)


def _unidade(texto: str | None):
    """"kN*m" -> (fator, dimensão); None -> adimensional."""
    if not texto:
        return 1.0, SEM_DIM
    g = avaliar(analisar(re.sub(r"(?<![\w'])([A-Za-z]\w*)", r"'\1", texto)), {})
    return g.v, g.d


# ---- o documento --------------------------------------------------------------------------------------------------
class DocSmath:
    """Recebe par/eq/tabela/titulo/item do passo a passo e escreve no Relatorio do SMath.

    esperados: lista (descrição, valor, unidade, casas) de cada região viva com resultado, na ordem da folha — o que o
    SMath tem de mostrar (os testes e a conferência no SMath comparam com isto)."""

    def __init__(self, r, tolerancia: float = 5e-3):   # 0,5 %: entradas arredondadas no texto (M = 0.003)
        self.r = r
        self.amb: dict[str, Grandeza] = {}
        self.esperados: list[tuple[str, float, str | None, int]] = []
        self.vivas = 0
        self.fixas = 0
        self.nao_vivas: list[str] = []     # fórmulas que ficaram com o valor do programa (para conferência)
        self.tol = tolerancia
        self.entradas: set[str] = set()    # nomes de "Dados da barra" (o usuário altera lá; não redefinir depois)

    # -- texto
    def par(self, texto, negrito=False, italico=False):
        self.r.texto(texto, negrito=negrito, italico=italico, alinhamento="left")

    def titulo(self, texto, nivel=3):
        self.r.titulo(texto, nivel=nivel)

    def item(self, texto):
        self.r.texto("• " + texto, alinhamento="left")

    def tabela(self, titulo, cab, linhas, **_layout):    # larg/fonte/dividir do Word não se aplicam
        if titulo:
            self.r.texto(titulo, negrito=True, alinhamento="left")
        for ln in linhas:
            pares = [f"{_tr(c)} = {v}" if c else str(v) for c, v in zip(cab, ln) if str(v) != ""]   # r50: cada
            # cabeçalho traduzido (a linha inteira "Seção = … Método = …" não tinha tradução e saía em português)
            self.r.texto("   ".join(pares), alinhamento="left", left=18)

    # -- dados de entrada
    def dado(self, nome: str, valor: float, unidade: str | None = None, descricao: str | None = None):
        """Definição de entrada (viva: o usuário pode trocar)."""
        nome = nome_smath(nome)
        self.r.atribuir(nome, _expr_valor(valor, unidade), descricao)
        fator, dim = _unidade(unidade)
        self.amb[nome] = Grandeza(valor * fator, dim)
        self.entradas.add(nome)

    # -- equações
    def eq(self, texto: str, sufixo: str = ""):
        sufixo = _tr(sufixo or "").strip()        # r50: traduzido sozinho ("  (mesa compacta)"); junto da fórmula não

        pecas = [p.strip() for p in texto.split(" = ")]
        comparacao = ""
        m = _COMPARACAO.search(pecas[-1])
        if m and len(pecas) > 1:
            comparacao = f" {m.group(1).replace('<=', '≤').replace('>=', '≥')} {m.group(2).replace('.', ',')}"
            pecas[-1] = pecas[-1][:m.start()].strip()
        val = _VALOR.match(pecas[-1]) if len(pecas) > 1 else None
        if not val:
            self.r.texto(texto + ("  " + sufixo if sufixo else ""), alinhamento="left")
            return
        valor = float(val.group(1))
        un = val.group(2).replace("'", "") if val.group(2) else None
        if un is None and "(1/mm)" in sufixo:
            un = "1/mm"
        casas = len(val.group(1).split(".")[1]) if "." in val.group(1) else 0
        alvo = nome_smath(pecas[0])
        quadrado = re.fullmatch(rf"({_NOME})\^2", alvo)
        eh_nome = re.fullmatch(_NOME, alvo) is not None
        descr = nome_smath(" = ".join(pecas[:-1])) + comparacao + ("  " + sufixo if sufixo else "")
        if len(pecas) == 2:                       # "E = 200000'MPa": a descrição só repetiria o nome
            descr = (comparacao + "  " + sufixo).strip() or None
        if eh_nome and len(pecas) == 2 and alvo in self.entradas and self._mostra_entrada(alvo, valor, un, casas, descr):
            return
        ksi = "ksi" in sufixo or "in e ksi" in sufixo
        if not ksi:
            for p in pecas[1:-1] if (eh_nome or quadrado) else pecas[:-1]:
                if self._viva(alvo, nome_smath(p), valor, un, casas, eh_nome, quadrado, descr):
                    return
        if eh_nome or quadrado:                   # vale o número do programa (fórmula fica na descrição)
            nome = quadrado.group(1) if quadrado else alvo
            v = math.sqrt(valor) if quadrado else valor
            u = _raiz_unidade(un) if quadrado else un
            self.r.atribuir(nome, _expr_valor(v, u), descr)
            fator, dim = _unidade(u)
            self.amb[nome] = Grandeza(v * fator, dim)
            self.fixas += 1
            if len(pecas) > 2:
                self.nao_vivas.append(descr)
        else:
            self.r.texto(texto + ("  " + sufixo if sufixo else ""), alinhamento="left")

    def _mostra_entrada(self, alvo, valor, un, casas, descr) -> bool:
        """Dado de entrada repetido no texto (E, Fy, A…): mostra o valor atual (vivo) em vez de redefinir — senão a
        troca feita em "Dados da barra" deixaria de valer daqui para baixo."""
        fator, dim = _unidade(un)
        g = self.amb[alvo]
        if any(abs(a - b) > 1e-9 for a, b in zip(g.d, dim)):
            return False
        obtido = g.v / fator
        if abs(obtido - valor) > max(self.tol * abs(valor), 1.01 * 0.5 * 10 ** -casas):
            return False
        casas_sm = min(max(casas, 2), 6)
        self.r.mostrar(alvo, unidade=un, descricao=descr, casas=casas_sm)
        self.esperados.append((descr or alvo, obtido, un, casas_sm))
        self.vivas += 1
        return True

    def _viva(self, alvo, formula, valor, un, casas, eh_nome, quadrado, descr) -> bool:
        try:
            no = analisar(formula)
        except SyntaxError:
            return False
        nomes = _nomes(no) - {"π"}
        if not nomes or not nomes <= set(self.amb):    # só números (substituição) ou símbolo que a folha não tem
            return False
        try:
            g = avaliar(no, self.amb)
        except (KeyError, ValueError, ZeroDivisionError, OverflowError):
            return False
        if quadrado:
            if g.v < 0:
                return False
            g = Grandeza(math.sqrt(g.v), tuple(x / 2 for x in g.d))
            un_res = _raiz_unidade(un)
        else:
            un_res = un
        fator, dim = _unidade(un_res)
        if any(abs(a - b) > 1e-9 for a, b in zip(g.d, dim)):
            return False
        obtido = g.v / fator
        meia = 0.5 * 10 ** -casas
        if abs(obtido - valor if not quadrado else obtido**2 - valor) > max(self.tol * abs(valor), 1.01 * meia):
            return False
        casas_sm = min(max(casas, 2), 6)
        if quadrado:
            nome = quadrado.group(1)
            self.r.calcular(nome, f"sqrt({formula})", unidade=un_res, descricao=descr, casas=casas_sm)
            self.amb[nome] = g
        elif eh_nome:
            self.r.calcular(alvo, formula, unidade=un_res, descricao=descr, casas=casas_sm)
            self.amb[alvo] = g
        else:
            self.r.mostrar(formula, unidade=un_res, descricao=descr, casas=casas_sm)
        self.esperados.append((descr, obtido, un_res, casas_sm))
        self.vivas += 1
        return True


def _apostrofos(u: str | None) -> str:
    return re.sub(r"([A-Za-z]\w*)", r"'\1", u) if u else ""


def _expr_valor(v: float, u: str | None) -> str:
    """Valor com unidade para o SMath: 12'MPa, 3'kN*'m, 0.002/'mm."""
    num = f"{v:.10g}"
    if "e" in num:                                   # o SMath não lê 1e-05
        num = f"{v:.12f}".rstrip("0").rstrip(".") or "0"
    if u and u.startswith("1/"):
        return num + "/" + _apostrofos(u[2:])
    return num + _apostrofos(u)


def _raiz_unidade(u: str | None) -> str | None:
    if not u:
        return None
    return re.sub(r"\^2$", "", u) if u.endswith("^2") else f"({u})^0.5"


# ---- dados da barra ----------------------------------------------------------------------------------------------
def dados_barra(doc: DocSmath, proj, f: int, r: dict):
    """Seção, material e comprimentos da barra como definições do SMath (o resto da folha depende delas)."""
    from .passo_a_passo import _sec
    b, s, mat, sec = _sec(proj, f)
    m = proj.sap
    L = float(math.dist(m.juntas[b["i"]], m.juntas[b["j"]]))
    d = r.get("detalhes", {})
    E, Fy, nu = mat["E"], mat["Fy"], mat.get("nu", 0.3)
    doc.r.texto("Dados da barra (podem ser alterados: as contas vivas abaixo são refeitas pelo SMath; os ramos das "
                "fórmulas — inelástica/elástica, Lb ≤ Lp etc. — são os escolhidos pelo programa para estes dados).",
                italico=True, alinhamento="left")
    dados = (
            ("E", E, "MPa", "Módulo de elasticidade"), ("nu", nu, None, "Coeficiente de Poisson"),
            ("F.y", Fy, "MPa", "Tensão de escoamento"), ("f.y", Fy, "MPa", "f_y (notação da NBR 8800)"),
            ("A", sec.A, "mm^2", "Área bruta"), ("A.g", sec.A, "mm^2", None), ("A.e", sec.A, "mm^2", "Área efetiva (= A se não esbelta)"),
            ("I.x", sec.Ix, "mm^4", "Momento de inércia — eixo maior (33)"), ("I.y", sec.Iy, "mm^4", "eixo menor (22)"),
            ("J", sec.J, "mm^4", "Constante de torção"), ("C.w", sec.Cw, "mm^6", "Constante de empenamento"),
            ("S.x", sec.Sx, "mm^3", "Módulo elástico (33)"), ("S.y", sec.Sy, "mm^3", "(22)"),
            ("W", sec.Sx, "mm^3", None), ("S", sec.Sx, "mm^3", None),
            ("Z.x", sec.Zx, "mm^3", "Módulo plástico (33)"), ("Z.y", sec.Zy, "mm^3", "(22)"), ("Z", sec.Zx, "mm^3", None),
            ("r.x", sec.rx, "mm", "Raio de giração (33)"), ("r.y", sec.ry, "mm", "(22)"),
            ("r", min(sec.rx, sec.ry), "mm", "menor raio de giração"),
            ("d", sec.d, "mm", "Altura da seção"), ("D", sec.d, "mm", None), ("b.f", sec.bf, "mm", "Largura da mesa"),
            ("t.f", sec.tf, "mm", "Espessura da mesa"), ("t.w", sec.tw, "mm", "Espessura da alma"),
            ("t", sec.tw, "mm", None), ("h", sec.d - 2 * sec.tf, "mm", "Altura livre da alma"),
            ("x.o", getattr(sec, "xo", 0.0), "mm", "Distância do centro de cisalhamento ao centroide"),
            ("x.0", getattr(sec, "xo", 0.0), "mm", None),
            ("L", L, "mm", "Comprimento da barra (K = 1)"), ("L.c", L, "mm", None), ("L.b", L, "mm", None),
            ("L.cz", L, "mm", None), ("L.x", L, "mm", None), ("L.y", L, "mm", None), ("L.z", L, "mm", None),
            ("K", 1.0, None, None), ("K.x", 1.0, None, None), ("K.y", 1.0, None, None), ("K.z", 1.0, None, None),
            ("C.b", d.get("Cb", 1.0), None, "Fator de momento uniforme"),
            ("gamma.a1", d.get("gama_a1", 1.10), None, "γa1 (NBR 8800)"))
    with doc.r.area("Dados da barra — seção, material e comprimentos (abrir para ver ou alterar)", recolhida=True):
        for nome, v, u, txt in dados:
            if v is None or not math.isfinite(v):
                continue
            doc.dado(nome, v, u, txt)


def acrescentar(r, proj, aisc: dict | None, modo: str = "pior") -> list:
    """Passo a passo (modo "pior" = barra mais solicitada de cada seção, como a memória 10.7; "todos" = cada elemento
    verificado). Devolve os DocSmath (com os valores esperados de cada conta viva)."""
    from .passo_a_passo import barras_do_passo, titulo_barra
    from .memoria_mc import detalhe_barra
    from .passo_a_passo import ficha_sap, flambagem
    if not aisc or modo == "nenhum":
        return []
    from .concreto.tabelas import separar
    aisc, conc = separar(aisc)                  # concreto: o capítulo da memória (a ficha do aço pede Fy, 22/dez)
    if conc:
        from .concreto.memoria import escrever
        from .memoria_calculo.documento import _Numero
        escrever(DocSmath(r), _Numero(), proj, conc)
    if not aisc:
        return []
    docs = []
    r.titulo("Verificação pela norma — passo a passo (contas vivas no SMath)", nivel=1)
    r.texto("Cada elemento verificado." if modo == "todos" else "Pior caso: a barra mais solicitada de cada seção.",
            italico=True, alinhamento="left")
    for f, res in barras_do_passo(aisc, modo):
        r.titulo(titulo_barra(f, res), nivel=2)
        doc = DocSmath(r)
        doc.barra, doc.res = f, res
        with r.area(f"Barra {f}: ficha, flambagem e interação", recolhida=False):
            try:
                ficha_sap(doc, proj, f, res)
                dados_barra(doc, proj, f, res)
                doc.par("Flambagem e resistências — passo a passo", negrito=True)
                flambagem(doc, proj, f, res)
                doc.par("Solicitações e interação — passo a passo", negrito=True)
                detalhe_barra(doc, proj, f, res)
            except Exception as e:  # noqa: BLE001 — a folha diz o motivo; o resto do relatório sai
                doc.par(f"(passo a passo indisponível: {e})", italico=True)
        docs.append(doc)
    return docs
