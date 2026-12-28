"""Verificação da barra com lista de seleção automática (Auto Select do SAP2000, nucleo/sap/auto_select), erros-38.

Como o Steel Frame Design do SAP2000 26 (medido em testes/bateria_sap_erros38 "auto_*", lista W200X26.6,
W250X32.7, W200X35.9 também na ordem inversa): com os esforços da análise (feita com a seção AnalSect), as seções
da lista em ordem de PESO por comprimento; a escolhida é a mais leve com razão ≤ limite (StressRatioLim das
preferências; 0,95, o padrão do SAP2000) e, se nenhuma passa, a mais pesada. A razão (PMM e cortante) e os
detalhes saem com a seção escolhida; o resultado leva "auto" (a lista) e "secao_analise"."""
from __future__ import annotations

from dataclasses import replace

LIMITE = 0.95


def limite(sap) -> float:
    p = getattr(sap, "preferencias_aco", None) or {}
    for k in ("SRatioLimit", "StressRatioLim", "SRatioLim"):
        try:
            if float(p.get(k) or 0) > 0:
                return float(p[k])
        except (TypeError, ValueError):
            continue
    return LIMITE


def candidatas(sap, lista: str) -> list[str]:
    """Seções da lista da mais leve à mais pesada (peso por comprimento = A·γ; empate: a ordem da lista)."""
    ss = sap.listas_auto.get(lista) or []
    peso = {s: float(sap.secoes[s]["Area"]) * float(sap.materiais[sap.secoes[s]["Material"]].get("gama", 1.0) or 1.0)
            for s in ss}
    return sorted(ss, key=lambda s: peso[s])


def escolher(sap, out: dict, itens: list, dados: list, norma: str, metodo, opc: dict) -> None:
    """Troca em `out` o resultado das barras com lista pelo da seção escolhida."""
    from . import NORMAS
    from .aisc360_16 import Secao
    from .lote import _cortante, verificar
    from ..sap.props_sap import de_projeto
    listas = getattr(sap, "listas_auto", None) or {}
    func = NORMAS[norma]["func"]
    preparar, razoes = NORMAS[norma].get("lote", (None, None))
    lim = limite(sap)
    for sec, _, _, _, L, f in itens:
        lista = sap.barras[f].get("auto")
        if lista not in listas or f not in out:
            continue
        esc = None
        for nm in candidatas(sap, lista):
            s = sap.secoes[nm]
            mat = sap.materiais[s["Material"]]
            sc = replace(Secao.do_sap(de_projeto(s, nm)), kx=sec.kx, ky=sec.ky, kz=sec.kz, cb_fixo=sec.cb_fixo,
                         xl_cb=sec.xl_cb, cm_fixo=sec.cm_fixo, cap_fixo=sec.cap_fixo, k2=sec.k2,
                         fu_an=sec.fu_an)
            it = (sc, mat["E"], mat["nu"], mat["Fy"], L, f)
            r = verificar(func, preparar, razoes, [it], dados, metodo, opc)[0]
            o = {f: {**out[f], "secao": nm, "razao": r.razao, "eq": r.tipo, "combo": r.combo, "estacao": r.estacao,
                     "detalhes": r.detalhes}}
            if norma.startswith("AISC 360"):
                _cortante(o, [it], dados, metodo)
            esc = o[f]
            if esc["razao"] <= lim:
                break
        if esc is not None:
            out[f] = {**esc, "auto": lista, "secao_analise": sap.barras[f]["secao"]}
