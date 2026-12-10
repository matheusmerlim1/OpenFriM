"""Converte expressões em notação infixa para a notação pós-fixa (RPN) do SMath.

Sintaxe aceita:
    números        12   3.5   1e-3
    variáveis      S.y   σ.adm   y'   A.x1      (ponto = subscrito, como no SMath)
    unidades       'MPa  'kN  'm               (apóstrofo antes do nome)
                   500'MPa  equivale a  500*'MPa
    strings        "OK"
    operadores     + - * / ^   < > <= >= == (≡)   unário -
    funções        sqrt(x)  sin(x)  if(c, a, b)  max(a, b) ...
    parênteses     (a + b)*c   -> viram <e type="bracket">(</e> no SMath

Cada nó da árvore guarda o que precisa para gerar XML e para estimar a altura
que a fórmula vai ocupar na folha (evita regiões sobrepostas).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

# ---------------------------------------------------------------- tokenização

_TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
  | (?P<unit>'[^\W\d][\w°]*)
  | (?P<str>"[^"]*")
  | (?P<name>[^\W\d][\w.]*'*)
  | (?P<op><=|>=|==|!=|[-+*/^<>≤≥≡≠,()])
    """,
    re.VERBOSE | re.UNICODE,
)

_OP_NORMALIZA = {"<=": "≤", ">=": "≥", "==": "≡", "!=": "≠"}

# precedência e associatividade dos operadores binários
_BINARIOS = {
    "≡": (1, "L"), "≠": (1, "L"), "<": (1, "L"), ">": (1, "L"), "≤": (1, "L"), "≥": (1, "L"),
    "+": (2, "L"), "-": (2, "L"),
    "*": (3, "L"), "/": (3, "L"),
    "^": (5, "R"),
}
_PREC_UNARIO = 4


@dataclass
class Token:
    tipo: str
    valor: str


def tokenizar(texto: str) -> list[Token]:
    tokens: list[Token] = []
    pos = 0
    while pos < len(texto):
        m = _TOKEN_RE.match(texto, pos)
        if not m:
            raise SyntaxError(f"caractere inesperado em {texto!r}, posição {pos}: {texto[pos]!r}")
        pos = m.end()
        tipo = m.lastgroup
        if tipo == "ws":
            continue
        valor = m.group()
        if tipo == "unit":
            valor = valor[1:]
            # 500'MPa  ->  500 * 'MPa  (multiplicação implícita número·unidade)
            if tokens and tokens[-1].tipo in ("num", "name", "unit") or (tokens and tokens[-1].valor == ")"):
                tokens.append(Token("op", "*"))
        elif tipo == "str":
            valor = valor[1:-1]
        elif tipo == "op":
            valor = _OP_NORMALIZA.get(valor, valor)
        tokens.append(Token(tipo, valor))
    return tokens


# ---------------------------------------------------------------- árvore


