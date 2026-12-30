"""Bateria OpenFriM × SAP2000 (casca-4, 29/dez): perfis ainda não comparados no modo CASCAS — cantoneira e U
enrijecido fino (flambagem local) — com o mesmo modelo convertido no SAP2000 26 (aranha de barras rígidas no lugar do
corpo rígido, bateria_sap_casca2.aranha; instância própria, oculta, área de trabalho 3).

Casos (A36, sem peso próprio):
- l_bi / l_bal: L100X75X10 (seção da biblioteca do SOLIDWORKS, test_casca_perfis_abertos) biapoiada de 6 m com
  1 N/mm / balanço de 6 m com 1 kN na ponta → U2 e U3 (média da seção do meio / junta da ponta);
- ue_col: U enrijecido 150 × 60 × 20 × 2 (o programa o calcula como U simples, erros-11) pilar birrotulado de
  1 500 mm, 1 kN de compressão → λ1 (flambagem local da alma/mesas nas cascas; a barra dá Euler);
- w_col_local: W200X26.6 pilar de 600 mm (curto), 1 kN → λ1 das cascas (flambagem da mesa/alma) e da barra.
Valores em casca4b_sap.json: {caso: {"SAP": …, "OF": {"cascas", "barras"}}}.

    python -P -m testes.bateria_sap_casca4b <saida.json> [caso,…]"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

CASOS = ("l_bi", "l_bal", "ue_col", "w_col_local")


def modelo(caso: str):
    """(modelo em barras, barra, junta i, junta j)."""
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para, secao_parametrica
    from testes.test_casca_perfis_abertos import L as NL, SECOES
    m = MD.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 1.0)]}
    if caso.startswith("l_"):
        from nucleo.edicao.secoes import garantir_material
        garantir_material(m, "A36")
        m.secoes[NL] = dict(SECOES[NL], SectionName=NL, Material="A36")
        a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 6000, 0, 0)
        f = MD.adicionar_barra(m, a, b, NL)
        if caso == "l_bi":
            MD.definir_apoio(m, a, (True, True, True, True, False, False))
            MD.definir_apoio(m, b, (False, True, True, True, False, False))
            MD.carga_distribuida(m, "DEAD", f, "Gravity", 1.0)
        else:
            MD.definir_apoio(m, a, (True,) * 6)
            MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
        return m, f, a, b
    if caso == "ue_col":
        m.secoes["UE"] = secao_parametrica("UE", "C", "A36", 150.0, 60.0, 2.0, 2.0)
        s, L = "UE", 1500.0
    else:
        s, L = secao_para(m, "W200X26.6", "A36"), 600.0
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 0, 0, L)
    f = MD.adicionar_barra(m, a, b, s)
    MD.definir_apoio(m, a, (True, True, True, False, False, True))
    MD.definir_apoio(m, b, (True, True, False, False, False, True))
    MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    return m, f, a, b


def _medida(mc, f, b, caso):
    if caso == "l_bal":
        return [b]
    J = mc.casca_mapa[f]["juntas"]
    return [int(j) for j in J[(J.shape[0] - 1) // 2] if j in mc.juntas]


def openfrim(caso: str, pasta: Path, tipo: str = "cascas") -> dict:
    from nucleo import casca_config as CC
    from nucleo.casca_conversao import modelo_analise
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos
    m, f, a, b = modelo(caso)
    CC.definir_modelo(m, tipo)
    pj = Projeto.abrir(escrever_s2k(m, pasta / f"{caso}_{tipo}.$2k"), pasta / f"t_{tipo}")
    if caso.endswith("col") or caso.endswith("local"):
        try:
            return {"lam": float(pj.rodar("C1", "flamb", "interno").final.modos[0][0])}
        except RuntimeError as e:
            return {"lam": None, "erro": str(e)}
    r = pj.rodar("DEAD", "1a", "interno")
    U = {int(x["Joint"]): [float(x[c]) for c in ("U2", "U3")]
         for x in tabela_deslocamentos(modelo_analise(pj), pj.mapa("DEAD"), r.final, "DEAD")}
    if tipo == "barras":                     # a biapoiada × barra já está em test_casca_perfis_abertos
        return {"U": U[b]} if caso == "l_bal" else {}
    med = _medida(modelo_analise(pj), f, b, caso)
    return {"U": [float(np.mean([U[j][k] for j in med])) for k in (0, 1)], "medida": med}


def sap(caso: str, pasta: Path) -> dict:
    from nucleo import casca_conversao as CV
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes import bateria_sap_casca2 as B2
    from testes import sap_rodar_norma as R
    if not getattr(R.validar, "casca2", False):
        R.validar = B2._validar(R.validar)
        R.validar.casca2 = True
    m, f, a, b = modelo(caso)
    med = _medida(CV.converter(m), f, b, caso)
    mc = B2.aranha(m)
    for x in ("casca_mapa", "avisos_casca", "casca_convertido"):
        mc.__dict__.pop(x, None)
    s2k = escrever_s2k(mc, pasta / f"{caso}_sap.$2k", limpo=True)
    if caso.endswith("col") or caso.endswith("local"):
        T = R.rodar(s2k, pasta / f"{caso}_sap.json", "nenhum", "ASD", "C1", flamb="1")
        fat = sorted(float(x["ScaleFactor"]) for x in T["FLAMB"] if float(x["ScaleFactor"]) > 0)
        return {"lam": fat[0], "LOG": T.get("LOG", [])}
    T = R.rodar(s2k, pasta / f"{caso}_sap.json", "nenhum", "ASD", "DEAD")
    U = {B2._no(x["Joint"]): [float(x[c]) for c in ("U2", "U3")] for x in T["DESLOC"]}
    return {"U": [float(np.mean([U[j][k] for j in med])) for k in (0, 1)], "LOG": T.get("LOG", [])}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    casos = sys.argv[2].split(",") if len(sys.argv) > 2 else CASOS
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for c in casos:
        with tempfile.TemporaryDirectory() as tmp:
            res[c] = {"SAP": sap(c, Path(tmp)), "OF": {t: openfrim(c, Path(tmp), t) for t in ("cascas", "barras")}}
            print(c, res[c], flush=True)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
