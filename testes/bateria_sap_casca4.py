"""Bateria OpenFriM × SAP2000 (casca-4, 29/dez): áreas de casca em casos ainda pouco cobertos. O mesmo .$2k (gravado
pelo programa) vai ao SAP2000 26 (instância própria, oculta, área de trabalho 3 — testes/sap_rodar_norma) e é
aberto pelo programa (Projeto.abrir → 1ª ordem, solver interno).

Casos (A36, ν = 0,3, sem peso próprio salvo onde dito; N, mm):
- placa_<apoio>_<tipo>: placa retangular 1 000 (x, vão curto) × 2 000 (y), t = 10, malha 8 × 16 (uma área por
  elemento), q = 0,01 N/mm² para baixo; apoio s = bordas com translações presas (apoiada), e = engastada; tipo thin
  = Shell-Thin, thick = Shell-Thick, pthin = Plate-Thin, pthick = Plate-Thick. placa_s_t100: Shell-Thick, t = 100;
- tri_s / irr_s: a placa apoiada Shell-Thin com cada quadrado em 2 triângulos / malha torta (nós internos
  deslocados ±20 % do lado);
- malha_s: a placa apoiada Shell-Thin com cada área partida em 2 × 2 pela malha automática (62,5 mm);
- incl_<dir>: placa 1 000 × 1 000 apoiada, Shell-Thin, inclinada 30° em torno de x, q = 0,01 N/mm² em Dir=3 (eixo
  local, CoordSys=Local), Gravity ou "Grav Proj" (o .$2k é reescrito nessas direções para os dois programas);
- temp_viga: laje Shell-Thick 2 000 × 1 000 × 100 com W200X26.6 nas bordas longas (eixo no plano médio), cantos
  presos, ΔT = 30 °C só na laje;
- viga_laje: W200X26.6 biapoiada de 6 m sob faixa de laje 1 200 × 100 (Shell-Thick, eixo no plano médio, nós em
  comum), q = 0,005 N/mm² na laje; viga_laje_rot: viga de 3 m entre duas paredes de casca engastadas na base,
  5 N/mm na viga, pontas da viga com M2/M3 liberados (rot) ou rígidas (rig; rig_fina: paredes Shell-Thin);
- muitas: laje 3 000 × 3 000 × 150 Shell-Thick em 30 × 30 áreas sobre 4 apoios de canto + 1 central, peso próprio
  + q = 0,004 N/mm² → Σ reações = carga;
- membrana: parede Membrane 2 000 × 500 × 10 em balanço (x = 0 preso), 10 kN para baixo na borda livre; tri_mem: a
  mesma em triângulos.
Medidas: U do nó medido, M11/M22 (sinal do SAP2000: o m11 do programa tem o sinal trocado, como em
test_erro_tensoes_mod_area_sap) médios dos 4 elementos em volta do centro (SAP2000: média dos nós de
ELEMENT FORCES - AREA SHELLS), Σ reações, e por caso o que importa. Valores em casca4_sap.json.

    python -P -m testes.bateria_sap_casca4 <saida.json> [caso,…]"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

TIPOS = {"thin": ("casca", "Shell-Thin"), "thick": ("casca", ""), "pthin": ("placa", "Plate-Thin"),
         "pthick": ("placa", ""), "mem": ("membrana", "")}
CASOS = (*(f"placa_{a}_{t}" for a in "se" for t in ("thin", "thick", "pthin", "pthick")), "placa_s_t100",
         "tri_s", "irr_s", "malha_s", "incl_local", "incl_grav", "incl_proj", "temp_viga", "viga_laje",
         "viga_laje_rot", "viga_laje_rig", "viga_laje_rig_fina", "muitas", "membrana", "tri_mem")
Q = 0.01


def _sec(m, tipo: str, t: float, nome: str = "CH") -> str:
    from nucleo import modelador as MD
    tp, sap = TIPOS[tipo]
    MD.definir_secao_area(m, nome, tp, "A36", t)
    if sap:
        m.secoes_area[nome]["sap_tipo"] = sap
    return nome


def _grade(m, nx, ny, a, b, sec, tri=False, torta=0.0, plano=lambda x, y: (x, y, 0.0)):
    """Nós (i, j) → id e áreas de uma grade nx × ny de a × b; tri = 2 triângulos por quadrado; torta = nós internos
    deslocados (fração do lado, pseudoaleatório fixo)."""
    from nucleo import modelador as MD
    rng = np.random.default_rng(7)
    ids, areas = {}, {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = a * i / nx, b * j / ny
            if torta and 0 < i < nx and 0 < j < ny and (i, j) != (nx // 2, ny // 2):
                x += torta * a / nx * rng.uniform(-1, 1)
                y += torta * b / ny * rng.uniform(-1, 1)
            ids[i, j] = MD.adicionar_no(m, *plano(x, y))
    for i in range(nx):
        for j in range(ny):
            q = [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]]
            if tri:
                areas[i, j] = [MD.adicionar_area(m, q[:3], sec), MD.adicionar_area(m, [q[0], q[2], q[3]], sec)]
            else:
                areas[i, j] = [MD.adicionar_area(m, q, sec)]
    return ids, areas


def _novo():
    from nucleo import modelador as MD
    m = MD.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    return m


def _bordas(m, ids, nx, ny, apoio):
    from nucleo import modelador as MD
    for (i, j), k in ids.items():
        if i in (0, nx) or j in (0, ny):
            MD.definir_apoio(m, k, (True, True, True, False, False, False) if apoio == "s" else (True,) * 6)


def _carga(m, areas, q=Q, d="Gravidade (−Z)"):
    from nucleo import modelador as MD
    for ks in areas.values():
        for k in ks:
            MD.carga_area(m, "DEAD", k, d, q)


def placa(caso: str):
    """(modelo, nó medido, áreas em volta do centro, reescrita do .$2k ou None)."""
    m, p = _novo(), caso.split("_")
    if p[0] == "placa":
        sec = _sec(m, p[2] if p[2] != "t100" else "thick", 100.0 if p[2] == "t100" else 10.0)
        ids, ar = _grade(m, 8, 16, 1000.0, 2000.0, sec)
    elif p[0] in ("tri", "irr"):
        ids, ar = _grade(m, 8, 16, 1000.0, 2000.0, _sec(m, "thin", 10.0), tri=p[0] == "tri",
                         torta=0.2 if p[0] == "irr" else 0.0)
    else:                                                       # malha_s: cada área em 2 × 2 (malha automática)
        ids, ar = _grade(m, 8, 16, 1000.0, 2000.0, _sec(m, "thin", 10.0))
        m.malha_area = 62.5
        _bordas(m, ids, 8, 16, "s")
        _carga(m, ar)
        return m, ids[4, 8], [], None
    _bordas(m, ids, 8, 16, p[1])
    _carga(m, ar)
    return m, ids[4, 8], [k for c in ((3, 7), (4, 7), (3, 8), (4, 8)) for k in ar[c]], None


def inclinada(caso: str):
    m, c = _novo(), np.cos(np.radians(30.0))
    s = np.sin(np.radians(30.0))
    ids, ar = _grade(m, 8, 8, 1000.0, 1000.0, _sec(m, "thin", 10.0), plano=lambda x, y: (x, y * c, y * s))
    _bordas(m, ids, 8, 8, "s")
    _carga(m, ar)
    d = {"local": "CoordSys=Local   Dir=3", "grav": "CoordSys=GLOBAL   Dir=Gravity",
         "proj": 'CoordSys=GLOBAL   Dir="Grav Proj"'}[caso.split("_")[1]]
    return m, ids[4, 4], [k for cc in ((3, 3), (4, 3), (3, 4), (4, 4)) for k in ar[cc]], d


def _reescrever(s2k: Path, d: str) -> None:
    """Linhas de AREA LOADS - UNIFORM com CoordSys/Dir trocados por d (o mesmo q)."""
    txt, out, dentro = s2k.read_text(encoding="utf-8").splitlines(), [], False
    for ln in txt:
        if ln.startswith("TABLE:"):
            dentro = '"AREA LOADS - UNIFORM"' in ln
        elif dentro and "UnifLoad=" in ln:
            ln = re.sub(r"CoordSys=\S+\s+Dir=\S+", d, ln)
        out.append(ln)
    s2k.write_text("\n".join(out) + "\n", encoding="utf-8")


def misto(caso: str):
    """temp_viga, viga_laje, viga_laje_rot/rig, muitas, membrana."""
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    m = _novo()
    if caso == "temp_viga":
        ids, ar = _grade(m, 16, 8, 2000.0, 1000.0, _sec(m, "thick", 100.0))
        w = secao_para(m, "W200X26.6", "A36")
        for j in (0, 8):
            for i in range(16):
                MD.adicionar_barra(m, ids[i, j], ids[i + 1, j], w)
        for c in ((0, 0), (16, 0), (0, 8), (16, 8)):
            MD.definir_apoio(m, ids[c], (True,) * 3 + (False,) * 3)
        m.padroes["DEAD"].temp_areas = [(k, 1.17e-5 * 30.0) for ks in ar.values() for k in ks]
        return m, ids[8, 4], [k for c in ((7, 3), (8, 3), (7, 4), (8, 4)) for k in ar[c]], None
    if caso == "viga_laje":
        ids, ar = _grade(m, 24, 6, 6000.0, 1200.0, _sec(m, "thick", 100.0))
        w = secao_para(m, "W200X26.6", "A36")
        for i in range(24):
            MD.adicionar_barra(m, ids[i, 3], ids[i + 1, 3], w)
        MD.definir_apoio(m, ids[0, 3], (True, True, True, True, False, False))     # giro em x preso: sem
        MD.definir_apoio(m, ids[24, 3], (False, True, True, False, False, False))  # mecanismo em torno da viga
        _carga(m, ar, 0.005)
        return m, ids[12, 3], [k for c in ((11, 2), (12, 2), (11, 3), (12, 3)) for k in ar[c]], None
    if caso.startswith("viga_laje_r"):                          # viga entre duas paredes (planos x = 0 e x = 3000)
        sec, ids = _sec(m, "thin" if caso.endswith("fina") else "thick", 100.0), {}
        for x in (0.0, 3000.0):
            g, _ = _grade(m, 4, 4, 2000.0, 2000.0, sec, plano=lambda y, z, x=x: (x, y - 1000.0, z))
            ids[x] = g
            for i in range(5):
                MD.definir_apoio(m, g[i, 0], (True,) * 6)
        w = secao_para(m, "W200X26.6", "A36")
        f = MD.adicionar_barra(m, ids[0.0][2, 4], ids[3000.0][2, 4], w)
        if "rot" in caso:
            m.barras[f]["rel_i"], m.barras[f]["rel_j"] = ("M2I", "M3I"), ("M2J", "M3J")
        MD.carga_distribuida(m, "DEAD", f, "Gravity", 5.0)
        return m, None, [], None
    if caso == "muitas":
        ids, ar = _grade(m, 30, 30, 3000.0, 3000.0, _sec(m, "thick", 150.0))
        for c in ((0, 0), (30, 0), (0, 30), (30, 30), (15, 15)):
            MD.definir_apoio(m, ids[c], (True,) * 3 + (False,) * 3)
        m.padroes["DEAD"].peso_proprio = 1.0
        _carga(m, ar, 0.004)
        return m, ids[7, 7], [], None
    ids, ar = _grade(m, 16, 4, 2000.0, 500.0, _sec(m, "mem", 10.0), plano=lambda x, y: (x, 0.0, y),
                     tri=caso == "tri_mem")
    for j in range(5):
        MD.definir_apoio(m, ids[0, j], (True,) * 6)
        MD.carga_nodal(m, "DEAD", ids[16, j], [0, 0, -2500.0 if 0 < j < 4 else -1250.0, 0, 0, 0])
    for (i, j), k in ids.items():                       # membrana: fora do plano (y, giros) presos
        if i:
            MD.definir_apoio(m, k, (False, True, False, True, False, True))
    return m, ids[16, 2], [], None


def modelo(caso: str):
    return (placa if caso.split("_")[0] in ("placa", "tri", "irr", "malha") and caso != "tri_mem" else
            inclinada if caso.startswith("incl") else misto)(caso)


def _arquivo(caso: str, pasta: Path, limpo: bool):
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, no, areas, d = modelo(caso)
    s2k = escrever_s2k(m, pasta / f"{caso}{'_sap' if limpo else ''}.$2k", limpo=limpo)
    if d:
        _reescrever(Path(s2k), d)
    return m, no, areas, s2k


def _resumo(U, R, F, no, areas, M) -> dict:
    out = {"R": [float(sum(r[i] for r in R.values())) for i in range(3)], "F": F,
           "Rmax": float(max(abs(x) for r in R.values() for x in r)),
           "Umax": float(max(abs(x) for k, u in U.items() if isinstance(k, int) for x in u))}
    if no is not None:
        out["U"] = [float(x) for x in U[no]]
    if areas:
        out["M11"], out["M22"] = (float(np.mean([M[a][i] for a in areas])) for i in (0, 1))
    return out


def openfrim(caso: str, pasta: Path) -> dict:
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos_barra, tabela_reacoes
    m, no, areas, s2k = _arquivo(caso, pasta, False)
    pj = Projeto.abrir(s2k, pasta / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    mp = pj.mapa("DEAD")
    U = {int(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")]
         for x in tabela_deslocamentos(pj.sap, mp, r.final, "DEAD")}
    R = {str(x["Joint"]): [float(x[c]) * 1e3 for c in ("F1", "F2", "F3")]
         for x in tabela_reacoes(pj.sap, mp, r.final, "DEAD")}
    cs = pj.cascas("DEAD", r)
    M = {int(a): (-float(x), -float(y)) for a, x, y in zip(cs["area"], cs["m11"], cs["m22"])} if cs else {}
    F = {}
    if pj.sap.barras:                                   # M3 e |P| máximos das barras (N·mm, N)
        ls = [x for f in pj.sap.barras for x in tabela_esforcos_barra(pj.sap, mp, r.final, "DEAD", f)]
        F = {"M3": max(abs(float(x["M3"])) for x in ls) * 1e6, "P": max(abs(float(x["P"])) for x in ls) * 1e3}
    return _resumo(U, R, F, no, areas, M)


def sap(caso: str, pasta: Path) -> dict:
    from testes import bateria_sap_casca2 as B2
    from testes import sap_rodar_norma as R
    if not getattr(R.validar, "casca2", False):
        R.validar = B2._validar(R.validar)
        R.validar.casca2 = True
    m, no, areas, s2k = _arquivo(caso, pasta, True)
    ops = json.dumps({"tabelas": {"ELEMENT FORCES - AREA SHELLS": {"Area": areas}}}) if areas else ""
    T = R.rodar(s2k, pasta / f"{caso}_sap.json", "nenhum", "ASD", "DEAD", oapi=ops)
    U = {B2._no(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")] for x in T["DESLOC"]}
    Rr = {str(B2._no(x["Joint"])): [float(x[c]) for c in ("F1", "F2", "F3")] for x in T["REACOES"]}
    M = {}
    for a in areas:
        ls = [x for x in T.get("ELEMENT FORCES - AREA SHELLS", []) if B2._no(x["Area"]) == a]
        M[a] = tuple(float(np.mean([float(x[c]) for x in ls])) for c in ("M11", "M22"))
    F = {}
    if T["FORCAS"]:
        F = {"M3": max(abs(float(x["M3"])) for x in T["FORCAS"]),
             "P": max(abs(float(x["P"])) for x in T["FORCAS"])}
    out = _resumo(U, Rr, F, no, areas, M)
    out["LOG"] = T.get("LOG", [])
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    casos = sys.argv[2].split(",") if len(sys.argv) > 2 else CASOS
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for c in casos:
        with tempfile.TemporaryDirectory() as tmp:
            res[c] = {"SAP": sap(c, Path(tmp)), "OF": openfrim(c, Path(tmp))}
            print(c, {k: {q: v for q, v in x.items() if q != "LOG"} for k, x in res[c].items()}, flush=True)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
