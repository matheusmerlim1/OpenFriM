"""Memória de cálculo do andaime (pedido de 15/dez: "ao realizar projetos de andaime, ele deve gerar um relatório
igual à memória de andaime em SMath — onde é analisado o pior caso e no final mostraria as análises do programa").

Aqui só os NÚMEROS (puro, testado): dimensões do conjunto de tubos, tubo e material, cargas, o pior caso de cada
tipo de tubo (montantes, longarinas, travessas, diagonais — pela razão da verificação AISC do programa), as
abraçadeiras mais solicitadas (EN 12811-1, nucleo.abracadeiras), o pior tubo de cada grupo pela equação (9) da
EN 12811-1 (seção, nucleo.tubos_en12811 — a flambagem fica com a AISC E3), a maior reação nos pés e o quadro-resumo
(Solicitante / Admissível / FU / Situação). O SMath Studio (.sm) sai em nucleo.memoria_andaime_sm."""
from __future__ import annotations

import math

import numpy as np

from nucleo import abracadeiras as AB
from nucleo import projeto_rodadas as PR
from nucleo import trelica3d as T3

GRUPOS = {"montante": "Montantes (colunas)", "banzo": "Montantes (colunas)", "longarina": "Longarinas",
          "travessa": "Travessas", "diagonal": "Diagonais", "planta": "Diagonais de planta"}
OMEGA_C = OMEGA_B = OMEGA_T = 1.67                     # AISC 360 ASD: E1, F1, D2 (escoamento)


def papeis(m) -> dict:
    """{barra: papel} — das features (segmentos com papel) e dos tubos soltos (direção)."""
    from nucleo.esboco import esboco_do_modelo
    out, usadas = {}, set()
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
        try:
            tubos = AB._tubos(m, t)
        except ValueError:
            continue
        fs = [f for f in t.get("barras", []) if f in m.barras]
        for f, k in zip(fs, AB._tubos_das_barras(m, fs, tubos)):
            if k is not None:
                out[f] = tubos[k][2]
    for (_, _, papel), g in AB._tubos_soltos(m, usadas):
        for f in g:
            out[f] = papel
    return out


def dimensoes(m, barras) -> dict:
    """Caixa dos tubos (mm): comprimento C (maior lado em planta), largura L e altura H."""
    pts = np.array([m.juntas[m.barras[f][k]] for f in barras for k in ("i", "j")], float)
    if not len(pts):
        return {}
    d = pts.max(axis=0) - pts.min(axis=0)
    return {"C": float(max(d[0], d[1])), "L": float(min(d[0], d[1])), "H": float(d[2]),
            "z0": float(pts[:, 2].min())}


def _secao(m, nome: str) -> dict:
    s = m.secoes[nome]
    mat = m.materiais.get(s.get("Material"), {})
    A, I = float(s["Area"]), float(s["I33"])
    return {"nome": nome, "D": float(s.get("t3", 0)), "t": float(s.get("tw", 0)), "A": A, "I": I,
            "r": math.sqrt(I / A), "Z": float(s.get("Z33", 0) or s.get("S33", 0)), "S": float(s.get("S33", 0)),
            "E": float(mat.get("E", 200000.0)), "Fy": float(mat.get("Fy", 250.0)), "material": s.get("Material", "")}


