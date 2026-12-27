"""Bateria OpenFriM × SAP2000 (casca-2, 27/dez): as CASCAS geradas automaticamente a partir dos perfis
(nucleo/casca_conversao) no SAP2000 26 — W200X26.6, C200X17.1, tubo retangular 150 × 100 × 6,4 e tubo circular
168,3 × 7,11, cada um como viga biapoiada (6 m, 5 N/mm para baixo) e como balanço (3 m, 1 kN para baixo na ponta).

O SAP2000 recebe o MESMO modelo convertido (áreas de casca, nós da malha, forças nos nós) por arquivo .$2k (áreas
já aceitas pelo SAP2000 desde erros-15). O corpo rígido da ponta (Body do SAP2000, ainda não gravado no .$2k pelo
programa) vira uma "aranha" de barras muito rígidas da junta a cada nó da seção da ponta, nos dois programas — o
mesmo efeito (seção da ponta indeformável, empenamento impedido). Comparados: flecha (média dos nós da seção do
meio do vão / junta da ponta do balanço), reações (F3 e M2 de cada apoio) e tensão de von Mises de um elemento
(o de maior tensão na faixa do meio do vão / a 1/4 do engaste do balanço; no SAP2000 a média dos 4 nós do elemento
de ELEMENT STRESSES - AREA SHELLS, pedida pela OAPI). Valores em casca2_sap.json:
{caso: {"U3", "R": {junta: [F3, M2]}, "area", "VM", "OF": os mesmos do programa}} (N, mm, MPa).

    python -P -m testes.bateria_sap_casca2 <saida.json> [caso,…]   (SAP2000: uma instância própria oculta por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

SECOES = ("w", "u", "box", "tubo")
CASOS = tuple(f"{s}_{a}" for s in SECOES for a in ("bi", "bal"))


def secao(m, s: str) -> str:
    from nucleo.edicao.secoes import secao_para, secao_parametrica
    if s == "box":
        m.secoes["BOX"] = secao_parametrica("BOX", "Box", "A36", 150.0, 100.0, 6.4, 6.4)
        return "BOX"
    if s == "tubo":
        m.secoes["TUBO"] = secao_parametrica("TUBO", "Pipe", "A36", 168.3, tw=7.11)
        return "TUBO"
    return secao_para(m, "W200X26.6" if s == "w" else "C200X17.1", "A36")


def viga(caso: str):
    """(modelo em barras, barra, junta i, junta j) do caso."""
    from nucleo import modelador as MD
    s, apoio = caso.split("_")
    m = MD.novo_modelo()
    sec = secao(m, s)
    L = 6000.0 if apoio == "bi" else 3000.0
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, L, 0, 0)
    f = MD.adicionar_barra(m, a, b, sec)
    m.padroes["DEAD"].peso_proprio = 0.0
    if apoio == "bi":
        MD.definir_apoio(m, a, (True, True, True, True, False, False))
        MD.definir_apoio(m, b, (False, True, True, True, False, False))
        MD.carga_distribuida(m, "DEAD", f, "Gravity", 5.0)
    else:
        MD.definir_apoio(m, a, (True,) * 6)
        MD.carga_nodal(m, "DEAD", b, [0, 0, -1000.0, 0, 0, 0])
    return m, f, a, b


def modelo(caso: str):
    """(modelo em barras do caso, cópia convertida com a aranha rígida em BARRAS para o SAP2000, nós de medida,
    áreas candidatas à tensão). A numeração de nós e áreas é a da conversão (a mesma da análise em CASCAS)."""
    m, f, a, b = viga(caso)
    mc = aranha(m)
    mp = mc.casca_mapa[f]
    J, n = mp["juntas"], len(mp["x"]) - 1
    k = n // 2 if caso.endswith("_bi") else n // 4
    medida = [int(j) for j in J[n // 2] if j in mc.juntas] if caso.endswith("_bi") else [b]
    alvo = {int(j) for j in J[k]} | {int(j) for j in J[k + 1]}
    areas = [q for q, x in mc.areas.items() if x.get("perfil") and set(x["nos"]) <= alvo]
    for x in ("casca_mapa", "avisos_casca", "casca_convertido"):
        mc.__dict__.pop(x, None)
    return m, mc, medida, areas


def aranha(m):
    """A cópia convertida em cascas de m com o corpo rígido de cada ponta trocado pela aranha de barras rígidas
    (o .$2k que vai ao SAP2000; casca_mapa fica para achar nós e áreas)."""
    from nucleo import casca_config as CC
    from nucleo import casca_conversao as CV
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_parametrica
    mc = CV.converter(m)
    CC.definir_modelo(mc, "barras")                  # o .$2k é o modelo já convertido: nada a converter de novo
    mc.secoes["RIGIDO"] = secao_parametrica("RIGIDO", "Box", "A36", 300.0, 300.0, 60.0, 60.0)
    for k in [k for k, x in mc.areas.items() if x["secao"] == "CORPO_CASCA"]:
        jt, *nos = mc.areas.pop(k)["nos"]
        for n in nos:
            if np.linalg.norm(mc.juntas[n] - mc.juntas[jt]) < 1e-6:     # nó da seção no próprio eixo: é a junta
                for x in mc.areas.values():
                    x["nos"] = [jt if q == n else q for q in x["nos"]]
                for p in mc.padroes.values():
                    p.nos = [(jt if q == n else q, F) for q, F in p.nos]
                del mc.juntas[n]
            else:
                MD.adicionar_barra(mc, jt, n, "RIGIDO")
    mc.secoes_area.pop("CORPO_CASCA", None)
    return mc


def openfrim(caso: str, pasta: Path) -> dict:
    """O programa na análise em CASCAS do modelo em barras (corpo rígido nas pontas, giro normal relativo):
    flecha, reações, área de maior von Mises da faixa e a tensão dela. (O modelo com a aranha lido em BARRAS não
    serve de comparação: lá a mola do giro normal das áreas é presa ao chão e o balanço de tubo perde 14 % do
    momento de engaste.)"""
    from nucleo import casca_config as CC
    from nucleo.casca_conversao import modelo_analise
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    m, mc, medida, areas = modelo(caso)
    CC.definir_modelo(m, "cascas")
    pj = Projeto.abrir(escrever_s2k(m, pasta / f"{caso}.$2k"), pasta / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    ma, mp = modelo_analise(pj), pj.mapa("DEAD")
    u = {int(x["Joint"]): float(x["U3"]) for x in tabela_deslocamentos(ma, mp, r.final, "DEAD")}
    R = {str(x["Joint"]): [float(x["F3"]) * 1e3, float(x["M2"]) * 1e6]
         for x in tabela_reacoes(pj.sap, mp, r.final, "DEAD")}
    cs = pj.cascas("DEAD", r)
    vm = {int(a): float(v) for a, v in zip(cs["area"], cs["vm"])}
    area = max(areas, key=lambda q: vm[q])
    limpo = escrever_s2k(mc, pasta / f"{caso}_sap.$2k", limpo=True)          # o do SAP2000: sem tabelas próprias
    empate = sorted(int(q) for q in areas if vm[q] >= vm[area] * (1 - 1e-6))     # simétricas (mesma tensão)
    return {"U3": float(np.mean([u[j] for j in medida])), "R": R, "area": int(area), "VM": vm[area], "empate": empate,
            "s2k": str(limpo), "medida": medida}


AVISO_AREAS = "área(s) com seção de casca/membrana: entram só como peso"


def _validar(orig):
    """O validar do runner sem o aviso da LEITURA do programa de áreas sem as tabelas próprias (no .$2k limpo o
    programa as leria só como peso; no SAP2000 são cascas de verdade, que é o que se quer comparar)."""
    def v(s2k, liberar=()):
        r = orig(s2k, liberar)
        r["erros"] = [e for e in r["erros"] if AVISO_AREAS not in e]
        return r
    return v


def _no(v) -> int | str:
    """Nome de nó/área das tabelas do SAP2000 (1.0, "1", "~3") → int quando é número."""
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return str(v)


def vm_sap(linhas: list[dict], area: int) -> float:
    """von Mises do centro do elemento no SAP2000: a média dos nós, a pior face."""
    ls = [x for x in linhas if _no(x.get("Area")) == int(area)]
    return max(float(np.mean([float(x[c]) for x in ls])) for c in ("SVMTop", "SVMBot"))


def sap(caso: str, pasta: Path) -> dict:
    from testes import sap_rodar_norma as R
    of = openfrim(caso, pasta)
    if not getattr(R.validar, "casca2", False):
        R.validar = _validar(R.validar)
        R.validar.casca2 = True
    ops = json.dumps({"tabelas": {"ELEMENT STRESSES - AREA SHELLS": {"Area": [of["area"]]}}})
    T = R.rodar(of["s2k"], pasta / f"{caso}_sap.json", "nenhum", "ASD", "DEAD", oapi=ops)
    u = {_no(x["Joint"]): float(x["U3"]) for x in T["DESLOC"]}
    rea = {str(_no(x["Joint"])): [float(x["F3"]), float(x["M2"])] for x in T["REACOES"]}
    return {"U3": float(np.mean([u[j] for j in of["medida"]])), "R": rea, "area": of["area"],
            "VM": vm_sap(T["ELEMENT STRESSES - AREA SHELLS"], of["area"]), "LOG": T.get("LOG", []),
            "OF": {"U3": of["U3"], "R": of["R"], "VM": of["VM"]}}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    casos = sys.argv[2].split(",") if len(sys.argv) > 2 else CASOS
    out = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for c in casos:
        with tempfile.TemporaryDirectory() as tmp:
            out[c] = sap(c, Path(tmp))
            print(c, {k: v for k, v in out[c].items() if k != "LOG"}, flush=True)
        saida.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
