"""RESULTADOS da memória (saíram de gerar.py, 21/dez): deslocamentos e flechas, esforços, tensões e reações. O nível
de detalhe escolhido no relatório vale aqui: "todos" = uma linha por combinação (como antes); "pior" = só a
combinação que governa cada tabela."""
from __future__ import annotations

import numpy as np

from nucleo.memoria import br
from nucleo.relatorio_analise import tem as _tem
from nucleo.memoria_calculo import flecha_secao as FS, opcoes as OP
from nucleo.passo.base import _n


def _so(res: list[dict], pior: bool, *governam) -> list[dict]:
    """As linhas da tabela: todas, ou (pior) só as combinações que governam (sem repetir, na ordem de res)."""
    if not pior:
        return res
    ids = {id(x) for x in governam if x is not None}
    return [x for x in res if id(x) in ids]


def _maior(res, chave):
    return max((x for x in res if chave(x) is not None), key=chave, default=None)


def escrever(doc, num, proj, res: list[dict], rods: dict, dados: dict, figuras: dict, analise, conteudo):
    """Escreve os resultados escolhidos; devolve (flecha, pior_t) para a conclusão."""
    flecha = pior_t = None
    pior = OP.valor(dados, "nivel") == "pior"
    geo = "geometria deformada" if OP.valor(dados, "deformada_fig") else "geometria indeformada"
    if _tem(conteudo, "desloc"):
        doc.titulo(num.sub("Deslocamentos"), 2)
        pior_d = _maior(res, lambda x: x["desloc"]["total"] if x.get("desloc") else None)
        lin = [[x["combo"], x["analise"], x["desloc"]["junta"], br(x["desloc"]["U1"]), br(x["desloc"]["U2"]),
                br(x["desloc"]["U3"]), br(x["desloc"]["total"])] for x in _so(res, pior, pior_d) if x.get("desloc")]
        doc.tabela("Deslocamento máximo (combinação que governa, mm)" if pior else       # frases inteiras: o
                   "Deslocamento máximo de cada combinação (mm)",                       # pedaço não traduzia
                   ["Comb.", "Análise", "Nó", "U1", "U2", "U3", "|U|"], lin)
        if pior_d:
            doc.figura(figuras.get(f"Deformada:{pior_d['combo']}"),
                       f"Deslocamento (mm) — {geo} — {pior_d['combo']} (maior deslocamento)")
        if OP.verif(dados, "flechas"):
            doc.titulo(num.sub("Verificação de deformação"), 2)
            flecha = FS.secao(doc, proj, rods, dados, figuras, analise)

    if _tem(conteudo, "esforcos"):
        doc.titulo(num.sub("Esforços"), 2)
        ks = ("P", "V2", "V3", "T", "M2", "M3")
        gov = [_maior(res, lambda x, k=k: abs(x["esforcos"][k]["valor"]) if k in x.get("esforcos", {}) else None)
               for k in ks]
        lin = []
        for x in _so(res, pior, *gov):
            e = x.get("esforcos", {})
            lin.append([x["combo"]] + [f"{br(abs(e[k]['valor']), 2)} (b{e[k]['barra']})" if k in e else "–"
                                       for k in ks])
        doc.tabela("Esforços máximos (valor absoluto e barra) — kN e kN·m", ["Comb.", *ks], lin, fonte=7)
        pior_m = gov[-1]
        if pior_m:
            for v in ("Esforço M3", "Esforço P", "Esforço V2"):
                doc.figura(figuras.get(f"{v}:{pior_m['combo']}"), f"{v} — {pior_m['combo']}")

    if _tem(conteudo, "tensoes"):
        pior_t = _tensoes(doc, num, res, figuras, pior)

    if _tem(conteudo, "reacoes"):
        _reacoes(doc, num, proj, rods, dados, figuras, pior)
    return flecha, pior_t