@dataclass
class No:
    tipo: str                 # num | name | unit | str | bin | un | func | paren
    valor: str = ""
    filhos: list["No"] = field(default_factory=list)

    # ---- serialização RPN
    def rpn(self) -> list[str]:
        if self.tipo == "num" or self.tipo == "name":
            return [f'<e type="operand">{escape(self.valor)}</e>']
        if self.tipo == "unit":
            return [f'<e type="operand" style="unit">{escape(self.valor)}</e>']
        if self.tipo == "str":
            return [f'<e type="operand" style="string">{escape(self.valor)}</e>']
        if self.tipo == "bin":
            a, b = self.filhos
            # numa fração ou num expoente o próprio desenho já agrupa: dispensa parênteses
            if self.valor in ("/", "^"):
                b = b.sem_parenteses()
                if self.valor == "/":
                    a = a.sem_parenteses()
            return a.rpn() + b.rpn() + [f'<e type="operator" args="2">{escape(self.valor)}</e>']
        if self.tipo == "un":
            return self.filhos[0].rpn() + [f'<e type="operator" args="1">{escape(self.valor)}</e>']
        if self.tipo == "func":
            saida: list[str] = []
            for f in self.filhos:
                saida += f.sem_parenteses().rpn()
            n = len(self.filhos)
            if self.valor in ("min", "max") and n > 1:
                # o SMath não aceita min(a, b) (dá erro "#"): min/max recebem um vetor -> min(mat(a, b, 2, 1))
                return saida + ['<e type="operand">%d</e>' % n, '<e type="operand">1</e>',
                                f'<e type="function" args="{n + 2}">mat</e>',
                                f'<e type="function" args="1">{self.valor}</e>']
            return saida + [f'<e type="function" args="{n}">{escape(self.valor)}</e>']
        if self.tipo == "paren":
            return self.filhos[0].rpn() + ['<e type="bracket">(</e>']
        raise ValueError(self.tipo)

    def sem_parenteses(self) -> "No":
        no = self
        while no.tipo == "paren":
            no = no.filhos[0]
        return no

    # ---- estimativa de altura em px (ascendente, descendente) para fonte 10
    def caixa(self) -> tuple[int, int]:
        if self.tipo in ("num", "name", "unit", "str"):
            # subscritos (S.y) descem um pouco mais
            return (11, 9 if "." in self.valor and self.tipo == "name" else 6)
        if self.tipo == "bin":
            a, b = self.filhos
            if self.valor == "/":
                ha = sum(a.sem_parenteses().caixa())
                hb = sum(b.sem_parenteses().caixa())
                return (ha + 4, hb + 4)
            if self.valor == "^":
                asc, desc = a.caixa()
                he = sum(b.sem_parenteses().caixa())
                return (max(asc, int(asc * 0.4) + he), desc)
            return _max_caixa(a.caixa(), b.caixa())
        if self.tipo == "un":
            return self.filhos[0].caixa()
        if self.tipo == "func":
            asc, desc = (11, 6)
            for f in self.filhos:
                asc, desc = _max_caixa((asc, desc), f.sem_parenteses().caixa())
            if self.valor == "sqrt":
                asc += 4
            if self.valor in ("min", "max") and len(self.filhos) > 1:
                # vira min(vetor): os argumentos ficam empilhados numa coluna
                total = sum(sum(f.sem_parenteses().caixa()) + 4 for f in self.filhos) + 6
                return (total // 2 + 2, total - total // 2 + 2)
            if self.valor == "if":
                # o if do SMath é desenhado em linhas empilhadas
                total = sum(sum(f.caixa()) for f in self.filhos) + 6
                return (total // 2, total - total // 2)
            return (asc + 2, desc + 2)
        if self.tipo == "paren":
            asc, desc = self.filhos[0].caixa()
            return (asc + 2, desc + 2)
        return (11, 6)

    def largura(self) -> int:
        """Estimativa grosseira de largura em px (só para o atributo width)."""
        if self.tipo in ("num", "name", "unit", "str"):
            return 7 * len(self.valor) + 4
        if self.tipo == "bin":
            a, b = (f.sem_parenteses() for f in self.filhos)
            if self.valor == "/":
                return max(a.largura(), b.largura()) + 6
            if self.valor == "^":
                return a.largura() + int(b.largura() * 0.7)
            return a.largura() + b.largura() + 14
        if self.tipo == "un":
            return self.filhos[0].largura() + 10
        if self.tipo == "func":
            return 7 * len(self.valor) + sum(f.largura() + 8 for f in self.filhos) + 10
        if self.tipo == "paren":
            return self.filhos[0].largura() + 12
        return 20


def _max_caixa(a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
    return (max(a[0], b[0]), max(a[1], b[1]))


# ---------------------------------------------------------------- parser (precedence climbing)


class _Parser:
    def __init__(self, texto: str):
        self.texto = texto
        self.tokens = tokenizar(texto)
        self.i = 0

    def espiar(self) -> Token | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def consumir(self, valor: str | None = None) -> Token:
        tok = self.espiar()
        if tok is None or (valor is not None and tok.valor != valor):
            esperado = f"'{valor}'" if valor else "mais conteúdo"
            raise SyntaxError(f"esperava {esperado} em {self.texto!r}")
        self.i += 1
        return tok

    def analisar(self) -> No:
        no = self.expr(0)
        if self.espiar() is not None:
            raise SyntaxError(f"sobrou '{self.espiar().valor}' em {self.texto!r}")
        return no

    def expr(self, prec_min: int) -> No:
        esq = self.unario()
        while True:
            tok = self.espiar()
            if tok is None or tok.tipo != "op" or tok.valor not in _BINARIOS:
                return esq
            prec, assoc = _BINARIOS[tok.valor]
            if prec < prec_min:
                return esq
            self.consumir()
            dir_ = self.expr(prec + 1 if assoc == "L" else prec)
            esq = No("bin", tok.valor, [esq, dir_])

    def unario(self) -> No:
        tok = self.espiar()
        if tok is not None and tok.tipo == "op" and tok.valor in "-+":
            self.consumir()
            operando = self.expr(_PREC_UNARIO)
            return operando if tok.valor == "+" else No("un", "-", [operando])
        return self.primario()

    def primario(self) -> No:
        tok = self.consumir()
        if tok.tipo in ("num", "unit", "str"):
            return No(tok.tipo, tok.valor)
        if tok.tipo == "name":
            prox = self.espiar()
            if prox is not None and prox.valor == "(":
                self.consumir("(")
                args: list[No] = []
                if self.espiar() is not None and self.espiar().valor != ")":
                    args.append(self.expr(0))
                    while self.espiar() is not None and self.espiar().valor == ",":
                        self.consumir(",")
                        args.append(self.expr(0))
                self.consumir(")")
                return No("func", tok.valor, args)
            return No("name", tok.valor)
        if tok.valor == "(":
            dentro = self.expr(0)
            self.consumir(")")
            return No("paren", "(", [dentro])
        raise SyntaxError(f"token inesperado '{tok.valor}' em {self.texto!r}")


def analisar(texto: str) -> No:
    """Transforma uma string infixa numa árvore de expressão."""
    return _Parser(texto).analisar()