def conta_barra(m, f: int, r: dict) -> dict:
    """Números da verificação do pior tubo de um grupo — refeitos como na memória (K = 1, L = comprimento destravado:
    o maior de Lx e Ly da verificação, membro entre nós travados como no SAP2000; L_barra = entre nós): λ, Fe, Fcr
    (E3), Pa = Fcr·A/Ωc ou Fy·A/Ωt, Ma = Mn/Ωb (Mn do programa, F8) e a interação H1-1."""
    sec = _secao(m, m.barras[f]["secao"])
    det = r.get("detalhes") or {}
    Pr = float(det.get("Pr", 0.0)) / 1e3                                # kN (+ tração)
    Mr = math.hypot(float(det.get("Mrx", 0.0)), float(det.get("Mry", 0.0))) / 1e6   # kN·m
    Mc = float(det.get("Mcx", 0.0) or 0.0) / 1e6                        # kN·m (= Mn/Ωb)
    L = max(float(r.get("Lx", r["L"])), float(r.get("Ly", r["L"])))
    lam = L / sec["r"]
    Fe = math.pi ** 2 * sec["E"] / lam ** 2
    Fcr = (0.658 ** (sec["Fy"] / Fe)) * sec["Fy"] if sec["Fy"] / Fe <= 2.25 else 0.877 * Fe
    comp = Pr < 0
    Pa = (Fcr if comp else sec["Fy"]) * sec["A"] / (OMEGA_C if comp else OMEGA_T) / 1e3   # kN
    pr = abs(Pr) / Pa if Pa else 0.0
    mr = Mr / Mc if Mc else 0.0
    fu = pr + 8 / 9 * mr if pr >= 0.2 else pr / 2 + mr
    return {"barra": f, "secao": sec, "L": L, "L_barra": float(r["L"]), "K": 1.0, "lam": lam, "Fe": Fe, "Fcr": Fcr,
            "compressao": comp,
            "Pr": abs(Pr), "Pa": Pa, "Mr": Mr, "Ma": Mc, "fu": fu, "eq_h1": "H1-1a" if pr >= 0.2 else "H1-1b",
            "razao": float(r["razao"]), "eq": r.get("eq", ""), "combo": r.get("combo", ""), "norma": r.get("norma", ""),
            "metodo": r.get("metodo", "")}


def piores_por_grupo(m, aisc: dict) -> list[tuple[str, dict]]:
    """[(grupo, conta_barra do tubo de maior razão)] na ordem de GRUPOS."""
    pap = papeis(m)
    por: dict = {}
    for f, r in aisc.items():
        g = GRUPOS.get(pap.get(f, ""), "Outras barras")
        if g not in por or r["razao"] > aisc[por[g]]["razao"]:
            por[g] = f
    ordem = list(dict.fromkeys(GRUPOS.values())) + ["Outras barras"]
    return [(g, conta_barra(m, por[g], aisc[por[g]])) for g in ordem if g in por]


def maior_reacao(proj, combos: list[str], analise: str = "1a") -> dict | None:
    """A maior compressão vertical num pé (kN) entre as combinações rodadas."""
    best = None
    for c in combos:
        rod = proj.rodadas.get((c, analise))
        if rod is None:
            continue
        for d in proj.reacoes(rod):
            if best is None or d["F3"] > best["F3"]:
                best = {"Joint": d["Joint"], "F3": float(d["F3"]), "H": float(math.hypot(d["F1"], d["F2"])), "combo": c}
    return best


def cargas(m) -> list[dict]:
    """Padrões de carga: peso próprio (multiplicador) e soma das cargas nodais e distribuídas verticais (kN)."""
    out = []
    for nome, p in m.padroes.items():
        Fz = sum(float(c[1][2]) if isinstance(c, (list, tuple)) and len(c) > 1 and len(c[1]) > 2 else 0.0
                 for c in getattr(p, "nos", []) or []) / 1e3
        out.append({"nome": nome, "peso_proprio": float(getattr(p, "peso_proprio", 0) or 0), "Fz_nos": Fz,
                    "barras": len(getattr(p, "barras", []) or []), "nos": len(getattr(p, "nos", []) or [])})
    return out


def peso_tubos(m, barras) -> float:
    """Peso próprio dos tubos (kN)."""
    tot = 0.0
    for f in barras:
        b = m.barras[f]
        s = m.secoes[b["secao"]]
        g = float(m.materiais.get(s.get("Material"), {}).get("gama", 7.69729e-5))       # N/mm³
        L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
        tot += float(s["Area"]) * L * g
    return tot / 1e3


def _situacao(fu: float) -> str:
    return "OK" if fu <= 1.0 + 1e-9 else "NÃO ATENDE"


