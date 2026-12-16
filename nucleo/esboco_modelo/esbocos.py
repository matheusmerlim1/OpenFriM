"""Vários esboços no mesmo plano, como o FeatureManager do SOLIDWORKS (Esboço1, Esboço2…).

Cada entidade (linha, arco, ponto) guarda o nome do esboço em "esboco"; a lista ``e["esbocos"]`` diz o plano de
cada um. Clicar no plano cria um esboço NOVO; só clicar num esboço da árvore abre ele para editar. Dentro de um
esboço, as entidades dos outros aparecem (cinza) e servem para encostar o ponto, mas não são editadas.

Entidade sem "esboco" (arquivo antigo, linhas vindas das barras/IGES/SOLIDWORKS sem plano conhecido) segue a regra
antiga: é de qualquer esboço do plano em que está. Arquivo antigo: as entidades de cada plano viram um esboço
(Esboço1, Esboço2… na ordem dos planos) — ``migrar``. Modelo aberto ou importado (barras, IGES, SOLIDWORKS): as
linhas soltas viram um esboço por origem (ou o Esboço 3D) — ``adotar.adotar``.
"""
from __future__ import annotations

import re

from .planos import ESBOCO_3D

TIPOS = ("linhas", "arcos", "pontos")


def lista(e: dict) -> list[dict]:
    return e.setdefault("esbocos", [])


def nomes(e: dict) -> list[str]:
    return [s["nome"] for s in lista(e)]


def plano_de(e: dict, nome: str) -> str | None:
    return next((s["plano"] for s in lista(e) if s["nome"] == nome), None)


def novo(e: dict, plano: str, t: int | None = None) -> str:
    """Esboço novo no plano: nome Esboço<n> com n = maior + 1; t = carimbo da linha do tempo (nucleo/linha_tempo)."""
    n = max((int(x.group(1)) for x in (re.fullmatch(r"Esboço(\d+)", s) for s in nomes(e)) if x), default=0) + 1
    planos = {getattr(p, "nome", "") for p in e.get("planos", [])}     # plano renomeado "Esboço<n>" (nucleo.renomear)
    while f"Esboço{n}" in planos:
        n += 1
    lista(e).append({"nome": f"Esboço{n}", "plano": plano, **({"t": t} if t else {})})
    return f"Esboço{n}"


def pertence(o: dict, atual: str | None) -> bool:
    """A entidade é editável no esboço atual (a sem esboço é de todos os do plano dela)."""
    t = o.get("esboco")
    return not t or atual is None or t == atual


def entidades(e: dict, nome: str) -> dict:
    return {t: [k for k, o in enumerate(e.get(t, [])) if o.get("esboco") == nome] for t in TIPOS}


def vazio(e: dict, nome: str) -> bool:
    return not any(entidades(e, nome).values())


def marcar(e: dict, atual: str, plano: str) -> int:
    """Entidades novas (sem esboço) desenhadas no plano do esboço atual passam a ser dele. Devolve quantas."""
    n = 0
    for t in TIPOS:
        for o in e.get(t, []):
            if not o.get("esboco") and o.get("plano") == plano:
                o["esboco"] = atual
                n += 1
    return n


def migrar(e: dict, planos: list[str]) -> None:
    """Arquivo antigo (sem lista de esboços): um esboço por plano com entidades, na ordem dos planos."""
    sem = [o for t in TIPOS for o in e.get(t, []) if not o.get("esboco") and o.get("plano") in planos
           and o.get("plano") != ESBOCO_3D]
    for pl in planos:
        if any(o.get("plano") == pl for o in sem):
            nome = novo(e, pl)
            for o in sem:
                if o.get("plano") == pl:
                    o["esboco"] = nome


def remover(e: dict, nome: str, com_entidades: bool = True) -> int:
    """Tira o esboço da lista; com_entidades: apaga as linhas/arcos/pontos dele (e as relações/cotas que os usam)."""
    e["esbocos"] = [s for s in lista(e) if s["nome"] != nome]
    if not com_entidades:
        return 0
    from nucleo.esboco_rel import limpar_referencias
    n = 0
    for t in TIPOS:
        fica = [o for o in e.get(t, []) if o.get("esboco") != nome]
        n += len(e.get(t, [])) - len(fica)
        e[t] = fica
    limpar_referencias(e)
    return n
