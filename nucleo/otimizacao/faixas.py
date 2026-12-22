"""Faixas da Análise otimizada (pedido de 22/dez: "seleciona o range, se é a altura de 100 em 100 ou 50 em 50, 5
menores e 5 maiores … perfil pode ser algo também, 5 perfis menores, maiores"):

- alturas(atual, passo, menos, mais): os valores em torno do atual, no passo dado (nunca ≤ 0);
- vizinhos(perfil, menos, mais, ordem, mesma_serie): os perfis da MESMA família do catálogo (W (AISC), U (Gerdau)…,
  ou a família paramétrica L/U/TUBO/SHS… da treliça), ordenados pela massa por metro (área) ou pela altura d — os
  N menores e os N maiores em torno do atual; mesma_serie = só os da mesma altura nominal (W 200 × …);
- combinacoes(escolhas): o produto das variações (cada uma com o valor atual incluído) e total(escolhas), com o
  limite LIMITE_RODADAS (acima dele a janela avisa e corta).
Sem Qt."""
from __future__ import annotations

import itertools
import re
from functools import lru_cache

from nucleo import trelica_perfis as TP

LIMITE_RODADAS = 200            # mais que isto: a janela avisa e roda só as primeiras
AVISO_RODADAS = 60              # acima disto: aviso amarelo (vai demorar)
ORDENS = {"massa": "massa por metro (kg/m)", "altura": "altura da seção (d)"}


# ---- alturas e outras cotas -----------------------------------------------------------------------------------------
def alturas(atual: float, passo: float, menos: int, mais: int, minimo: float = 1.0) -> list[float]:
    """[atual − menos·passo, …, atual, …, atual + mais·passo], sem valores abaixo de `minimo` (mm)."""
    passo = abs(float(passo)) or 1.0
    vals = [float(atual) + k * passo for k in range(-int(menos), int(mais) + 1)]
    return [round(v, 6) for v in vals if v >= minimo]


# ---- perfis vizinhos ------------------------------------------------------------------------------------------------
def serie(nome: str) -> str:
    """Altura nominal do nome de catálogo: "W200X26.6" → "W200", "U 152x15.6" → "U 152"; "" se não tem."""
    m = re.match(r"^\s*([A-Za-z]+\s*\d+(?:[.,]\d+)?)\s*[xX×]", str(nome or ""))
    return m.group(1).upper().replace(" ", "") if m else ""


@lru_cache(maxsize=4096)
def _area_param(nome: str) -> float:
    s = TP.secao_parametrica(nome, "A36")
    return float(s.get("Area", 0) or 0) if s else 0.0


def _familia_catalogo(nome: str, cat: dict) -> list[tuple[str, float, float]] | None:
    e = cat.get(nome)
    if e is None:
        return None
    fam, forma = e.get("familia"), e.get("forma")
    return [(n, float(c.get("A", 0) or 0), float(c.get("d", 0) or 0)) for n, c in cat.items()
            if c.get("familia") == fam and c.get("forma") == forma and not c.get("Composto")]


def _familia_parametrica(nome: str) -> list[tuple[str, float, float]] | None:
    p = TP.parametrico(nome)
    if p is None:
        return None
    from nucleo.perfis_lista import parametricos
    fam = p[0]
    vistos, out = set(), []
    for n in [nome] + parametricos():
        q = TP.parametrico(n)
        if q is None or q[0] != fam:
            continue
        c = TP.canonico(n)
        if c in vistos:
            continue
        vistos.add(c)
        out.append((n, _area_param(n), float(q[1].get("d", 0) or 0)))
    return out


def familia(nome: str, cat: dict | None = None) -> list[tuple[str, float, float]]:
    """[(nome, área mm², d mm)] dos perfis da mesma família do nome (ele incluso); [] se não há família."""
    if cat is None:
        from nucleo.edicao.secoes import catalogo
        cat = catalogo()
    return _familia_catalogo(nome, cat) or _familia_parametrica(nome) or []


def vizinhos(nome: str, menos: int, mais: int, ordem: str = "massa", mesma_serie: bool = False,
             cat: dict | None = None) -> list[str]:
    """Os `menos` perfis abaixo e os `mais` acima do atual na família, na ordem pedida, com o atual no meio.
    Perfil sem família (seção só do modelo): [nome]."""
    fam = familia(nome, cat)
    if not fam:
        return [nome]
    if mesma_serie and serie(nome):
        fam = [x for x in fam if serie(x[0]) == serie(nome)] or fam
    k = 2 if ordem == "altura" else 1
    fam = sorted(fam, key=lambda x: (x[k], x[1] if k == 2 else x[2], x[0]))
    nomes = [x[0] for x in fam]
    can = TP.canonico(nome) if TP.parametrico(nome) else nome
    i = next((j for j, n in enumerate(nomes) if n == nome or (TP.parametrico(n) and TP.canonico(n) == can)), None)
    if i is None:
        return [nome]
    return nomes[max(0, i - int(menos)):i] + [nome] + nomes[i + 1:i + 1 + int(mais)]


# ---- produto das variações ------------------------------------------------------------------------------------------
def total(valores_por_variavel: dict) -> int:
    """Nº de rodadas = produto do nº de valores de cada variável escolhida (1 = só o modelo atual)."""
    n = 1
    for vs in valores_por_variavel.values():
        n *= max(1, len(vs))
    return n


def combinacoes(valores_por_variavel: dict, limite: int = LIMITE_RODADAS) -> list[dict]:
    """[{chave: valor}] — o produto das variações, até `limite` combinações (a 1ª é sempre a de valores atuais se
    eles estão nas listas, para a comparação partir do modelo de hoje)."""
    chaves = list(valores_por_variavel)
    listas = [list(valores_por_variavel[k]) or [None] for k in chaves]
    out = [dict(zip(chaves, c)) for c in itertools.islice(itertools.product(*listas), limite)]
    return out


def texto_valores(valores: list, unidade: str = "mm", max_itens: int = 6) -> str:
    """"800, 900, … 1 800 mm (11 valores)" — o rótulo vivo do controle da faixa."""
    def f(v):
        if isinstance(v, (int, float)):
            return f"{v:,.0f}".replace(",", " ") if abs(v - round(v)) < 1e-9 else f"{v:.1f}".replace(".", ",")
        return str(v)
    vs = [f(v) for v in valores]
    if len(vs) > max_itens:
        vs = vs[:2] + ["…"] + vs[-1:]
    un = f" {unidade}" if unidade else ""
    return f"{', '.join(vs)}{un} ({len(valores)} valor{'es' if len(valores) != 1 else ''})"