def quadro(piores: list, abrac: dict | None) -> list[dict]:
    """Linhas do quadro-resumo: Verificação, Solicitante, Admissível, FU, Situação."""
    lin = []
    for g, c in piores:
        tipo = "compressão e flambagem" if c["compressao"] else "tração"
        lin.append({"verificacao": f"{g} — {tipo} (barra {c['barra']})", "solicitante": f"{c['Pr']:.2f} kN",
                    "admissivel": f"{c['Pa']:.2f} kN", "fu": c["Pr"] / c["Pa"] if c["Pa"] else 0.0})
        if c["Mr"] > 1e-4:
            lin.append({"verificacao": f"{g} — força e flexão, {c['eq_h1']} (barra {c['barra']})",
                        "solicitante": f"{c['Pr']:.2f} kN; {c['Mr']:.3f} kN·m",
                        "admissivel": f"{c['Pa']:.2f} kN; {c['Ma']:.3f} kN·m", "fu": c["razao"]})
    for x in piores_tubos_en(abrac):
        lin.append({"verificacao": f"{GRUPOS.get(x['papel'], x['papel'])} — seção, EN 12811-1 equação (9) (barra "
                                   f"{x['barra']})", "solicitante": f"{abs(x['N']) / 1e3:.2f} kN; {x['M'] / 1e6:.3f} kN·m",
                    "admissivel": f"Mpl,N,d = {x['MplN_d'] / 1e6:.3f} kN·m", "fu": x["razao"]})
    for x in piores_abracadeiras(abrac):
        ed = x["Ed"]
        mom = x["governa"] in ("MB", "MT")           # só a abraçadeira rígida (fora do padrão) tem momento
        nome = f"Abraçadeira {AB.TIPOS[x['tipo']].split(' (')[0].lower()} ({x['tipo']}) — nó {x['no']}"
        lin.append({"verificacao": f"{nome} ({x['governa']})" + ("" if mom or not x.get("giro", True) else
                                                                 " — escorregamento (abraçadeira que gira)"),
                    "solicitante": f"{ed[x['governa']]:.3f} kN·m" if mom else f"{max(ed['Fs1'], ed['Fs2']):.2f} kN",
                    "admissivel": f"{x['Rd'][x['governa']]:.3f} kN·m" if mom else f"{x['Rd']['Fs']:.2f} kN",
                    "fu": x["razao"]})
    for d in lin:
        d["situacao"] = _situacao(d["fu"])
    return lin


def piores_tubos_en(abrac: dict | None) -> list[dict]:
    """O tubo de maior razão pela equação (9) da EN 12811-1 em cada grupo (montantes, longarinas…), na ordem de
    GRUPOS — vem de abracadeiras.verificar (chave 'tubos_en', nucleo.tubos_en12811)."""
    te = (abrac or {}).get("tubos_en") or {}
    por: dict = {}
    for x in te.get("tubos", []):
        g = GRUPOS.get(x["papel"], "Outras barras")
        if g not in por or x["razao"] > por[g]["razao"]:
            por[g] = x
    ordem = list(dict.fromkeys(GRUPOS.values())) + ["Outras barras"]
    return [por[g] for g in ordem if g in por]


def piores_abracadeiras(abrac: dict | None) -> list[dict]:
    """A ortogonal (RA), a giratória (SW), a paralela (PA, tubos coligados) e a PA do feixe em ação conjunta (PA_F)
    de maior razão."""
    if not abrac:
        return []
    out = []
    for t in ("RA", "SW", "PA", "PA_F"):
        lst = [x for x in abrac["abracadeiras"] if x["tipo"] == t]
        if lst:
            out.append(max(lst, key=lambda x: x["razao"]))
    return out


def dados(proj, aisc: dict, abrac: dict | None = None, analise: str = "1a") -> dict:
    """Tudo o que a memória mostra."""
    m = proj.sap
    pap = papeis(m)
    barras = list(pap) or list(m.barras)
    piores = piores_por_grupo(m, aisc) if aisc else []
    q = quadro(piores, abrac)
    combos = list(dict.fromkeys(c for (c, a), _ in PR.em_ordem(proj) if a == analise))
    secs = sorted({m.barras[f]["secao"] for f in barras})
    mont = [f for f in barras if pap.get(f) in ("montante", "banzo")]     # dimensões pelos montantes (afastados: +1 Ø)
    return {"dim": dimensoes(m, mont or barras), "secoes": [_secao(m, s) for s in secs], "n_tubos": len(barras),
            "peso": peso_tubos(m, barras), "cargas": cargas(m), "combos": combos,
            "combinacoes": {c: m.combos[c] for c in combos if c in m.combos}, "piores": piores,
            "abracadeiras": piores_abracadeiras(abrac), "abrac": abrac, "tubos_en": piores_tubos_en(abrac), "reacao": maior_reacao(proj, combos, analise),
            "quadro": q, "fu_max": max((d["fu"] for d in q), default=0.0),
            "atende": all(d["situacao"] == "OK" for d in q)}
