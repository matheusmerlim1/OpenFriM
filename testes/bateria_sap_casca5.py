"""Bateria OpenFriM × SAP2000 (casca-5, 29/dez): chapa sobre vigas na análise em CASCAS (nucleo/casca_chapas).

Caso "chapa_vigas": duas W200X26.6 biapoiadas de 3 m, 800 mm entre eixos, ponto de inserção 8 (topo no plano do
esboço), chapa de 8 mm por cima (cego), soldada, q = 0,005 N/mm² para baixo, sem peso próprio, malha 100 mm.
O programa roda o modelo em CASCAS (Projeto.abrir → 1ª ordem, solver interno). O SAP2000 26 (instância própria e
oculta, testes/sap_rodar_norma) recebe a cópia convertida com a aranha de barras rígidas no lugar dos corpos
rígidos (bateria_sap_casca2.aranha) e a chapa já partida nos elementos da malha do programa (cada elemento uma
área, nós iguais). Medidas: U3 do centro da chapa (junta do esboço presa à superfície média), U3 da mesa de baixo
no meio do vão, maior |U|, Σ reações.

    python -P -m testes.bateria_sap_casca5 <saida.json>"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

Q, L, B = 0.005, 3000.0, 800.0


def modelo():
    """(modelo, junta do centro da chapa, ponto da mesa de baixo no meio do vão)."""
    from nucleo import casca_config as CC
    from nucleo import chapas as CH
    from nucleo import esboco as S
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    from nucleo.esboco_modelo import esbocos as ES
    m = MD.novo_modelo()
    s = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, L, 0, 0)
    c, d = MD.adicionar_no(m, 0, B, 0), MD.adicionar_no(m, L, B, 0)
    for f in (MD.adicionar_barra(m, a, b, s), MD.adicionar_barra(m, c, d, s)):
        m.barras[f]["cardinal"] = 8
    m.padroes["DEAD"].peso_proprio = 0.0
    for j in (a, c):
        MD.definir_apoio(m, j, (True, True, True, True, False, False))
    for j in (b, d):
        MD.definir_apoio(m, j, (False, True, True, True, False, False))
    xy = "Plano XY (Z = 0)"
    e = S.esboco_do_modelo(m)
    nome = ES.novo(e, xy)
    P = [(0, 0), (L, 0), (L, B), (0, B)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), xy)
    ES.marcar(e, nome, xy)
    CH.nova(e, nome, 8.0, "A36", carga={"padrao": "DEAD", "dir": "Gravidade (−Z)", "q": Q})
    CH.reconstruir(m)
    centro = MD.adicionar_no(m, L / 2, B / 2, 0.0)
    m.malha_area = 100.0
    CC.definir_modelo(m, "cascas")
    s3 = float(m.secoes[s]["t3"])
    return m, centro, np.array([L / 2, 0.0, -s3 + float(m.secoes[s]["tf"]) / 2])


def _medir(U: dict, R: dict, juntas: dict, centro, ponto) -> dict:
    ids = [j for j in U if j in juntas]
    X = np.array([juntas[j] for j in ids], float)
    jm = ids[int(np.argmin(np.linalg.norm(X - ponto, axis=1)))]
    return {"U_centro": U[centro][2], "U_mesa": U[jm][2], "no_mesa": jm,
            "Umax": float(max(abs(x) for u in U.values() for x in u)),
            "R": [float(sum(r[i] for r in R.values())) for i in range(3)]}


def openfrim(pasta: Path) -> dict:
    from nucleo.casca_conversao import modelo_analise
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    m, centro, ponto = modelo()
    pj = Projeto.abrir(escrever_s2k(m, pasta / "of.$2k"), pasta / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    ma, mp = modelo_analise(pj), pj.mapa("DEAD")
    U = {int(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")]
         for x in tabela_deslocamentos(ma, mp, r.final, "DEAD")}
    R = {str(x["Joint"]): [float(x[c]) * 1e3 for c in ("F1", "F2", "F3")]
         for x in tabela_reacoes(ma, mp, r.final, "DEAD")}
    return _medir(U, R, ma.juntas, centro, ponto)


def explodir(mc) -> None:
    """Chapa → uma área por elemento da malha do programa (os mesmos nós), com a carga de área."""
    from nucleo import areas as AR
    from nucleo.sap.areas_sap import _tipo_area
    from nucleo.sap.chapas_sap import malhas_areas
    ks = [k for k, a in mc.areas.items() if a.get("chapa")]
    malhas, _ = malhas_areas(mc, float(mc.malha_area), lambda a: _tipo_area(mc, a))
    ids = list(mc.juntas)
    X = np.array([mc.juntas[j] for j in ids], float)
    for k in ks:
        a = mc.areas.pop(k)
        nos = []
        for p in malhas[k]["pts"]:
            d = np.linalg.norm(X - p, axis=1)
            i = int(np.argmin(d))
            if d[i] <= 0.5:
                nos.append(ids[i])
            else:
                j = max(mc.juntas) + 1
                mc.juntas[j] = np.asarray(p, float)
                ids.append(j)
                X = np.vstack([X, p])
                nos.append(j)
        novas = []
        for el in malhas[k]["elem"]:
            q = list(dict.fromkeys(nos[i] for i in el))
            n = max(mc.areas) + 1
            mc.areas[n] = {"nos": q, "secao": a["secao"]}
            novas.append(n)
        for p in mc.padroes.values():
            for ca in [x for x in p.areas if x.area == k]:
                p.areas.remove(ca)
                p.areas += [AR.CargaArea(n, ca.direcao, ca.q) for n in novas]
    mc.esboco["chapas"] = []


def sap(pasta: Path) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes import bateria_sap_casca2 as B2
    from testes import sap_rodar_norma as R
    if not getattr(R.validar, "casca2", False):
        R.validar = B2._validar(R.validar)
        R.validar.casca2 = True
    m, centro, ponto = modelo()
    mc = B2.aranha(m)
    explodir(mc)
    for x in ("casca_mapa", "avisos_casca", "casca_convertido"):
        mc.__dict__.pop(x, None)
    s2k = escrever_s2k(mc, pasta / "sap.$2k", limpo=True)
    T = R.rodar(s2k, pasta / "sap.json", "nenhum", "ASD", "DEAD")
    U = {B2._no(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")] for x in T["DESLOC"]}
    Rr = {str(B2._no(x["Joint"])): [float(x[c]) for c in ("F1", "F2", "F3")] for x in T["REACOES"]}
    out = _medir({k: v for k, v in U.items() if isinstance(k, int)}, Rr, mc.juntas, centro, ponto)
    out["LOG"] = T.get("LOG", [])
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        res = {"chapa_vigas": {"OF": openfrim(Path(tmp)), "SAP": sap(Path(tmp))}}
    print(res, flush=True)
    saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
