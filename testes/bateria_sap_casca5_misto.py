"""Bateria OpenFriM × SAP2000 (casca-5, 29/dez): pórtico em U com mãos-francesas na análise INTELIGENTE (modelo
misto: barras no vão, cascas nas ligações), geometria da ligação "corpo rígido no nó".

O programa roda o modelo (testes/portico_u_casca5, 1ª ordem, solver interno). O SAP2000 26 (instância própria e
oculta, testes/sap_rodar_norma) recebe a cópia mista que o programa analisa (casca_inteligente.modelo_misto) com a
aranha de barras rígidas no lugar dos corpos rígidos (como bateria_sap_casca2.aranha): os mesmos pedaços de barra,
as mesmas áreas de casca e os mesmos nós. Medidas: U1 do topo do pilar esquerdo, U3 dos nós das mãos-francesas na
viga, Σ reações.

    python -P -m testes.bateria_sap_casca5_misto <saida.json>"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np


def modelo():
    from nucleo import casca_config as CC
    from nucleo import casca_ligacoes as CL
    from testes.portico_u_casca5 import portico_u
    m, n, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    CL.definir(m, real=False)
    return m, n


def _medir(U: dict, R: dict, n: dict) -> dict:
    return {"U1_topo": U[n[2]][0], "U3_mf_esq": U[n[6]][2], "U3_mf_dir": U[n[7]][2],
            "Umax": float(max(abs(x) for u in U.values() for x in u)),
            "R": [float(sum(r[i] for r in R.values())) for i in range(3)]}


def openfrim(pasta: Path) -> dict:
    from nucleo.casca_conversao import modelo_analise
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    m, n = modelo()
    pj = Projeto.abrir(escrever_s2k(m, pasta / "of.$2k"), pasta / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    ma, mp = modelo_analise(pj), pj.mapa("DEAD")
    U = {int(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")]
         for x in tabela_deslocamentos(ma, mp, r.final, "DEAD")}
    R = {str(x["Joint"]): [float(x[c]) * 1e3 for c in ("F1", "F2", "F3")]
         for x in tabela_reacoes(ma, mp, r.final, "DEAD")}
    return _medir(U, R, n)


def aranha_misto(m):
    """A cópia mista que o programa analisa, com os corpos rígidos trocados por barras rígidas."""
    from nucleo import casca_inteligente as CI
    return aranha(CI.modelo_misto(m, ["DEAD"]))


def aranha(mc):
    """Os corpos rígidos (CORPO_CASCA) de uma cópia convertida trocados por barras rígidas (no lugar)."""
    from nucleo import casca_config as CC
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_parametrica
    CC.definir_modelo(mc, "barras")
    mc.secoes["RIGIDO"] = secao_parametrica("RIGIDO", "Box", "A36", 300.0, 300.0, 60.0, 60.0)
    presos: dict = {}                     # (mestre, ponto) → nó: as pontas de dois tubos de casca que chegam ao mesmo
    for k in [k for k, x in mc.areas.items() if x["secao"] == "CORPO_CASCA"]:   # nó no vão (presas ao mesmo corpo
        jt, *nos = mc.areas.pop(k)["nos"]                                         # rígido) viram um nó só no SAP2000
        for q in nos:
            chave = (jt, tuple(np.round(mc.juntas[q], 3)))
            alvo = jt if np.linalg.norm(mc.juntas[q] - mc.juntas[jt]) < 1e-6 else presos.get(chave)
            if alvo is not None and alvo != q:
                for x in mc.areas.values():
                    x["nos"] = [alvo if y == q else y for y in x["nos"]]
                for p in mc.padroes.values():
                    p.nos = [(alvo if y == q else y, F) for y, F in p.nos]
                del mc.juntas[q]
            elif alvo is None:
                presos[chave] = q
                MD.adicionar_barra(mc, jt, q, "RIGIDO")
    mc.secoes_area.pop("CORPO_CASCA", None)
    for x in ("casca_mapa", "avisos_casca", "casca_convertido", "casca_partes", "casca_amarras"):
        mc.__dict__.pop(x, None)
    return mc


def sap(pasta: Path) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes import bateria_sap_casca2 as B2
    from testes import sap_rodar_norma as R
    if not getattr(R.validar, "casca2", False):
        R.validar = B2._validar(R.validar)
        R.validar.casca2 = True
    m, n = modelo()
    mc = aranha_misto(m)
    s2k = escrever_s2k(mc, pasta / "sap.$2k", limpo=True)
    T = R.rodar(s2k, pasta / "sap.json", "nenhum", "ASD", "DEAD")
    U = {B2._no(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")] for x in T["DESLOC"]}
    Rr = {str(B2._no(x["Joint"])): [float(x[c]) for c in ("F1", "F2", "F3")] for x in T["REACOES"]}
    out = _medir({k: v for k, v in U.items() if isinstance(k, int)}, Rr, n)
    out["LOG"] = T.get("LOG", [])
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        res = {"portico_u_misto": {"OF": openfrim(Path(tmp)), "SAP": sap(Path(tmp))}}
    print(res, flush=True)
    saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
