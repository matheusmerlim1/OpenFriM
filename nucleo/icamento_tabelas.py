"""Tabelas das verificações do pacote de içamento (nucleo/icamento_criterios.py) que não dependem das barras:
olhais (DNV-ST-N001 Anexo P), soldas (AISC 360-16 J2 / AWS D1.1), lingas e manilhas (16.4/16.5) e tração das lingas.
Cada função recebe a lista de olhais montada em icamento_criterios.verificar ({x: linga, nome, linga, g, FSD, ol})
e devolve (colunas, linhas, nota); a última coluna é o UF ("sem dados" = dado não informado; inf = lingas
comprimidas)."""
from __future__ import annotations

import math

from . import icamento as IC
from . import icamento_olhal as OL
from . import icamento_rigging as RG
from . import icamento_soldas as SD

SEM = "sem dados"


def _n(v, casas=2) -> str:
    return f"{float(v):.{casas}f}".replace(".", ",")


def _kn(v):
    return v / 1e3


def olhais(dados: list, daf: float, skl: float) -> tuple:
    cols = ["Olhal", "Linga", "FSD (kN)", "Fd (kN)", "Fdl (kN)", "δ", "Contato", "Arrancamento", "Reforço",
            "Base H1-1", "Base cortante", "Geometria", "UF"]
    lin, folgas = [], []
    for d in dados:
        o = d["ol"]
        if o is None:
            lin.append([d["nome"], d["linga"], _kn(d["FSD"])] + ["–"] * 8 + [SEM, SEM])
            continue
        c, b = o["cargas"], o["base"]
        geo = max((u for _, u in o["requisitos"]), default=0.0)
        lin.append([d["nome"], d["linga"], _kn(d["FSD"]), _kn(c["Fd"]), _kn(c["Fdl"]), c["delta"],
                    o["mancal"]["uf"], o["arrancamento"]["uf"], o["reforco"]["uf"] if o["reforco"] else "–",
                    b["h1"], b["uf_v"], geo, o["uf"]])
        folgas.append(f"{d['nome']}: {o['folga']}")
    nota = (f"FSD = força estática da linga × DAF {_n(daf, 2)} × SKL {_n(skl, 2)}; Fd = FSD·cos ν·γc·γf e Fdl = "
            f"FSD·máx(sen ν; {_n(OL.LATERAL_MIN, 2)})·γc·γf, γc = {_n(OL.GAMA_C, 2)}, γf = {_n(IC.GAMA_F, 2)} "
            "(P.2.6, 16.9.3.1). "
            f"Contato P.2.7, arrancamento P.2.8 e reforço P.2.9 comparados a σy/γm (γm = {_n(OL.GAMA_M, 2)}); base "
            "na seção Lb × tpl pela AISC 360-16 H1-1 (D2, F11) e J4.2(a); geometria: raio externo ≥ Ø do furo, "
            "espessura ≥ 75 % da largura interna da manilha, reforço ≤ chapa principal (P.2.4.2, 16.9.5).")
    if folgas:
        nota += " " + "; ".join(folgas) + "."
    return cols, lin, nota


