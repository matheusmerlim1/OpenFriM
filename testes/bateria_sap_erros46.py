"""Bateria OpenFriM × SAP2000 (erros-46): RECALQUE de apoio num SISTEMA DE COORDENADAS nomeado e DEFORMAÇÕES IMPOSTAS
de barra além da axial (FRAME LOADS - STRAIN, DOF 2–6 da OAPI) num .$2k de terceiros.

Barras W200X35.9 (N, mm), base engastada, em direções inclinadas e giradas:
- b0: ponta engastada, padrão REC = recalque na ponta no sistema "SIS" (giro RZ 30°, RY 20°, RX 10°);
- b1: ponta só com as translações presas, o mesmo recalque (os giros caem em GDL livre: o SAP2000 os ignora);
- b2…b6: ponta com as translações presas, padrão S = deformação imposta de DOF 2…6 (uma por barra).
O recalque e as deformações vão pela OAPI (PointObj.SetLoadDispl em "SIS", FrameObj.SetLoadStrain) num .$2k sem
eles; o SAP2000 devolve as tabelas como ele as grava (COORDINATE SYSTEMS, JOINT LOADS - GROUND DISPLACEMENT,
FRAME LOADS - STRAIN), que entram no .$2k que o OpenFriM abre. Valores em erros46_sap.json.

    python -P -m testes.bateria_sap_erros46 <saida.json>    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _sec

PRESO = (True, True, True, False, False, False)
SIS = {"SIS": [0.0, 0.0, 0.0, 30.0, 20.0, 10.0]}
REC = [4.0, -3.0, 2.0, 0.002, -0.003, 0.0015]               # mm, rad
DIRS = [(2000, 1500, 2500), (-1500, 2500, 1000), (3000, 0, 0), (0, 0, 3000), (2000, -1500, 1000), (1000, 2000, -500),
        (-2500, 1000, 1500)]
ANG = [0.0, 25.0, 0.0, 0.0, 30.0, -15.0, 40.0]
STRAIN = {2: 1e-3, 3: -1e-3, 4: 2e-6, 5: 3e-6, 6: -2e-6}       # DOF da OAPI → valor (1/mm nas curvaturas)
TABELAS = ["COORDINATE SYSTEMS", "JOINT LOADS - GROUND DISPLACEMENT", "FRAME LOADS - STRAIN"]
COMBOS = ("CREC", "CS")


def modelo():
    m = _base(0.0)
    _sec(m, "V", "W200X35.9")
    pontas = []
    for k, d in enumerate(DIRS):
        a = NB.adicionar_no(m, 6000.0 * k, 0.0, 0.0)
        b = NB.adicionar_no(m, 6000.0 * k + d[0], float(d[1]), float(d[2]))
        m.restricoes[a] = FIXO
        m.restricoes[b] = FIXO if k == 0 else PRESO
        f = NB.adicionar_barra(m, a, b, "V")
        if ANG[k]:
            m.barras[f]["ang"] = ANG[k]
        pontas.append(b)
    for p in ("REC", "S"):
        m.padroes[p] = Padrao(p, 0.0)
        m.casos[p] = {"tipo": "LinStatic", "cargas": [(p, 1.0)]}
    m.combos["CREC"] = {"tipo": "Linear Add", "aco": None, "casos": [("REC", 1.0)]}
    m.combos["CS"] = {"tipo": "Linear Add", "aco": None, "casos": [("S", 1.0)]}
    return m, pontas


def oapi() -> str:
    m, pontas = modelo()
    nomes = list(m.barras)
    rec = [[m.nome_junta(pontas[k]), "REC", REC, "SIS"] for k in (0, 1)]
    st = [[m.nome_barra(nomes[g]), "S", f"strain{g}", v, ""] for g, v in STRAIN.items()]
    return json.dumps({"sistemas": SIS, "recalque": rec, "temp_barra": st, "tabelas_modelo": TABELAS})


def s2k(pasta, tabelas: dict | None = None) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    arq = escrever_s2k(modelo()[0], Path(pasta) / "e46.$2k", limpo=True)
    return _trocar_tabelas(arq, tabelas) if tabelas else arq


def _rodar() -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(t), t / "out.json", "nenhum", "ASD", "+".join(COMBOS), "", "", oapi(), abertura_s=120.0)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["tabelas"], out["matriz_cs"], out["log"] = Tb.get("TABELAS_MODELO"), Tb.get("MATRIZ_CS"), Tb.get("LOG")
    return out


def resultados_of(pasta, tabelas: dict) -> dict:
    """Resultados do OpenFriM (chave "combinação|nome", kN e kN·m como converter) do .$2k com as tabelas do SAP2000."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k(pasta, tabelas)), Path(pasta) / "of")
    out: dict = {"reacoes": {}, "desloc": {}, "pontas": {}, "avisos": list(pj.sap.avisos)}
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    for c in COMBOS:
        r = pj.rodar(c, "1a", "interno")
        mp, res = pj.mapa(c), r.final
        for x in tabela_reacoes(pj.sap, mp, res, c):
            out["reacoes"][f"{c}|{nj(x['Joint'])}"] = [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
        for x in tabela_deslocamentos(pj.sap, mp, res, c):
            out["desloc"][f"{c}|{nj(x['Joint'])}"] = [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
        for x in tabela_esforcos(pj.sap, mp, res, c):
            v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
            e = out["pontas"].setdefault(f"{c}|{nb(x['Frame'])}", [v, v])
            e[1] = v
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.write_text(json.dumps(_rodar(), ensure_ascii=False, indent=0), encoding="utf-8")
    print("ok")
