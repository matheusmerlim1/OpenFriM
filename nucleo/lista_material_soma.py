"""Lista de material consolidada e totais (pedido de 25/dez: "uma lista completa e uma consolidada"): a partir das
peças soltas de nucleo/lista_material (uma entrada por peça, qtd 1), uma linha por

- perfil: mesma seção e material — quantidade de peças, comprimento, massa e área de pintura totais;
- chapa: mesma espessura e material (chapas, reforços e tampas juntos) — área da face e massa totais;
- cordão de solda: mesma perna e material — comprimento e massa;
- acessório: mesmo tipo e especificação — quantidade (comprimento e massa quando houver, ex. lingas).

A soma de cada coluna da consolidada é a soma da lista completa (mesmas peças): a massa total × g = peso próprio."""
from __future__ import annotations

ORDEM = ("perfil", "chapa", "solda", "acessorio")


def _chave(it: dict) -> tuple:
    tp = it["tipo"]
    if tp == "perfil":
        return tp, it["secao"], it["material"]
    if tp == "chapa":
        return tp, it["esp"], it["material"]
    if tp == "solda":
        return tp, it["perna"], it["material"]
    return tp, it["nome"], repr(it["espec"])


def _soma(a, b):
    """Soma que mantém None quando nenhuma das peças tem o valor (ex. comprimento de chapa)."""
    if b is None:
        return a
    return b if a is None else a + b


CAMPOS = {"perfil": ("secao", "perfil", "forma", "t3", "tw", "material"), "chapa": ("esp", "material"),
          "solda": ("perna", "material"), "acessorio": ("nome", "espec", "prefixo")}


def consolidar(pcs: list[dict]) -> list[dict]:
    """[{tipo, qtd, L, massa, area, + campos do tipo}] — L/massa/area somados (None se nenhuma peça tem)."""
    grupos: dict = {}
    for it in pcs:
        k = _chave(it)
        g = grupos.get(k)
        if g is None:
            g = grupos[k] = {"tipo": it["tipo"], "qtd": 0, "L": None, "massa": None, "area": None,
                             **{c: it.get(c) for c in CAMPOS[it["tipo"]]}}
        g["qtd"] += it["qtd"]
        for c in ("L", "massa", "area"):
            g[c] = _soma(g[c], it[c])
    return sorted(grupos.values(), key=lambda g: (ORDEM.index(g["tipo"]), str(_chave(g)[1:])))


def totais(pcs: list[dict]) -> dict:
    """Massa e área de todas as peças; quantidade e comprimento das peças de perfil; nº total de peças."""
    perf = [it for it in pcs if it["tipo"] == "perfil"]
    return {"massa": sum(it["massa"] or 0.0 for it in pcs), "area": sum(it["area"] or 0.0 for it in pcs),
            "qtd_perfis": len(perf), "comprimento_perfis": sum(it["L"] for it in perf),
            "massa_perfis": sum(it["massa"] for it in perf), "area_perfis": sum(it["area"] for it in perf),
            "qtd": sum(it["qtd"] for it in pcs)}
