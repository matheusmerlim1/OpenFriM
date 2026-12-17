"""Tubos do andaime pela EN 12811-1:2003 (com a errata do CEN; UNE-EN 12811-1:2005), 10.3.3.2 equação (9) —
verificação ADICIONAL de seção, ao lado da AISC 360 (a flambagem continua pela E3, como na memória em SMath).

Barras: as dos tubos das features Andaime/Contraventamento e os tubos soltos (seção Pipe fora de feature), como as
abraçadeiras (nucleo.abracadeiras); cabo e cinta (AB.eh_tubo) não são tubos; a barra curta de abraçadeira
(ligar_tubos) não entra. Esforços de cálculo =
γF × esforços das combinações CARACTERÍSTICAS (γF = 1,5, 10.3.2.1), em cada estação; feixe de n tubos: ÷ n (cada
tubo flete sozinho); feixe em ação conjunta (nucleo.feixe_conjunto): o tubo mais solicitado do conjunto
(N/n + A0·M·d/I, M·I0/I). Resistências Rd = Rk/γM (γM = 1,1, 10.3.2.2) — nucleo.normas.en12811."""
from __future__ import annotations

import math

from nucleo import abracadeiras as AB
from nucleo import feixe_conjunto as FC
from nucleo.normas import en12811 as EN


def barras_tubo(m) -> dict:
    """{barra: papel} dos tubos verificados (seção Pipe)."""
    from nucleo import trelica3d as T3
    from nucleo.esboco import esboco_do_modelo
    out, usadas = {}, set()
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
        if t["tipo"] not in AB.FEATURES:
            continue
        tub = AB._tubos(m, t)
        fs = [f for f in t.get("barras", []) if AB.eh_tubo(m, f) and _pipe(m, f)]
        for f, k in zip(fs, AB._tubos_das_barras(m, fs, tub)):
            if k is not None:
                out[f] = tub[k][2]
    for (_, _, papel), g in AB._tubos_soltos(m, usadas):
        for f in g:
            out[f] = papel
    return out


def _pipe(m, f: int) -> bool:
    return str(m.secoes.get(m.barras[f]["secao"], {}).get("Shape", "")) == "Pipe"


def dados_secao(m, f: int) -> dict:
    """Ø D, parede t (mm), fy (MPa) do material da seção e n tubos do feixe."""
    s = m.secoes[m.barras[f]["secao"]]
    mat = m.materiais.get(s.get("Material"), {})
    return {"D": float(s.get("t3", 0)), "t": float(s.get("tw", 0)), "fy": float(mat.get("Fy", 235.0) or 235.0),
            "n": max(1, int(s.get("Tubos", 1) or 1)), "secao": m.barras[f]["secao"],
            "conjunto": s if FC.eh_conjunto(s) else None}


def avaliar_linha(r: dict, sec: dict, gama_f: float = EN.GAMA_F_ELU, gama_m: float = EN.GAMA_M_ELU) -> dict:
    """Uma estação da tabela de esforços (kN, kN·m) → equação (9) com Ed = γF·E por tubo."""
    n = sec["n"]
    if sec.get("conjunto"):                       # feixe em ação conjunta: o tubo mais solicitado do conjunto
        N, M, V = (gama_f * x for x in FC.por_tubo(sec["conjunto"], float(r["P"]) * 1e3, float(r["M2"]) * 1e6,
                                                     float(r["M3"]) * 1e6, float(r["V2"]) * 1e3, float(r["V3"]) * 1e3))
        return EN.verificar_secao(N, M, V, sec["D"], sec["t"], sec["fy"], gama_m)
    N = gama_f * float(r["P"]) * 1e3 / n
    M = gama_f * math.hypot(float(r["M2"]), float(r["M3"])) * 1e6 / n
    V = gama_f * math.hypot(float(r["V2"]), float(r["V3"])) * 1e3 / n
    return EN.verificar_secao(N, M, V, sec["D"], sec["t"], sec["fy"], gama_m)


def acumular(pior: dict, m, linhas: list[dict], combo: str, barras: dict, gama_f: float = EN.GAMA_F_ELU,
             gama_m: float = EN.GAMA_M_ELU) -> None:
    """Guarda em pior[barra] a estação/combinação de maior razão."""
    secs: dict = {}
    for r in linhas:
        f = r["Frame"]
        if f not in barras:
            continue
        sec = secs.get(f) or secs.setdefault(f, dados_secao(m, f))
        if sec["D"] <= 0 or sec["t"] <= 0:
            continue
        v = avaliar_linha(r, sec, gama_f, gama_m)
        if f not in pior or v["razao"] > pior[f]["razao"]:
            pior[f] = {**v, "barra": f, "papel": barras[f], "combo": combo, "estacao": float(r["Station"]),
                       "secao": sec["secao"], "D": sec["D"], "t": sec["t"], "fy": sec["fy"], "tubos": sec["n"]}