def _tensoes(doc, num, res, figuras, pior: bool):
    doc.titulo(num.sub("Tensões"), 2)
    doc.par("Tensão normal na fibra mais solicitada e tensão equivalente de von Mises, estimadas pelos esforços e "
            "pelas propriedades da seção (como o \"Frame stresses\" do SAP2000):")
    doc.eq("sigma = P/A + M.3/S.33 + M.2/S.22", "  (valores absolutos)")
    doc.eq("sigma.vM = sqrt(sigma^2 + 3*tau^2)")
    doc.eq("tau = V/A.v + T*t/J", "  (V/Av = maior entre as direções 2 e 3)")
    pior_t = _maior(res, lambda x: x["tensoes"]["von_mises"]["valor"] if "von_mises" in x.get("tensoes", {})
                    else None)
    lin = []
    for x in _so(res, pior, pior_t):
        t_ = x.get("tensoes", {})
        c_ = x.get("critica")
        lin.append([x["combo"]] + [f"{br(t_[k]['valor'], 1)} (b{t_[k]['barra']})" if k in t_ else "–"
                                   for k in ("normal", "von_mises")]
                   + [br(c_["fy"], 0) if c_ and c_.get("fy") else "–",
                      br(c_["sigma"] / c_["fy"], 3) if c_ and c_.get("fy") else "–"])
    doc.tabela("Tensões máximas (MPa)", ["Comb.", "σ normal", "von Mises", "fy", "σ/fy"], lin)
    if pior_t:
        doc.figura(figuras.get(f"Tensão de von Mises:{pior_t['combo']}"), f"Tensão de von Mises — {pior_t['combo']}")
        c_ = pior_t.get("critica")
        if c_ and c_.get("fy"):
            doc.par(f"Barra mais solicitada: {c_['barra']} ({c_['secao']}), {pior_t['combo']}, estação "
                    f"{br(c_['estacao'], 0)} mm:")
            doc.eq(f"sigma = {_n(abs(c_['P']), 2)}*1000/{_n(c_['A'], 1)} + {_n(abs(c_['M3']), 3)}*10^6/"
                   f"{_n(c_['S33'], 0)} + {_n(abs(c_['M2']), 3)}*10^6/{_n(c_['S22'] or 1, 0)} = "
                   f"{_n(c_['sigma'], 1)}'MPa")
            ok = c_["sigma"] <= c_["fy"]
            doc.eq(f"sigma/f.y = {_n(c_['sigma'], 1)}/{_n(c_['fy'], 1)} = {_n(c_['sigma'] / c_['fy'], 3)}",
                   "  → abaixo do escoamento" if ok else "  → acima do escoamento")
    return pior_t


def _reacoes(doc, num, proj, rods, dados, figuras, pior: bool):
    doc.titulo(num.sub("Reações de apoio"), 2)
    por_combo = {c: proj.reacoes(rod) for c, rod in rods.items() if rod.passos[-1].desloc is not None}
    if pior and por_combo:                       # a combinação com a maior reação vertical (em módulo)
        c0 = max(por_combo, key=lambda c: max((abs(r["F3"]) for r in por_combo[c]), default=0.0))
        por_combo_tab = {c0: por_combo[c0]}
    else:
        por_combo_tab = por_combo
    lin = [[r_["Joint"], c] + [br(r_[k], 2) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
           for c, rs in por_combo_tab.items() for r_ in rs]
    if not lin:
        return
    doc.figura(figuras.get("reacoes"), "Apoios — número dos nós da tabela de reações")
    doc.tabela("Reações de apoio (kN, kN·m)" + (" — combinação com a maior reação vertical" if pior else ""),
               ["Nó", "Comb.", "F1", "F2", "F3", "M1", "M2", "M3"], lin, fonte=7)
    if not OP.on(dados, "env_reacoes"):
        return
    env_r = {}
    for rs in por_combo.values():
        for r_ in rs:
            e_ = env_r.setdefault(r_["Joint"], {k: [np.inf, -np.inf] for k in ("F1", "F2", "F3")})
            for k in e_:
                e_[k][0], e_[k][1] = min(e_[k][0], r_[k]), max(e_[k][1], r_[k])
    doc.tabela("Envoltória das reações (mín. / máx., kN)", ["Nó", "F1", "F2", "F3"],
               [[j] + [f"{br(v[k][0], 2)} / {br(v[k][1], 2)}" for k in ("F1", "F2", "F3")]
                for j, v in sorted(env_r.items())])
