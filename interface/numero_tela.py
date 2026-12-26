"""Números exibidos na tela com um separador decimal só, o do idioma (UX A12, 25/dez).

Antes cada tela formatava do seu jeito e a mesma janela misturava ponto e vírgula: "razão 0.610" no painel Barra
selecionada ao lado da tabela "-1,14113" e da legenda "0,61"; "fctm = 2.90 MPa" junto de "120,0 mm" (Material
concreto, onde o separador de milhar trocado por espaço apagava também a vírgula de "ν = 0,2"); "z = 9.50 m" junto de
"35,0 m/s" (Vento). E a tabela de resultados mostrava 6 algarismos ("0,193326") com "Casas decimais = 2" nas Opções do
gráfico. Aqui: num()/sig() põem o separador de nucleo.idioma.decimal() (vírgula em pt/es, ponto em en — o mesmo das
legendas, OpcoesGrafico.texto) e DelegadoNumero mostra as células numéricas com as casas das Opções do gráfico (o
valor guardado na célula continua o número: ordenação e cópia não mudam)."""
from __future__ import annotations

import math

from PySide6.QtWidgets import QStyledItemDelegate

from nucleo import idioma as _idioma


def _sep(s: str) -> str:
    """Ponto → separador do idioma atual (o módulo já importado: o 'from … import' a cada número passava pelo
    gancho de import do shiboken, ~1 µs, e a tabela de resultados formata milhares por ajuste)."""
    return s.replace(".", _idioma.decimal())


def num(v, casas: int = 3) -> str:
    """Número com 'casas' casas fixas e o separador do idioma; texto passa direto; inteiro fica inteiro."""
    if isinstance(v, str) or v is None:
        return "" if v is None else v
    if isinstance(v, int) and not isinstance(v, bool):
        return str(v)
    return _sep(f"{float(v):.{int(casas)}f}")


def sig(v, algarismos: int = 6) -> str:
    """Número com 'algarismos' significativos (formato g) e o separador do idioma."""
    return _sep(f"{float(v):.{int(algarismos)}g}")


def milhar(v) -> str:
    """Inteiro com espaço fino entre milhares ("30 672"), sem separador decimal."""
    return f"{float(v):,.0f}".replace(",", "\u202f")


def pela_opcao(v: float, opc=None) -> str:
    """Como a legenda: casas (ou científico) das Opções do gráfico; sem opções, 6 algarismos significativos. Um valor
    não nulo que as casas zerariam (deslocamento pequeno com 2 casas) sai em notação científica, não como "0,00"."""
    if opc is None:
        return sig(v)
    s = opc.texto(v)
    if not opc.cientifico and math.isfinite(v) and s.strip("-0,.") == "":
        if v:
            return _sep(f"{float(v):.{max(int(opc.decimais), 1)}e}")
        return num(0.0, opc.decimais)              # zero com as casas da coluna ("0,00", não "0" nem "-0,00")
    return s


class DelegadoNumero(QStyledItemDelegate):
    """Célula com float: texto pelas Opções do gráfico de opcoes() (None = 6 algarismos); o resto como está."""

    def __init__(self, opcoes, pai=None):
        super().__init__(pai)
        self.opcoes = opcoes

    def displayText(self, valor, locale):  # noqa: N802 — nome do Qt
        if isinstance(valor, float):
            return pela_opcao(valor, self.opcoes())
        return super().displayText(valor, locale)
