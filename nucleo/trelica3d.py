"""Treliças do pau de carga no modelo: a feature guarda os parâmetros (linhas do esboço, nº de tubos, seção, painel,
padrão, perfis por papel) e as barras que gerou — editar refaz as barras. Vive em m.esboco["trelicas"] e no .$2k na
tabela "OPENSEES INTERFACE - TRELICAS".

Tipos: "linha" (cada linha do esboço vira uma treliça com N tubos) e "torre" (o contorno fechado que contém a linha
clicada sobe com a altura dada)."""
from __future__ import annotations

import numpy as np

from nucleo import trelica_geo as TG

TABELA = "OPENSEES INTERFACE - TRELICAS"
APOIOS_BASE = {"nenhum": "Sem apoio na base", "rotula": "Rotulado (só translações)", "engaste": "Engastado"}
PADRAO = dict(tipo="linha", pontas="ambas", tubos=3, b0=600.0, h0=600.0, b1=0.0, h1=0.0, painel=1000.0, padrao="x", rot=0.0,
              altura=6000.0, planta="nenhum", apoio="nenhum", inverter=False, rotuladas=True,
              p_banzo="Pipe100STD", p_montante="Pipe50STD", p_diagonal="Pipe50STD",
              p_planta="Pipe50STD", material="")


def lista(e: dict) -> list[dict]:
    return e.setdefault("trelicas", [])


def nova(m, tipo: str, linhas: list[int], **par) -> dict:
    """Cria a feature (nome Treliça-N / Torre-N), gera as barras e devolve a feature."""
    from nucleo.esboco import esboco_do_modelo
    ts = lista(esboco_do_modelo(m))
    base = "Torre" if tipo == "torre" else "Treliça"
    k = 1
    while any(t["nome"] == f"{base}-{k}" for t in ts):
        k += 1
    t = {**PADRAO, **par, "tipo": tipo, "nome": f"{base}-{k}", "linhas": list(linhas), "barras": []}
    gerar(m, t)
    ts.append(t)
    return t


def segmentos(m, t: dict) -> list:
    """Segmentos (a, b, papel) da feature a partir das linhas atuais do esboço."""
    from nucleo.esboco import esboco_do_modelo
    ls = esboco_do_modelo(m)["linhas"]
    por_id = {ln["id"]: k for k, ln in enumerate(ls)}
    ks = [por_id[i] for i in t["linhas"] if i in por_id]
    if not ks:
        raise ValueError(f"{t['nome']}: as linhas do esboço foram apagadas")
    if t["tipo"] == "torre":
        cantos = TG.contorno_fechado(ls, ks[0])
        if cantos is None:
            raise ValueError("a torre precisa de um contorno FECHADO (ex.: retângulo) — a linha clicada não fecha")
        return TG.torre(cantos, t["altura"], t["painel"], t["padrao"], t["planta"], bool(t["inverter"]))
    segs = []
    for k in ks:
        segs += TG.trelica_linha(ls[k]["a"], ls[k]["b"], int(t["tubos"]), t["b0"], t["h0"], t["b1"], t["h1"],
                                 t["painel"], t["padrao"], t["rot"], t.get("pontas", "ambas"))
    return segs


def remover_barras(m, t: dict):
    """Tira as barras que a feature gerou e os nós que ficaram soltos (sem barra, área, link ou apoio)."""
    from nucleo.modelador import remover_barra, remover_no
    nos = set()
    for f in t.get("barras", []):
        if f in m.barras:
            nos |= {m.barras[f]["i"], m.barras[f]["j"]}
            remover_barra(m, f)
    usados = {b[k] for b in m.barras.values() for k in ("i", "j")} | \
             {n for a in m.areas.values() for n in a["nos"]} | {lk[k] for lk in m.links.values() for k in ("i", "j")}
    for j in nos - usados:
        if j in m.juntas:
            m.restricoes.pop(j, None)
            remover_no(m, j)
    t["barras"] = []


