"""Links do modelo SAP2000 na malha de análise (nucleo.sap.mastan.montar_mastan): quais viram barra, vínculo de
comprimento nulo parcial ou nós unidos, e os avisos do que o solver aproxima. Saiu de nucleo/sap/mastan.py (rodada 41
de tempo, organização: o módulo estava com 400 linhas), sem mudar nada."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import _GDL_NULO_MASTAN
from nucleo.sap.modelo_sap import LINK_NULO, ModeloSAP


def _links_para_analise(m: ModeloSAP, molas=()):
    """Links → (com comprimento [(nº, 6 bool)], comprimento nulo parcial [(nº, 6 bool MASTAN2)], pares a unir,
    avisos). Ligado = fixo ou com rigidez (rigidez finita vira rígida, menos no link até o chão — molas, os nºs dos
    links de nucleo/links_mola, que ficam fora daqui)."""
    barra, vinc, unir, avisos = [], [], [], []

    def aviso(t):
        if t not in avisos:
            avisos.append(t)
    for k, lk in sorted(m.links.items()):
        if lk["i"] not in m.juntas or lk["j"] not in m.juntas or k in molas:
            continue
        pr = m.props_link.get(lk.get("prop")) or {"tipo": "Linear", "gdl": [True] * 6}
        nome = m.nome_link(k)
        if lk.get("cinta") and np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]]) >= LINK_NULO:
            continue                                     # cinta: barra própria (nucleo/cintas.montar)
        if any(v is not None and v is not True for v in pr["gdl"]):
            aviso(f"link {nome} ({lk.get('prop')}): rigidez finita tratada como rígida (o solver não tem mola)")
        if pr.get("tipo") == "Gap":
            aviso(f"link {nome} ({lk.get('prop')}): gap tratado como fechado (link linear)")
        g = [v is not None for v in pr["gdl"]]
        if not any(g):
            aviso(f"link {nome}: nenhum grau de liberdade ligado — ignorado")
            continue
        L = float(np.linalg.norm(m.juntas[lk["j"]] - m.juntas[lk["i"]]))
        if L < LINK_NULO:
            if all(g):
                unir.append((lk["i"], lk["j"]))
                continue
            if lk.get("ang") and (len(set(g[:3])) > 1 or len(set(g[3:])) > 1):
                aviso(f"link {nome}: ângulo dos eixos locais ignorado no link de comprimento nulo")
            vm = [False] * 6
            for gs, gm in enumerate(_GDL_NULO_MASTAN):
                vm[gm] = g[gs]
            vinc.append((k, tuple(vm)))
        else:
            if not all(g[:4]):
                aviso(f"link {nome}: translação/torção livre num link com comprimento não é representada — "
                      "tratado como fixo (só R2/R3 livres viram rótula)")
            barra.append((k, g))
    return barra, vinc, unir, avisos
