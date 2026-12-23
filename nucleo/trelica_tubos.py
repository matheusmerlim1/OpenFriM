"""Treliça, torre e andaime tubo a tubo (rodada 17 de organização: saiu de nucleo/trelica3d, que reexporta os
mesmos nomes): achar a feature e o tubo de uma barra, tirar, ajustar (nº de tubos, Ø × parede) e incluir tubos —
guardados na feature (removidos, ajustes, extras) e válidos ao refazer a estrutura."""
from __future__ import annotations

import numpy as np

from nucleo import andaime as A


def da_barra(m, f: int) -> dict | None:
    """Feature (treliça, torre ou andaime) que gerou a barra f."""
    return next((t for t in T3.lista(T3._e(m)) if f in t.get("barras", [])), None)


def chave_da_barra(m, t: dict, f: int) -> str | None:
    """Tubo da feature (chave) que contém a barra f (a barra pode ser um pedaço dele)."""
    pi, pj = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
    for a, b, _, k in T3.tubos(m, t):
        L = float(np.linalg.norm(b - a))
        u = (b - a) / L
        if all(np.linalg.norm(np.cross(p - a, u)) <= 1.0 and -1.0 <= float((p - a) @ u) <= L + 1.0 for p in (pi, pj)):
            return k
    return None


def _por_feature(m, fs) -> tuple[dict, list[int]]:
    """Barras → {nome da feature: (feature, [chaves dos tubos])} e as barras soltas (fora de feature)."""
    grupos, soltas = {}, []
    for f in dict.fromkeys(fs):
        if f not in m.barras:
            continue
        t = da_barra(m, f)
        k = chave_da_barra(m, t, f) if t else None
        if k is None:
            soltas.append(f)
        else:
            grupos.setdefault(t["nome"], (t, []))[1].append(k)
    return grupos, soltas


def remover_tubos(m, fs) -> int:
    """Tira os tubos das barras (ficam fora quando a estrutura for refeita); barra solta: só apaga."""
    from nucleo.modelador import remover_barra
    grupos, soltas = _por_feature(m, fs)
    for f in soltas:
        remover_barra(m, f)
    for t, ks in grupos.values():
        extras = {x[0] for x in t["extras"]}
        t["removidos"] += [k for k in dict.fromkeys(ks) if k not in extras and k not in t["removidos"]]
        t["extras"] = [x for x in t["extras"] if x[0] not in ks]
        for k in ks:
            t["ajustes"].pop(k, None)
            t.get("giros", {}).pop(k, None)
        if t["tipo"] == T3.TUBOS and not t["extras"]:         # Tubos-N sem tubo nenhum: a feature sai
            T3.apagar(m, t["nome"])
        else:
            T3.gerar(m, t)
    return len(soltas) + sum(len(set(ks)) for _, ks in grupos.values())


def ajustar_tubos(m, fs, n: int, D: float, tw: float) -> int:
    """As barras passam a ter n tubos juntos de Ø D × tw (feixe); na feature fica guardado e vale ao refazer."""
    sec = A.secao_tubo(m, D, tw, n)                           # valida antes de mexer
    grupos, soltas = _por_feature(m, fs)
    for f in soltas:
        m.barras[f]["secao"] = sec
    for t, ks in grupos.values():
        for k in ks:
            t["ajustes"][k] = [int(n), float(D), float(tw)]
        T3.gerar(m, t)
    return len(soltas) + sum(len(set(ks)) for _, ks in grupos.values())


def remover_tubo(m, f: int):
    remover_tubos(m, [f])


def ajustar_tubo(m, f: int, n: int, D: float, tw: float):
    ajustar_tubos(m, [f], n, D, tw)


def _na_barra(m, f: int, c) -> bool:
    """O ponto c está sobre a barra f (pontas incluídas, tolerância 1 mm)?"""
    p, q = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
    L = float(np.linalg.norm(q - p))
    u = (q - p) / L
    s = float((c - p) @ u)
    return -1.0 <= s <= L + 1.0 and float(np.linalg.norm(c - p - s * u)) <= 1.0


def incluir_tubo(m, a, b, papel: str = "diagonal", n: int = 1, D: float = A.TUBO_D, tw: float = A.TUBO_T,
                 nome: str | None = None, solta: bool = False, nova_feature: bool = False) -> str | None:
    """Tubo novo entre os pontos a e b: entra na feature `nome` (ou na que tem barra passando por a ou b — nó ou meio
    da barra, que é dividida ali) e vale ao refazer;
    sem feature (ou solta=True: escolhido "fora das features"), vira barra solta com o tubo pedido;
    nova_feature=True: cria a feature Tubos-N com este tubo (Ø × parede dele = o padrão dela) e devolve o nome."""
    from nucleo.modelador import importar_linhas
    a, b = np.asarray(a, float), np.asarray(b, float)
    if float(np.linalg.norm(b - a)) < 1.0:
        raise ValueError("os dois pontos coincidem")
    k = A.chave(a, b)
    if nova_feature:
        A.secao_tubo(m, D, tw, n)                             # valida antes de criar
        aj = {} if int(n) == 1 else {k: [int(n), float(D), float(tw)]}
        return T3.nova(m, T3.TUBOS, [], diametro=float(D), parede=float(tw), extras=[[k, papel]], ajustes=aj)["nome"]
    ts = [] if solta else T3.lista(T3._e(m))
    t = next((x for x in ts if x["nome"] == nome), None) if nome else None
    if nome and t is None and not solta:
        raise ValueError(f"a feature {nome} não existe mais")
    if t is None:
        t = next((x for x in ts if any(_na_barra(m, f, c) for f in x.get("barras", []) if f in m.barras
                                       for c in (a, b))), None)
    sec = A.secao_tubo(m, D, tw, n)
    if t is None:
        importar_linhas(m, [(a, b)], sec)
        return None
    t["removidos"] = [x for x in t["removidos"] if x != k]
    if k not in {x[0] for x in t["extras"]} and k not in {A.chave(p, q) for p, q, _ in T3.segmentos(m, t)}:
        t["extras"].append([k, papel])
    padrao = (t["tipo"] in ("andaime", "plataforma", T3.TUBOS)
              and (int(n), float(D), float(tw)) == (1, float(t["diametro"]), float(t["parede"])))
    if not padrao:                                            # tubo diferente do padrão da feature: fica no ajuste
        t["ajustes"][k] = [int(n), float(D), float(tw)]
    T3.gerar(m, t)
    return t["nome"]


from nucleo import trelica3d as T3  # noqa: E402 — no fim: as duas se importam (qualquer uma pode vir primeiro)