def verificar(proj, combos: list[str] | None = None, gama_f: float = EN.GAMA_F_ELU, gama_m: float = EN.GAMA_M_ELU,
              motor: str = "interno", analise: str = "1a") -> dict:
    """{'tubos': [ {barra, papel, combo, estacao, razao, governa, r9, rv, N, M, V, Npl_d, Mpl_d, MplN_d, Vpl_d, …} ],
    'gama_f', 'gama_m', 'combos', 'norma'} — a pior estação/combinação de cada barra de tubo."""
    m = proj.sap
    barras = barras_tubo(m)
    if not barras:
        raise ValueError("nenhum tubo de andaime (Andaime, Contraventamento ou seção Pipe)")
    combos = list(combos or proj.combos)
    pior: dict = {}
    from nucleo.projeto_rodadas import rodar_faltantes
    rodar_faltantes(proj, combos, analise, motor)   # todas de uma vez (lote/paralelo), não uma a uma
    for c in combos:
        rod = proj.rodadas.get((c, analise)) or proj.rodar(c, analise, motor)
        acumular(pior, m, proj.esforcos(rod), c, barras, gama_f, gama_m)
    return resultado(pior, combos, gama_f, gama_m)


def resultado(pior: dict, combos: list[str], gama_f: float, gama_m: float) -> dict:
    return {"tubos": [pior[f] for f in sorted(pior)], "gama_f": gama_f, "gama_m": gama_m, "combos": list(combos),
            "norma": EN.NOME}


def mais_carregado(res: dict | None) -> dict | None:
    lst = (res or {}).get("tubos") or []
    return max(lst, key=lambda x: x["razao"]) if lst else None


def texto_tubo(x: dict) -> str:
    return (f"barra {x['barra']} ({x['papel']}, {x['secao']}), {x['combo']}: N = {x['N'] / 1e3:.2f} kN, M = "
            f"{x['M'] / 1e6:.3f} kN·m (cálculo, ×γF); Mpl,N,d = {x['MplN_d'] / 1e6:.3f} kN·m; razão {x['razao']:.3f} "
            f"({x['governa']})" + (f" — {x['aviso']}" if x["aviso"] else ""))


def resumo(res: dict) -> str:
    lst = res["tubos"]
    p = mais_carregado(res)
    acima = sum(x["razao"] > 1 for x in lst)
    return (f"Tubos ({res['norma']} 10.3.3.2, equação (9) — seção; flambagem pela AISC E3; γF = {res['gama_f']:g}, "
            f"γM = {res['gama_m']:g}): {len(lst)} barra(s); maior razão {p['razao']:.3f} na barra {p['barra']} "
            f"({p['papel']}, {p['combo']}); {acima} acima de 1,0")


def tabela(res: dict, rotulo=str) -> tuple:
    """(nome, colunas, linhas) para Tabelas e relatório."""
    cols = ["Frame", "Tubo", "Seção", "Combo", "Station (mm)", "N (kN)", "M (kN·m)", "V (kN)", "Npl,d (kN)",
            "Mpl,d (kN·m)", "Mpl,N,d (kN·m)", "Vpl,d (kN)", "Razão", "Governa", "Aviso"]
    lin = [[rotulo(x["barra"]), x["papel"], x["secao"], x["combo"], x["estacao"], x["N"] / 1e3, x["M"] / 1e6,
            x["V"] / 1e3, x["Npl_d"] / 1e3, x["Mpl_d"] / 1e6, x["MplN_d"] / 1e6, x["Vpl_d"] / 1e3, x["razao"],
            x["governa"], x["aviso"] or "-"] for x in sorted(res["tubos"], key=lambda x: -x["razao"])]
    return (f"Tubes - {res['norma']} eq. (9) (design values Ed = γF·E)", cols, lin)


def piores_por_papel(res: dict | None) -> list[dict]:
    """O tubo de maior razão de cada papel (montante, longarina, travessa, diagonal…)."""
    por: dict = {}
    for x in (res or {}).get("tubos") or []:
        if x["papel"] not in por or x["razao"] > por[x["papel"]]["razao"]:
            por[x["papel"]] = x
    return list(por.values())
