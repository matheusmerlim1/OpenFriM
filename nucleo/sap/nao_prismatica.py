"""Seção NÃO PRISMÁTICA do SAP2000 (Shape = Nonprismatic; FRAME SECTION PROPERTIES 05 - NONPRISMATIC), erros-37.

Antes um .$2k de terceiros com barra cônica abria só com o aviso "sem verificação de norma" e a análise caía
(KeyError 'Area' na montagem). Agora:
- leitura (ler): a seção ganha "np" = trechos [{ini, fim, tipo "Variable"|"Absolute", comp, ei33, ei22}] e as
  propriedades da seção do início do 1º trecho (desenho, materiais; Area = média ao longo da barra, para o peso
  próprio); o Shape continua "Nonprismatic" (sem verificação de norma, como avisado);
- análise (props_trecho): cada elemento da malha [x0, x1] da barra recebe as propriedades equivalentes do trecho —
  média HARMÔNICA (flexibilidade) por Gauss de A, AS2, AS3 e J (variação linear, como o SAP2000) e de I33/I22 com
  I^(1/n) linear (EI33Var/EI22Var: Linear n = 1, Parabolic n = 2, Cubic n = 3);
- gravação (linhas_s2k): a linha da 01 só com nome e Shape, a 05 e a atribuição com SectionType=Nonprismatic.
Medido: bateria_sap_erros37 "conica" (W200X35.9 → W200X26.6 em 4 m, EI33 parabólico)."""
from __future__ import annotations

import numpy as np

TABELA = "FRAME SECTION PROPERTIES 05 - NONPRISMATIC"
N_EI = {"Linear": 1, "Parabolic": 2, "Cubic": 3}
LINEARES = ("Area", "AS2", "AS3", "TorsConst")
GAUSS = np.polynomial.legendre.leggauss(4)
MOD = {"Area": "AMod", "AS2": "A2Mod", "AS3": "A3Mod", "TorsConst": "JMod", "I33": "I3Mod", "I22": "I2Mod"}
MODS_PESO = ("AMod", "A2Mod", "A3Mod", "JMod", "I2Mod", "I3Mod", "MMod", "WMod")


def _v(s: dict, c: str) -> float:
    """Propriedade da seção com o modificador DA SEÇÃO (o SAP2000 interpola as seções como definidas)."""
    return float(s.get(c) or 0.0) * float(s.get(MOD.get(c, "_"), 1.0) or 1.0)


def ler(T: dict, secoes: dict, aviso) -> None:
    """Completa as seções Nonprismatic de `secoes` com a tabela 05 (sem ela, ou com seção que falta: aviso e a do
    início, prismática)."""
    trechos: dict = {}
    for r in T.get(TABELA, []) or []:
        trechos.setdefault(str(r["SectionName"]), []).append(
            (float(r.get("SegmentNum", 0) or 0), {"ini": str(r["StartSect"]), "fim": str(r["EndSect"]),
                                                  "tipo": str(r.get("LengthType", "Variable")),
                                                  "comp": float(r.get("VarLength", r.get("AbsLength", 1.0)) or 0.0),
                                                  "ei33": str(r.get("EI33Var", "Linear")),
                                                  "ei22": str(r.get("EI22Var", "Linear"))}))
    for nm, s in list(secoes.items()):
        if str(s.get("Shape")) != "Nonprismatic" or "Area" in s:
            continue
        tr = [t for _, t in sorted(trechos.get(nm, []), key=lambda x: x[0])]
        if not tr or any(t["ini"] not in secoes or t["fim"] not in secoes or "Area" not in secoes[t["ini"]]
                         or "Area" not in secoes[t["fim"]] for t in tr):
            ini = next((t["ini"] for t in tr if "Area" in secoes.get(t["ini"], {})), None)
            if ini:
                aviso(f"seção não prismática {nm} sem os trechos (tabela 05) ou com seção que falta: lida como a "
                      f"seção {ini}, prismática")
                secoes[nm] = dict(secoes[ini], SectionName=nm)
            else:
                aviso(f"seção não prismática {nm} sem os trechos (tabela 05): sem propriedades")
            continue
        base = dict(secoes[tr[0]["ini"]])
        pesos = np.array([t["comp"] for t in tr], float)
        pesos = pesos / pesos.sum() if pesos.sum() > 0 else np.full(len(tr), 1.0 / len(tr))
        base["Area"] = float(sum(w * 0.5 * (_v(secoes[t["ini"]], "Area") + _v(secoes[t["fim"]], "Area"))
                                 for w, t in zip(pesos, tr)))
        base.update({k: 1.0 for k in MODS_PESO if k in base})
        base.update(SectionName=nm, Shape="Nonprismatic", np=tr)
        for k in ("FromFile", "SectInFile", "FileName", "Perfil"):
            base.pop(k, None)
        secoes[nm] = base


