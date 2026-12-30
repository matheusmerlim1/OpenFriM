"""Tabelas de resultados com os mesmos nomes e campos do SAP2000 (Display > Show Tables), para conferir o OpenFriM
lado a lado com o SAP e exportar.

Levantamento (09/dez, arquivo "Table and Field Keys.xml" do SAP2000 26.3) das tabelas de resultado de pórtico:
  Joint Displacements · Joint Reactions · Base Reactions · Element Forces - Frames · Element Joint Forces - Frames ·
  Buckling Factors · Steel Design 1 - Summary Data · Steel Design 2 - PMM Details · Steel Design 10 - Deflection Checks
(e as que o OpenFriM ainda não calcula: Modal Periods And Frequencies, Modal Participating Mass Ratios,
Steel Design 3 - Shear Details, 5–9 (sísmicas: chapas de reforço, viga/pilar, contraventamento)).

Unidades: kN, kN·m, mm, rad (as do relatório). Cada tabela = (nome, colunas, linhas: list[list]).
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np

from nucleo.saida_sap import theta_elementos


TIPO_CASO = {"1a": "LinStatic", "2a": "NonStatic", "inel2": "NonStatic", "flamb": "LinBuckling"}


def _caso(rod) -> str:
    return "Combination" if rod.analise != "flamb" else TIPO_CASO["flamb"]


def deslocamentos(proj, rod, passo=-1):
    lin = [[r["Joint"], rod.combo, _caso(rod)] + [r[k] for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
           for r in proj.deslocamentos_juntas(rod, passo)]
    return ("Joint Displacements", ["Joint", "OutputCase", "CaseType", "U1 (mm)", "U2 (mm)", "U3 (mm)",
                                    "R1 (rad)", "R2 (rad)", "R3 (rad)"], lin)


def reacoes(proj, rod, passo=-1):
    lin = [[r["Joint"], rod.combo, _caso(rod)] + [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
           for r in proj.reacoes(rod, passo)]
    return ("Joint Reactions", ["Joint", "OutputCase", "CaseType", "F1 (kN)", "F2 (kN)", "F3 (kN)",
                                "M1 (kN·m)", "M2 (kN·m)", "M3 (kN·m)"], lin)


def reacao_base(proj, rod, passo=-1) -> list[float]:
    """Soma das reações (kN) e momento delas em torno da origem global (kN·m), como o "Base Reactions" do SAP."""
    F, Mo = np.zeros(3), np.zeros(3)
    for r in proj.reacoes(rod, passo):
        f = np.array([r["F1"], r["F2"], r["F3"]])
        p = np.asarray(proj.sap.juntas[r["Joint"]], float) / 1e3         # mm → m
        F += f
        Mo += np.array([r["M1"], r["M2"], r["M3"]]) + np.cross(p, f)
    return list(F) + list(Mo)


def base(proj, rod, passo=-1):
    return ("Base Reactions", ["OutputCase", "CaseType", "GlobalFX (kN)", "GlobalFY (kN)", "GlobalFZ (kN)",
                               "GlobalMX (kN·m)", "GlobalMY (kN·m)", "GlobalMZ (kN·m)", "GlobalX (mm)",
                               "GlobalY (mm)", "GlobalZ (mm)"],
            [[rod.combo, _caso(rod)] + reacao_base(proj, rod, passo) + [0.0, 0.0, 0.0]])


def esforcos(proj, rod, passo=-1):
    lin = [[r["Frame"], r["Station"], rod.combo, _caso(rod)] + [r[k] for k in ("P", "V2", "V3", "T", "M2", "M3")]
           for r in proj.esforcos(rod, passo)]
    return ("Element Forces - Frames", ["Frame", "Station (mm)", "OutputCase", "CaseType", "P (kN)", "V2 (kN)",
                                        "V3 (kN)", "T (kN·m)", "M2 (kN·m)", "M3 (kN·m)"], lin)


def forcas_nas_pontas(proj, rod, passo=-1) -> list[dict]:
    """Forças que os nós aplicam na barra, nas pontas I e J, em eixos locais 1-2-3 (Element Joint Forces)."""
    mapa = proj.mapa(rod.combo)
    res = rod.passos[passo]
    out = []
    for f in sorted(proj.sap.barras):
        b = proj.sap.barras[f]
        info = mapa["barras"].get(f)
        if info is None:                               # r49: modelo em CASCAS — a barra virou cascas (Tabelas dava
            continue                                   # KeyError e não abria)
        ths = theta_elementos(info)
        els = info["elementos"]
        for junta, e, o, th in ((b["i"], els[0], 0, ths[0]), (b["j"], els[-1], 6, ths[-1])):
            c, sn = np.cos(th), np.sin(th)
            F = np.array(res.esforcos[e - 1], float)[o:o + 6]
            if th:                                     # eixos principais do elemento → eixos 2, 3 do SAP2000
                for a, k in ((1, 2), (4, 5)):
                    F[a], F[k] = c * F[a] - sn * F[k], sn * F[a] + c * F[k]
            out.append(dict(Frame=f, Joint=junta, F1=F[0] / 1e3, F2=F[1] / 1e3, F3=F[2] / 1e3,
                            M1=F[3] / 1e6, M2=F[4] / 1e6, M3=F[5] / 1e6))
    return out


def pontas(proj, rod, passo=-1):
    lin = [[r["Frame"], r["Joint"], rod.combo, _caso(rod)] + [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
           for r in forcas_nas_pontas(proj, rod, passo)]
    return ("Element Joint Forces - Frames", ["Frame", "Joint", "OutputCase", "CaseType", "F1 (kN)", "F2 (kN)",
                                              "F3 (kN)", "M1 (kN·m)", "M2 (kN·m)", "M3 (kN·m)"], lin)


def flambagem(rod):
    return ("Buckling Factors", ["OutputCase", "StepType", "StepNum", "ScaleFactor"],
            [[rod.combo, "Mode", k + 1, float(lam)] for k, (lam, _) in enumerate(rod.modos)])


def tipo_projeto(proj, f) -> str:
    """Como o SAP classifica o membro: vertical = Column, horizontal = Beam, inclinado = Brace."""
    b = proj.sap.barras[f]
    d = np.asarray(proj.sap.juntas[b["j"]], float) - np.asarray(proj.sap.juntas[b["i"]], float)
    L = float(np.linalg.norm(d))
    if L == 0:
        return "Beam"
    s = abs(d[2]) / L
    return "Column" if s > 0.999 else "Beam" if s < 0.017 else "Brace"


def _status(r) -> str:
    from nucleo.normas.instavel import STATUS_SAP
    if r.get("erro"):                                   # fa ≥ F'e (ASD 89/API): mensagem do SAP2000 (erros-15)
        return STATUS_SAP
    return "No Messages" if r["razao"] <= 1.0 else "Overstressed"


def aco_resumo(proj, aisc: dict):
    nm = next(iter(aisc.values()), {}).get("norma", "AISC 360-16")
    lin = [[f, r["secao"], tipo_projeto(proj, f), _status(r), r["combo"], r["estacao"],
            "" if r.get("erro") else r["razao"], "PMM", r["eq"]] for f, r in sorted(aisc.items())]
    return (f"Steel Design 1 - Summary Data - {nm}", ["Frame", "DesignSect", "DesignType", "Status", "Combo",
                                                       "Location (mm)", "Ratio", "RatioType", "Equation"], lin)


def _q(a, b):
    return abs(a) / abs(b) if b else 0.0


def aco_pmm(proj, aisc: dict):
    """Demandas, capacidades e parcelas da interação na estação que governou (Steel Design 2 - PMM Details).
    Normas por resistência: P/M em kN e kN·m; ASD 89/API: tensões em MPa."""
    nm = next(iter(aisc.values()), {}).get("norma", "AISC 360-16")
    tensoes = any("fa" in r["detalhes"] for r in aisc.values())
    if tensoes:
        cols = ["Frame", "DesignSect", "Combo", "Location (mm)", "fa (MPa)", "Fa (MPa)", "fbMajor (MPa)",
                "FbMajor (MPa)", "fbMinor (MPa)", "FbMinor (MPa)", "Equation", "TotalRatio", "PRatio",
                "MMajRatio", "MMinRatio"]
    else:
        cols = ["Frame", "DesignSect", "Combo", "Location (mm)", "Pr (kN)", "Pc (kN)", "MrMajor (kN·m)",
                "McMajor (kN·m)", "MrMinor (kN·m)", "McMinor (kN·m)", "Equation", "TotalRatio", "PRatio",
                "MMajRatio", "MMinRatio"]
    lin = []
    for f, r in sorted(aisc.items()):
        d = r["detalhes"]
        if tensoes:
            v = [d.get(k, 0.0) for k in ("fa", "Fa", "fbx", "Fbx", "fby", "Fby")]
            q = (_q(v[0], v[1]), _q(v[2], v[3]), _q(v[4], v[5]))
        elif "Pr" in d:
            v = [d["Pr"] / 1e3, d["Pc"] / 1e3, d["Mrx"] / 1e6, d["Mcx"] / 1e6, d["Mry"] / 1e6, d["Mcy"] / 1e6]
            q = (_q(v[0], v[1]), _q(v[2], v[3]), _q(v[4], v[5]))
        else:
            continue
        lin.append([f, r["secao"], r["combo"], r["estacao"]] + [float(x) for x in v]
                   + [r["eq"], r["razao"]] + list(q))
    return (f"Steel Design 2 - PMM Details - {nm}", cols, lin)


def aco_flechas(proj, rodadas: list, limite: float = 360.0):
    """Maior flecha relativa de cada barra entre as rodadas (Steel Design 10 - Deflection Checks)."""
    from .memoria_mc import flechas
    pior = {}
    for rod in rodadas:
        for f, (dlt, L, x) in flechas(proj, rod).items():
            if f not in pior or abs(dlt) > abs(pior[f][0]):
                pior[f] = (dlt, L, x, rod.combo)
    lin = []
    for f, (dlt, L, x, c) in sorted(pior.items()):
        lim = L / limite
        lin.append([f, proj.sap.barras[f]["secao"], tipo_projeto(proj, f),
                    "No Messages" if abs(dlt) <= lim else "Overstressed", "Total", c, x, abs(dlt), lim,
                    abs(dlt) / lim if lim else 0.0])
    return (f"Steel Design 10 - Deflection Checks (L/{limite:g})",
            ["Frame", "DesignSect", "DesignType", "Status", "DeflectionType", "Combo", "Location (mm)",
             "Deflection (mm)", "Limit (mm)", "Ratio"], lin)


def _junta(tabs):
    """Mesmas tabelas de várias rodadas → uma só (linhas em sequência), como o SAP com vários casos marcados."""
    out = {}
    for nome, cols, lin in tabs:
        if nome in out:
            out[nome][1].extend(lin)
        else:
            out[nome] = (cols, list(lin))
    return [(n, c, l) for n, (c, l) in out.items()]


def _lajes(proj, estat) -> dict | None:
    """Wood–Armer das lajes nas rodadas estáticas (sem laje ou sem rodada: None)."""
    from .concreto import lajes as LJ
    if not estat or not LJ.lista(proj.sap):
        return None
    res: dict = {}
    for an in dict.fromkeys(r.analise for r in estat):
        for nome, r in LJ.verificar(proj, [x.combo for x in estat if x.analise == an], an).items():
            if nome not in res or r["razao"] > res[nome]["razao"]:
                res[nome] = r
    return res


def todas(proj, rodadas: list | None = None, aisc: dict | None = None, limite_flecha: float = 360.0):
    """Todas as tabelas disponíveis para as rodadas (sem lista = todas as do projeto) e a verificação do aço."""
    rodadas = list(proj.rodadas.values()) if rodadas is None else rodadas
    tabs = []
    estat = [r for r in rodadas if r.analise != "flamb" and r.final.desloc is not None]
    for rod in estat:
        tabs += [deslocamentos(proj, rod), reacoes(proj, rod), base(proj, rod), esforcos(proj, rod),
                 pontas(proj, rod)]
    for rod in rodadas:
        if rod.modos:
            tabs.append(flambagem(rod))
    from .concreto.tabelas import separar, todas as tabelas_concreto
    aisc, conc = separar(aisc)
    if aisc:
        tabs += [aco_resumo(proj, aisc), aco_pmm(proj, aisc)]
    tabs += tabelas_concreto(conc, _lajes(proj, estat))  # Concrete Design 1/2 e 3 (lajes) (22/dez)
    if estat:
        tabs.append(aco_flechas(proj, estat, limite_flecha))
    from .cintas import cintas, tabela as tabela_cintas
    if estat and cintas(proj.sap):                    # links-cinta: tração máx. e cinta recomendada (16/dez)
        tabs.append(tabela_cintas(proj, estat))
    if estat and any(b.get("linga") for b in proj.sap.barras.values()):   # lingas: tração e WLL (22/dez)
        from .lingas_res import tabela as tabela_lingas
        tabs.append(tabela_lingas(proj, estat))
    if estat and getattr(proj.sap, "chumbadores", None):     # chumbador especificado por apoio (ACI 318-19, 19/dez)
        from .chumbadores import tabela as tabela_chumb
        tabs.append(tabela_chumb(proj, estat))
    if estat and getattr(proj.sap, "sapatas", None):         # sapatas: verificações (22/dez)
        from .sapatas import tabela as tabela_sapatas
        tabs.append(tabela_sapatas(proj, estat))
    from .tabelas_maxmin import juntar, tabelas as maxmin       # Envelope/ABS/SRSS/Range: Max e Min (erros-38)
    return juntar(_junta(tabs), maxmin(proj, estat) if estat else {})


def _num(v):
    if isinstance(v, (float, np.floating)):
        v = float(v)
        return v if np.isfinite(v) else ("∞" if v > 0 else "-∞" if v < 0 else "")   # Excel não aceita inf/NaN
    if isinstance(v, (np.integer,)):
        return int(v)
    return v


def exportar_excel(tabs, arq: str | Path) -> Path:
    """Uma planilha por tabela (nome cortado em 31 caracteres, como o Excel exige), cabeçalho em negrito."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    arq = Path(arq)
    wb = Workbook()
    wb.remove(wb.active)
    usados = set()
    for nome, cols, lin in tabs:
        limpo = re.sub(r"[\[\]:*?/\\]", "-", nome)     # caracteres que o Excel não aceita no nome da aba
        aba = limpo[:31]
        k = 2
        while aba in usados:                            # (o "~k" cortava o nome original, com "/": ValueError)
            aba = f"{limpo[:28]}~{k}"
            k += 1
        usados.add(aba)
        ws = wb.create_sheet(aba)
        ws.append([f"TABLE:  {nome}"])
        ws.append(cols)
        for c in ws[2]:
            c.font = Font(bold=True)
        ws["A1"].font = Font(bold=True)
        for l in lin:
            ws.append([_num(v) for v in l])
        for i, c in enumerate(cols, 1):
            ws.column_dimensions[ws.cell(2, i).column_letter].width = max(10, len(c) + 2)
    wb.save(arq)
    return arq


def exportar_csv(tab, arq: str | Path) -> Path:
    nome, cols, lin = tab
    arq = Path(arq)
    with open(arq, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow([f"TABLE:  {nome}"])
        w.writerow(cols)
        for l in lin:
            w.writerow([str(_num(v)).replace(".", ",") if isinstance(_num(v), float) else v for v in l])
    return arq