def gerar(m, t: dict) -> list[int]:
    """(Re)gera as barras: um perfil por papel (banzo/pilar, montante/horizontal, diagonal, planta), diagonais e
    montantes rotulados nas pontas se pedido; torre com apoio nos pés se pedido."""
    from nucleo.modelador import APOIOS, definir_apoio, definir_rotulas, importar_linhas, secao_para
    segs = segmentos(m, t)                                    # erro antes de mexer no modelo
    remover_barras(m, t)
    mat = t.get("material") or None
    novas = []
    for papel in TG.PAPEIS:
        ss = [(a, b) for a, b, p in segs if p == papel]
        if not ss:
            continue
        sec = secao_para(m, t[f"p_{papel}"], mat)
        fs = importar_linhas(m, ss, sec, tol=1.0)
        if papel != "banzo" and t.get("rotuladas"):
            for f in fs:
                definir_rotulas(m, f, ("M2I", "M3I"), ("M2J", "M3J"))
        novas += fs
    t["barras"] = [f for f in dict.fromkeys(novas) if f in m.barras]
    if t["tipo"] == "torre" and t.get("apoio", "nenhum") != "nenhum":
        inicio = [np.asarray(a) for a, _, p in segs if p == "banzo"]
        fim = [np.asarray(b) for _, b, p in segs if p == "banzo"]
        pes = [a for a in inicio if not any(np.linalg.norm(a - b) <= 1.0 for b in fim)]   # início de cada pilar
        rest = APOIOS["Engaste" if t["apoio"] == "engaste" else "Rótula (fixo)"]
        for j, c in m.juntas.items():
            if any(np.linalg.norm(c - p) <= 1.0 for p in pes):
                definir_apoio(m, j, rest)
    return t["barras"]


def editar(m, nome: str, **par) -> dict:
    from nucleo.esboco import esboco_do_modelo
    t = next(t for t in lista(esboco_do_modelo(m)) if t["nome"] == nome)
    velho = dict(t)
    t.update(par)
    try:
        gerar(m, t)
    except ValueError:
        t.clear()
        t.update(velho)
        raise
    return t


def apagar(m, nome: str):
    from nucleo.esboco import esboco_do_modelo
    ts = lista(esboco_do_modelo(m))
    t = next(t for t in ts if t["nome"] == nome)
    remover_barras(m, t)
    ts.remove(t)


# ---- .$2k ----------------------------------------------------------------------------------------------------------
_NUM = ("tubos", "b0", "h0", "b1", "h1", "painel", "rot", "altura")
_TXT = ("pontas", "padrao", "planta", "apoio", "p_banzo", "p_montante", "p_diagonal", "p_planta", "material")


def linhas_s2k(e: dict) -> list[dict]:
    out = []
    for t in lista(e):
        d = {"Nome": t["nome"], "Tipo": t["tipo"], "Linhas": ";".join(map(str, t["linhas"])) or "-",
             "Barras": ";".join(map(str, t["barras"])) or "-", "Inverter": "Yes" if t["inverter"] else "No",
             "Rotuladas": "Yes" if t["rotuladas"] else "No"}
        d.update({k.capitalize(): float(t[k]) for k in _NUM})
        d.update({k.capitalize(): str(t[k] or "-") for k in _TXT})
        out.append(d)
    return out


def ler_s2k(linhas: list[dict] | None) -> list[dict]:
    out = []
    for r in linhas or []:
        try:
            t = dict(PADRAO, nome=str(r["Nome"]), tipo=str(r["Tipo"]),
                     linhas=[int(float(x)) for x in str(r["Linhas"]).split(";") if x not in ("", "-")],
                     barras=[int(float(x)) for x in str(r["Barras"]).split(";") if x not in ("", "-")],
                     inverter=str(r.get("Inverter", "No")) == "Yes", rotuladas=str(r.get("Rotuladas", "Yes")) == "Yes")
            for k in _NUM:
                t[k] = float(str(r.get(k.capitalize(), PADRAO[k])).replace(",", "."))
            t["tubos"] = int(t["tubos"])
            for k in _TXT:
                v = str(r.get(k.capitalize(), PADRAO[k]))
                t[k] = "" if v == "-" else v
        except (KeyError, ValueError):
            continue
        out.append(t)
    return out
