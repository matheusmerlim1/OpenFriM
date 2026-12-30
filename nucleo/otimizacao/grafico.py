"""Séries dos gráficos da Análise otimizada (pedido de 29/dez: "gerar um gráfico mostrando a maior tensão ou o fator
variando ao longo do perfil … para ter ideia de qual é o mais eficaz").

O gráfico padrão continua o massa × razão máxima (pontos). As outras opções põem as variantes no eixo x NA ORDEM
DA FAIXA (do menor para o maior valor de cada variável — o perfil mais leve à esquerda), com o nome do perfil (ou
o valor da cota) no eixo, e uma linha por grandeza:
- razão máxima (todas as normas) e razão por norma (uma linha por norma marcada) — com o tracejado do fator;
- maior tensão normal nas barras (MPa; a janela converte para a unidade escolhida no programa);
- deslocamento máximo (mm) e reação máxima (kN);
- eficiência = razão máxima ÷ massa, em razão por tonelada: quanto do limite cada tonelada de aço está usando.
  Maior = o aço está mais aproveitado; vale entre as que atendem (verdes) — a vermelha passa do fator.
Sem Qt."""
from __future__ import annotations

from nucleo.otimizacao.relatorio import br

MODOS = {"massa_razao": "Massa × razão máxima", "razao": "Razão máxima por variante",
         "normas": "Razão por norma", "tensao": "Maior tensão nas barras", "desloc": "Deslocamento máximo",
         "reacao": "Reação máxima", "eficiencia": "Eficiência (razão por tonelada)"}
# grandeza de unidade (nucleo.grafico.UNIDADES) de cada modo; None = sem unidade
GRANDEZA = {"tensao": "tensao", "desloc": "desloc", "reacao": "forca"}
UNIDADE_BASE = {"tensao": "MPa", "desloc": "mm", "forca": "kN"}
EIXO_Y = {"razao": "Razão máxima", "normas": "Razão máxima", "tensao": "Tensão normal máx.",
          "desloc": "Deslocamento máx.", "reacao": "Reação máx.", "eficiencia": "Razão por tonelada"}
DICA = {"massa_razao": "Massa × razão máxima de cada variante: verde atende, vermelho não; o tracejado é o fator "
                       "pedido e o círculo azul marca a ótima (a mais leve abaixo dele)",
        "razao": "A maior razão de todas as normas em cada variante, na ordem da faixa (o perfil mais leve à "
                 "esquerda); tracejado = fator pedido",
        "normas": "Uma linha por norma marcada: a maior razão de cada norma em cada variante; tracejado = fator",
        "tensao": "A maior tensão normal nas barras (|P|/A + |M3|/S33 + |M2|/S22, como o Frame stresses do "
                  "SAP2000) em cada variante, na unidade de tensão escolhida no programa",
        "desloc": "O maior deslocamento dos nós nas combinações verificadas, em cada variante",
        "reacao": "A maior reação de apoio nas combinações verificadas, em cada variante",
        "eficiencia": "Eficiência = razão máxima ÷ massa (por tonelada): quanto do limite cada tonelada de aço usa. "
                      "Maior = aço mais aproveitado; compare só as verdes (as vermelhas passam do fator)"}


def _chave_ordem(r: dict, valores_por_variavel: dict) -> tuple:
    out = []
    for k, vs in valores_por_variavel.items():
        x = r.get("valores", {}).get(k)
        out.append(vs.index(x) if x in vs else -1)
    return tuple(out)


def ordem(resultados: list[dict], valores_por_variavel: dict | None) -> list[int]:
    """Índices das variantes na ordem da faixa (a 1ª variável manda; empate: a seguinte); sem faixas, como vieram."""
    idx = list(range(len(resultados)))
    if not valores_por_variavel:
        return idx
    return sorted(idx, key=lambda i: (_chave_ordem(resultados[i], valores_por_variavel), i))


def _curto(v) -> str:
    if isinstance(v, (int, float)):
        return br(v, 0)
    return str(v)


def rotulo(r: dict, valores_por_variavel: dict | None) -> str:
    """Rótulo do eixo x: os valores das variáveis que variam ("W250X38.5", "W250X38.5 · 700"); senão o nome."""
    ks = [k for k, vs in (valores_por_variavel or {}).items() if len(vs) > 1] or list(valores_por_variavel or {})
    vals = [_curto(r.get("valores", {}).get(k)) for k in ks if r.get("valores", {}).get(k) is not None]
    return " · ".join(vals) if vals else str(r.get("nome", ""))


def valor(r: dict, modo: str, norma: str | None = None):
    """Número da variante no modo (None se não há)."""
    if r.get("erro"):
        return None
    if modo == "normas":
        return (r.get("normas", {}).get(norma) or {}).get("razao")
    if modo == "razao":
        return r.get("razao_max")
    if modo == "eficiencia":
        m, x = r.get("massa"), r.get("razao_max")
        return None if not m or x is None else float(x) / (float(m) / 1000.0)
    return r.get(modo)


def serie(resultados: list[dict], modo: str, normas=(), valores_por_variavel: dict | None = None,
          fator_un: float = 1.0) -> dict:
    """{"idx": [índice da variante], "x": [rótulo], "linhas": [(nome, [y|None])], "fator": bool, "eixo_y": str}
    — fator_un multiplica os valores (conversão para a unidade escolhida)."""
    if modo not in MODOS or modo == "massa_razao":
        raise ValueError(f"modo de gráfico em linha desconhecido: {modo}")
    idx = ordem(resultados, valores_por_variavel)
    xs = [rotulo(resultados[i], valores_por_variavel) for i in idx]

    def ys(norma=None):
        out = []
        for i in idx:
            v = valor(resultados[i], modo, norma)
            out.append(None if v is None else float(v) * fator_un)
        return out
    if modo == "normas":
        linhas = [(n, ys(n)) for n in normas]
    else:
        linhas = [(MODOS[modo], ys())]
    return {"idx": idx, "x": xs, "linhas": linhas, "fator": modo in ("razao", "normas"), "eixo_y": EIXO_Y[modo]}
