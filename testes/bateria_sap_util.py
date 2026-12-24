"""Bateria OpenFriM × SAP2000 (r24): resultados do OpenFriM no formato dos gravados do SAP2000 e a comparação.

Formato (kN, kN·m, mm, rad; nomes de nó/barra como no .$2k): {"reacoes": {nó: [F1 F2 F3 M1 M2 M3]},
"desloc": {nó: [U1 U2 U3 R1 R2 R3]}, "pontas": {barra: [[P V2 V3 T M2 M3] na ponta I, [...] na ponta J]},
"lambda": [λ1, λ2, λ3]}. A diferença de cada grandeza é relativa ao maior valor absoluto da mesma grandeza no
modelo (|OF − SAP| / max|SAP|), para não acusar o ruído de um valor quase nulo."""
from __future__ import annotations

from pathlib import Path

import numpy as np


def resultados_of(m, pasta, flamb: bool = False, motor: str = "interno") -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")
    r = pj.rodar("C1", "1a", motor)
    mp, res = pj.mapa("C1"), r.final
    nj = pj.sap.nome_junta
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, "C1")},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, "C1")}}
    pontas: dict = {}
    for x in tabela_esforcos(pj.sap, mp, res, "C1"):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = pontas.setdefault(pj.sap.nome_barra(x["Frame"]), [v, v])
        e[1] = v
    out["pontas"] = pontas
    if flamb:
        out["lambda"] = [float(x) for x, _ in pj.rodar("C1", "flamb", motor).modos][:3]
    return out


def razoes_of(m, pasta, motor: str = "interno") -> dict:
    """{barra: razão} pela norma do modelo (AISC 360-16 ASD), combinação C1, 1ª ordem."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")
    res = pj.verificar_aisc("1a", motor=motor, combos=["C1"])
    return {pj.sap.nome_barra(f): float(r["razao"]) for f, r in res.items() if r.get("razao") is not None}


def _vetores(d: dict, chave: str, ref: dict) -> tuple[np.ndarray, np.ndarray]:
    a, b = [], []
    for k, v in ref.get(chave, {}).items():
        if k in d.get(chave, {}):
            a.append(np.ravel(d[chave][k]))
            b.append(np.ravel(v))
    return (np.array(a, float), np.array(b, float)) if a else (np.zeros((0, 1)), np.zeros((0, 1)))


def diferencas(of: dict, sap: dict) -> dict:
    """{grandeza: (maior diferença relativa, onde)} — reações, deslocamentos e pontas por coluna; λ por modo."""
    out = {}
    for chave, nomes in (("reacoes", ("F1", "F2", "F3", "M1", "M2", "M3")), ("desloc", ("U1", "U2", "U3", "R1",
                                                                                          "R2", "R3")),
                         ("pontas", ("P", "V2", "V3", "T", "M2", "M3"))):
        a, b = _vetores(of, chave, sap)
        if not a.size:
            continue
        ks = [k for k in sap[chave] if k in of.get(chave, {})]
        n = len(nomes)
        for c, nome in enumerate(nomes):
            col_a, col_b = a[:, c::n], b[:, c::n]
            esc = float(np.abs(col_b).max())
            if esc < 1e-9:
                continue
            rel = np.abs(col_a - col_b) / esc
            i = int(np.argmax(rel.max(axis=1)))
            out[f"{chave}.{nome}"] = (float(rel.max()), ks[i])
    rz = [(float(of["razoes"][k]), float(v), k) for k, v in (sap.get("razoes") or {}).items()
          if v is not None and k in (of.get("razoes") or {})]
    if rz:
        esc = max(abs(b) for _, b, _ in rz) or 1.0
        x = max(rz, key=lambda t: abs(t[0] - t[1]))
        out["razao"] = (abs(x[0] - x[1]) / esc, x[2])
    if sap.get("lambda") and of.get("lambda"):
        for k, (x, y) in enumerate(zip(of["lambda"], sap["lambda"])):
            out[f"lambda{k + 1}"] = (abs(x / y - 1), k + 1)
    return out


def pior(of: dict, sap: dict) -> tuple[str, float, object]:
    d = diferencas(of, sap)
    if not d:
        return "", 0.0, None
    k = max(d, key=lambda c: d[c][0])
    return k, d[k][0], d[k][1]
