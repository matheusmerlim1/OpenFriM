"""Peças da base na lista de corte (29/dez, coordenador: o chumbador, a placa e o bloco saíam no detalhe da base como
"CH:" e "PB:", sem o nº do item da lista):
- chumbador: já é item da lista (acessório); `por_no[("Chumbador", nó)]` dá o nº dele;
- placa de base (ligação "placa"): item "Placa de base B × L × tp" (aço, massa pela área), um por apoio;
- bloco de concreto (ressalto; o comum às pernas de um pilar = um bloco): item "Bloco de concreto bx × by × h",
  material "Concreto f'c …", sem massa (a massa da lista é a do aço).
O detalhe da base escreve "Item N: …" com esses números (nucleo/detalhe/bases_anotar)."""
from __future__ import annotations

from nucleo import idioma as I

RHO_ACO = 7.85e-6            # kg/mm³


def completar(m, pecas: list, its: list, itens: list, por_no: dict) -> float:
    """Acrescenta placas e blocos a itens (ItemCorte) e preenche por_no; → massa de aço acrescentada."""
    from nucleo.detalhe.lista import ItemCorte
    from nucleo.lista_material import chave_acessorio
    mapa = {}
    for k, it in enumerate(its):
        if it.get("tipo") == "acessorio" and k < len(itens):
            mapa.setdefault(chave_acessorio(it), itens[k].numero)
    for p in pecas:
        if p.get("tipo") == "acessorio" and p.get("no") is not None and chave_acessorio(p) in mapa:
            por_no[(p["nome"], p["no"])] = mapa[chave_acessorio(p)]
    extra = 0.0
    placas: dict = {}
    for j, ch in sorted((getattr(m, "chumbadores", None) or {}).items(), key=lambda kv: str(kv[0])):
        if isinstance(ch, dict) and ch.get("ligacao", "placa") == "placa" and j in m.juntas:
            placas.setdefault(dimensoes_placa(ch), []).append(j)
    for (bx, by, tp), js in placas.items():
        n = len(itens) + 1
        massa = bx * by * tp * RHO_ACO
        mat = str((next(iter(m.chumbadores.values())) or {}).get("placa_material") or "ASTM A36")
        itens.append(ItemCorte(n, f"placa|{bx:.0f}|{by:.0f}|{tp:g}", len(js),
                               f"{I.t('Placa de base')} {bx:.0f} × {by:.0f} × {tp:g}", None, mat, massa,
                               massa * len(js), []))
        extra += massa * len(js)
        por_no.update({("Placa", j): n for j in js})
    from nucleo.detalhe import blocos as BL
    grupos: dict = {}
    for b in BL.blocos(m):
        if b.get("sapata"):                       # a sapata da aba 4 já é item da lista (acessório)
            continue
        grupos.setdefault((b["bx"], b["by"], b["h"], b["fc"]), []).append(b)
    for (bx, by, h, fc), bs in grupos.items():
        n = len(itens) + 1
        mat = I.t("Concreto") + (f" f'c {fc:g} MPa" if fc else "")
        itens.append(ItemCorte(n, f"bloco|{bx:.0f}|{by:.0f}|{h:.0f}|{fc:g}", len(bs),
                               f"{I.t('Bloco de concreto')} {bx:.0f} × {by:.0f} × {h:.0f}", None, mat, None, None,
                               []))
        por_no.update({("Bloco", j): n for b in bs for j in b["js"]})
    return extra


def dimensoes_placa(ch: dict) -> tuple[float, float, float]:
    """(B em X, L em Y, tp) da placa de base: as digitadas (nucleo/chumbadores_base) ou, sem elas, a grade dos
    chumbadores + BORDA de cada lado; tp digitada (padrão 16 mm)."""
    from nucleo.chumbadores_base import placa
    return placa(ch)
