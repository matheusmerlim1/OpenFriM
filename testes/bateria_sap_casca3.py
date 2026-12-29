"""Bateria OpenFriM × SAP2000 (casca-3, 27/dez): flambagem linear e 2ª ordem (P-Delta) das barras convertidas em
CASCAS, com a rigidez geométrica das cascas (nucleo/casca_kg). O SAP2000 26 recebe o mesmo modelo convertido com
a aranha de barras rígidas no lugar do corpo rígido (bateria_sap_casca2.aranha) e roda o caso Buckling / o caso
não linear P-Delta pela OAPI (testes/sap_rodar_norma, instância própria e oculta).

Casos (W200X26.6, A36, sem peso próprio):
- coluna: 3 m birrotulada, 1 kN de compressão → λ (Euler no eixo fraco);
- flt: viga de 6 m com momento uniforme de 1 kN·m (momentos opostos nas juntas), giro de torção preso nas pontas
  → λ = Mcr / 1 kN·m (flambagem lateral com torção);
- balanco: pilar engastado de 3 m, 50 kN de compressão e 1 kN horizontal no topo → deslocamento horizontal do topo
  na 1ª e na 2ª ordem.
Valores em casca3_sap.json: {caso: {"SAP": …, "OF": {"cascas", "barras"}}}.

    python -P -m testes.bateria_sap_casca3 <saida.json> [caso,…]"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

CASOS = ("coluna", "flt", "balanco")


def modelo(caso: str):
    """(modelo em barras, junta medida) do caso."""
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    s = secao_para(m, "W200X26.6", "A36")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 1.0)]}
    if caso == "flt":
        a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 6000, 0, 0)
        MD.adicionar_barra(m, a, b, s)
        MD.definir_apoio(m, a, (True, True, True, True, False, False))
        MD.definir_apoio(m, b, (False, True, True, True, False, False))
        MD.carga_nodal(m, "DEAD", a, [0, 0, 0, 0, 1e6, 0])
        MD.carga_nodal(m, "DEAD", b, [0, 0, 0, 0, -1e6, 0])
        return m, b
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 0, 0, 3000)
    MD.adicionar_barra(m, a, b, s)
    if caso == "coluna":
        MD.definir_apoio(m, a, (True, True, True, False, False, True))
        MD.definir_apoio(m, b, (True, True, False, False, False, True))
        MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    else:
        MD.definir_apoio(m, a, (True,) * 6)
        MD.carga_nodal(m, "DEAD", b, [1000.0, 0, -50000.0, 0, 0, 0])
    return m, b


def openfrim(caso: str, pasta: Path, tipo: str = "cascas") -> dict:
    """λ1 (coluna, flt) ou U1 do topo na 1ª e na 2ª ordem (balanco), no modelo `tipo` (cascas ou barras)."""
    from nucleo import casca_config as CC
    from nucleo.casca_conversao import modelo_analise
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos
    m, b = modelo(caso)
    CC.definir_modelo(m, tipo)
    pj = Projeto.abrir(escrever_s2k(m, pasta / f"{caso}_{tipo}.$2k"), pasta / f"t_{tipo}")
    if caso != "balanco":
        try:
            return {"lam": float(pj.rodar("C1", "flamb", "interno").final.modos[0][0])}
        except RuntimeError:                          # barras: a KG só tem o esforço normal (sem a FLT)
            if tipo != "barras":                      # erros-48: em cascas é erro de verdade (antes virava None)
                raise
            return {"lam": None}
    out = {}
    for an in ("1a", "2a"):
        r = pj.rodar("C1", an, "interno")
        u = {int(x["Joint"]): float(x["U1"]) for x in tabela_deslocamentos(modelo_analise(pj), pj.mapa("C1"),
                                                                           r.final, "C1")}
        out[f"U1_{an}"] = u[b]
    return out


def sap(caso: str, pasta: Path) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes import bateria_sap_casca2 as B2
    from testes import sap_rodar_norma as R
    if not getattr(R.validar, "casca2", False):
        R.validar = B2._validar(R.validar)
        R.validar.casca2 = True
    m, b = modelo(caso)
    mc = B2.aranha(m)
    for x in ("casca_mapa", "avisos_casca", "casca_convertido"):
        mc.__dict__.pop(x, None)
    s2k = escrever_s2k(mc, pasta / f"{caso}_sap.$2k", limpo=True)
    if caso != "balanco":
        T = R.rodar(s2k, pasta / f"{caso}_sap.json", "nenhum", "ASD", "C1", flamb="1")
        fat = sorted(float(x["ScaleFactor"]) for x in T["FLAMB"] if float(x["ScaleFactor"]) > 0)
        return {"lam": fat[0], "LOG": T.get("LOG", [])}
    out = {"LOG": []}
    for an, pd in (("1a", ""), ("2a", "1")):
        T = R.rodar(s2k, pasta / f"{caso}_{an}_sap.json", "nenhum", "ASD", "C1", pdelta=pd)
        u = {B2._no(x["Joint"]): float(x["U1"]) for x in T["DESLOC"]}
        out[f"U1_{an}"] = u[b]
        out["LOG"] += T.get("LOG", [])
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    casos = sys.argv[2].split(",") if len(sys.argv) > 2 else CASOS
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for c in casos:
        with tempfile.TemporaryDirectory() as tmp:
            res[c] = {"SAP": sap(c, Path(tmp)),
                      "OF": {t: openfrim(c, Path(tmp), t) for t in ("cascas", "barras")}}
            print(c, res[c], flush=True)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