def soldas(dados: list, daf: float, skl: float) -> tuple:
    cols = ["Olhal", "Solda", "Perna (mm)", "Mín. AWS (mm)", "f (N/mm)", "φRn (N/mm)", "UF resistência",
            "UF dimensão", "UF"]
    lin = []
    for d in dados:
        o = d["ol"]
        if o is None:
            lin.append([d["nome"], SEM, "–", "–", "–", "–", "–", "–", SEM])
            continue
        sb = SD.solda_base(o["base"], d["g"])
        lin.append([d["nome"], "base — " + sb["tipo"], sb["perna"] or "–", sb["min"] or "–",
                    sb["f"] if sb["f"] is not None else "–", sb["cap"] if sb["cap"] is not None else "–",
                    sb["uf"], sb["uf_min"], max(sb["uf"], sb["uf_min"])])
        sr = SD.solda_reforco(o["cargas"]["Fd"], o["cargas"]["delta"], d["g"])
        if sr:
            lin.append([d["nome"], "chapa de reforço — filete", sr["perna"], sr["min"], sr["f"], sr["cap"],
                        sr["uf"], sr["uf_min"], max(sr["uf"], sr["uf_min"])])
    nota = ("Filete: φ = 0,75, Fnw = 0,60·FEXX na garganta (perna/√2), sem kds (AISC 360-16 J2.4, Tab. J2.5); "
            "base com propriedades de linha (2 filetes de comprimento Lb); reforço com 1,2·Fd·tch/t·δ no perímetro "
            "π·Dch (premissas de DNV-ST-N001 P.2.9.2). Penetração total: resistência do metal-base (Tab. J2.5) = "
            "UF da base. Dimensão: filete mínimo da AWS D1.1:2020 Tab. 7.7 e máximo em borda da AISC J2.2b.")
    return cols, lin, nota


def lingas(dados: list, daf: float, skl: float) -> tuple:
    cols = ["Linga", "Olhal", "Ângulo (°)", "F estática (kN)", "FSD (kN)", "γb", "γsf", "MBL exigida (kN)",
            "MBL (kN)", "UF linga", "WLL (t)", "UF manilha est.", "UF manilha din.", "UF"]
    lin = []
    for d in dados:
        x, g = d["x"], d["g"]
        if g is None:
            lin.append([d["linga"], d["nome"], x["angulo"], _kn(x["F"]), _kn(d["FSD"])] + ["–"] * 8 + [SEM])
            continue
        r = RG.verificar(x["F"], daf, skl, x["angulo"], g)
        ufs = [r["uf_linga"], r["uf_manilha_est"], r["uf_manilha_din"]]
        lin.append([d["linga"], d["nome"], x["angulo"], _kn(r["F"]), _kn(r["FSD"]), r["gama_b"], r["gama_sf"],
                    _kn(r["mbl_req"]), _kn(r["mbl"]) if r["mbl"] else SEM,
                    r["uf_linga"] if r["uf_linga"] is not None else SEM,
                    float(g.get("manilha_wll") or 0) or SEM,
                    *(u if u is not None else SEM for u in ufs[1:]), _uf_max(ufs)])
    nota = (f"FSD = força estática × DAF {_n(daf, 2)} × SKL {_n(skl, 2)} (16.3.4.1). Linga: FSD ≤ MBL/γsf "
            "(16.4.2.1), γsf = máx(1,30·1,30·γr·γw·γm; 2,3·γr·γw), γr = máx(γs; γb), γb = 1/(1 − 0,5/√(D/d)) "
            "(16.4.3 a 16.4.10). "
            "Manilha: força sem DAF < WLL (16.5.2.5); força com DAF ≤ menor de WLL·DAF e MBL/3 (16.5.2.6).")
    return cols, lin, nota


def _uf_max(ufs) -> float | str:
    """Maior UF entre os informados; nenhum informado = "sem dados" (a linha fica marcada como sem dados)."""
    v = [float(u) for u in ufs if u is not None]
    return max(v) if v else SEM


def tracao(dados: list, daf: float, skl: float) -> tuple:
    cols = ["Linga", "Olhal", "F estática (kN)", "Situação", "UF"]
    lin = [[d["linga"], d["nome"], _kn(d["x"]["F"]), "tracionada" if d["x"]["F"] > 0 else "FROUXA (comprimiria)",
            0.0 if d["x"]["F"] > 0 else math.inf] for d in dados]
    nota = ("Todas as lingas têm de ficar tracionadas na combinação ICAM_ESTATICO (os fatores multiplicam todas as "
            "forças igualmente, sem mudar o sinal). UF = 0 tracionada; ∞ comprimida.")
    return cols, lin, nota