def _limites(tr: list, L: float) -> list[tuple[float, float]]:
    """[(início, fim)] de cada trecho ao longo da barra de comprimento L (absolutos primeiro, o resto em proporção)."""
    absol = sum(t["comp"] for t in tr if t["tipo"] == "Absolute")
    var = sum(t["comp"] for t in tr if t["tipo"] != "Absolute")
    resto = max(L - absol, 0.0)
    out, x = [], 0.0
    for t in tr:
        c = t["comp"] if t["tipo"] == "Absolute" else (resto * t["comp"] / var if var > 0 else 0.0)
        out.append((x, min(x + c, L)))
        x += c
    return out


def _no_ponto(secoes: dict, tr: list, lim: list, x: float) -> dict:
    """Propriedades no ponto x (mm) da barra."""
    k = next((i for i, (a, b) in enumerate(lim) if x <= b + 1e-9), len(tr) - 1)
    a, b = lim[k]
    r = (x - a) / (b - a) if b > a else 0.0
    s0, s1 = secoes[tr[k]["ini"]], secoes[tr[k]["fim"]]
    out = {c: (1 - r) * _v(s0, c) + r * _v(s1, c) for c in LINEARES}
    for c, var in (("I33", tr[k]["ei33"]), ("I22", tr[k]["ei22"])):
        n = N_EI.get(var, 1)
        out[c] = ((1 - r) * _v(s0, c) ** (1 / n) + r * _v(s1, c) ** (1 / n)) ** n
    for c in ("Z33", "Z22", "t3", "tf"):
        out[c] = (1 - r) * float(s0.get(c) or 0.0) + r * float(s1.get(c) or 0.0)
    return out


def props_trecho(secoes: dict, s: dict, L: float, x0: float, x1: float) -> dict:
    """A seção `s` (não prismática) com as propriedades equivalentes do elemento [x0, x1] de uma barra de
    comprimento L: média harmônica (rigidez) por Gauss de 4 pontos; Z, t3, tf no meio."""
    tr = s["np"]
    lim = _limites(tr, L)
    xs = 0.5 * (x0 + x1) + 0.5 * (x1 - x0) * GAUSS[0]
    pts = [_no_ponto(secoes, tr, lim, float(x)) for x in xs]
    out = dict(s)
    for c in LINEARES + ("I33", "I22"):
        v = np.array([p[c] for p in pts], float)
        out[c] = float(1.0 / (GAUSS[1] @ (1.0 / v) / 2.0)) if np.all(v > 0) else float(GAUSS[1] @ v / 2.0)
    meio = _no_ponto(secoes, tr, lim, 0.5 * (x0 + x1))
    out.update({c: meio[c] for c in ("Z33", "Z22", "t3", "tf")})
    out.pop("np", None)
    return out


def linhas_s2k(m) -> tuple[list[dict], set]:
    """(linhas da tabela 05, nomes das seções não prismáticas) do modelo, para o exportador."""
    linhas, nomes = [], set()
    for nm, s in m.secoes.items():
        if not s.get("np"):
            continue
        nomes.add(nm)
        for k, t in enumerate(s["np"], start=1):
            linhas.append({"SectionName": nm, "NumSegments": len(s["np"]), "SegmentNum": k, "StartSect": t["ini"],
                           "EndSect": t["fim"], "LengthType": t["tipo"],
                           ("AbsLength" if t["tipo"] == "Absolute" else "VarLength"): t["comp"],
                           "EI33Var": t["ei33"], "EI22Var": t["ei22"]})
    return linhas, nomes
