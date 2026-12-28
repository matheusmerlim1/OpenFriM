"""Detalhes da verificação de UMA barra (janela "Detalhes da verificação…", como o Steel Design Details do SAP2000):
perfil, material, nº de tubos, comprimento e as parcelas da razão (nucleo.detalhes_verificacao) pela norma de
barras, pela equação (9) da EN 12811-1 (tubo de andaime) e das abraçadeiras ligadas a ela; e a razão de cada
combinação (refeita só para esta barra, com as rodadas já feitas), para ver qual governa."""
from __future__ import annotations

import numpy as np

from nucleo import detalhes_verificacao as DV
from nucleo.normas import NORMAS, opcoes_do_modelo
from nucleo.normas.aisc360_16 import Secao


def info_secao(m, f: int) -> dict:
    """{barra, secao, material, forma, tubos, L (mm), i, j} da barra."""
    b = m.barras[f]
    s = m.secoes.get(b["secao"], {})
    L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
    return {"barra": f, "secao": b["secao"], "material": s.get("Material", ""), "forma": str(s.get("Shape", "")),
            "tubos": max(1, int(s.get("Tubos", 1) or 1)), "L": L, "i": b["i"], "j": b["j"]}


def _sec_mat(m, f: int, x: float = 0.0, nome: str | None = None):
    """(Secao, E, nu, Fy) da barra, ou (None, None, None, None) se a seção não é verificável; seção não prismática:
    a do ponto x (mm) da barra (nucleo.normas.nao_prismatica); nome: a seção verificada (lista Auto Select)."""
    nome = nome if nome in m.secoes else m.barras[f]["secao"]
    s = m.secoes.get(nome)
    mat = m.materiais.get((s or {}).get("Material"), {})
    try:
        if (s or {}).get("np"):
            from nucleo.normas import nao_prismatica as NP
            mat = NP.material(m, s)
            return NP.secao_norma(m.secoes, s, info_secao(m, f)["L"], x), mat["E"], mat.get("nu", 0.3), mat["Fy"]
        from nucleo.sap.props_sap import de_projeto
        return Secao.do_sap(de_projeto(s, nome)), mat["E"], mat.get("nu", 0.3), mat["Fy"]
    except (KeyError, TypeError):
        return None, None, None, None


def _estacao(r: dict) -> dict:
    return {"x": r["Station"], "P": r["P"] * 1e3, "V2": r["V2"] * 1e3, "V3": r["V3"] * 1e3, "T": r["T"] * 1e6,
            "M2": r["M2"] * 1e6, "M3": r["M3"] * 1e6}


def _tabela_guardada(proj, rod) -> bool:
    """A tabela de esforços do último passo já está guardada na rodada (projeto_rodadas.esforcos_guardados)?"""
    g = rod.__dict__.get("_esforcos", {}).get(-1)
    return g is not None and g[0] is proj.mapa(rod.combo) and g[1] is rod.passos[-1]


def _faixa_colunas(proj, rod, f: int, fr, cols) -> list[dict] | None:
    """As estações da barra f pelas colunas (as linhas de saida_sap.tabela_esforcos: Station = o mesmo item da lista
    de estações, P… = o mesmo np.float64); None = barras fora de ordem (vale o índice de antes)."""
    h = rod.__dict__.get("_faixas_col")
    if h is None or h[0] is not fr:                     # 1× por rodada (as colunas são da mesma malha)
        from nucleo.saida_sap import _estrutura
        xs = _estrutura(proj.sap, proj.mapa(rod.combo))["x"]
        h = rod.__dict__["_faixas_col"] = (fr, len(fr) == len(xs) and bool((np.diff(fr) >= 0).all()), xs)
    if not h[1]:
        return None
    a, b = (int(np.searchsorted(fr, f, side=s)) for s in ("left", "right"))
    xs, P, V2, V3, T, M2, M3 = h[2], cols["P"], cols["V2"], cols["V3"], cols["T"], cols["M2"], cols["M3"]
    return [{"x": xs[k], "P": P[k] * 1e3, "V2": V2[k] * 1e3, "V3": V3[k] * 1e3, "T": T[k] * 1e6,
             "M2": M2[k] * 1e6, "M3": M3[k] * 1e6} for k in range(a, b)]


def estacoes_por_barra(proj, rod) -> dict:
    """{barra: [estações]} da rodada, montado UMA vez e guardado na rodada enquanto a tabela de esforços guardada
    (projeto_rodadas.esforcos_guardados) for a mesma. Antes cada barra filtrava a tabela inteira: o diagnóstico
    (cortante de todas as barras) ficava quadrático — 18 s no andaime de 4 391 barras (18/dez)."""
    from nucleo.projeto_rodadas import esforcos_guardados
    from nucleo.saida_sap import tabela_esforcos
    tab = esforcos_guardados(proj, rod, -1, tabela_esforcos, copiar=False)
    g = rod.__dict__.get("_estacoes")
    if g is None or g[0] is not tab:
        idx: dict = {}
        for r in tab:
            idx.setdefault(r["Frame"], []).append(_estacao(r))
        g = rod.__dict__["_estacoes"] = (tab, idx)
    return g[1]


def estacoes_barra(proj, f: int, rod) -> list[dict]:
    """Estações da barra numa rodada, em N e N·mm (a entrada das funções de norma, como Projeto.verificar_aisc).
    Cópias (quem chama pode mexer) do índice estacoes_por_barra — ou, sem o índice montado, só as linhas da barra
    (18/dez: o diagnóstico de 2 barras montava o índice de todas, ~1 s no modelo grande): a tabela tem as barras em
    ordem crescente e as estações de cada uma juntas, então a faixa sai por busca binária; as mesmas linhas, na
    mesma ordem. r45: sem a tabela de esforços já guardada na rodada, as linhas saem das colunas (numpy,
    abracadeiras_lote.colunas) — a tabela de dicts não é montada nem fica presa na rodada só para isto (~120 MB
    no relatório do andaime: o diagnóstico pedia as barras de cada combinação); os mesmos valores e tipos."""
    g = rod.__dict__.get("_estacoes")
    if g is None:
        from nucleo.abracadeiras_lote import colunas
        fr, _x, cols = colunas(proj, rod)
        if not _tabela_guardada(proj, rod):
            linhas = _faixa_colunas(proj, rod, f, fr, cols)
            if linhas is not None:
                return linhas
        from nucleo.projeto_rodadas import esforcos_guardados
        from nucleo.saida_sap import tabela_esforcos
        tab = esforcos_guardados(proj, rod, -1, tabela_esforcos, copiar=False)
        h = rod.__dict__.get("_faixas")
        if h is None or h[0] is not tab or h[1] is not fr:          # em ordem e do tamanho da tabela? (uma vez)
            h = rod.__dict__["_faixas"] = (tab, fr, len(fr) == len(tab) and bool((np.diff(fr) >= 0).all()))
        if h[2]:
            a, b = (int(np.searchsorted(fr, f, side=s)) for s in ("left", "right"))
            if all(tab[k]["Frame"] == f for k in range(a, b)):
                return [_estacao(tab[k]) for k in range(a, b)]
    return [dict(p) for p in estacoes_por_barra(proj, rod).get(f, ())]


def por_combo(proj, f: int, r: dict, analise: str = "1a") -> list[dict]:
    """[{combo, razao, eq, estacao, parcelas}] — a mesma norma/método de r, cada combinação sozinha (só as que já
    têm rodada: não roda nada)."""
    norma, metodo = r.get("norma"), r.get("metodo")
    if norma not in NORMAS:
        return []
    m = proj.sap
    sec, E, nu, Fy = _sec_mat(m, f, nome=r.get("secao"))
    if sec is None:
        return []
    from dataclasses import replace
    from nucleo.passo_a_passo import fatores_barra
    k = fatores_barra(proj, f, norma)                # destravados (× K na ASD 89/API), os mesmos da verificação
    sec = replace(sec, kx=k[0], ky=k[1], kz=k[2])
    func, opc, L = NORMAS[norma]["func"], opcoes_do_modelo(m), r.get("L") or info_secao(m, f)["L"]
    out = []
    for c in proj.combos_aco():
        rod = proj.rodadas.get((c, analise))
        if rod is None:
            continue
        pts = estacoes_barra(proj, f, rod)
        if not pts:
            continue
        if m.secoes[m.barras[f]["secao"]].get("np"):      # não prismática: seção por estação (erros-38)
            from nucleo.normas import nao_prismatica as NP
            rc = NP.resultado(*NP.verificar_barra(m.secoes, m.secoes[m.barras[f]["secao"]], E, nu, Fy, L, {c: pts},
                                                  k, func, metodo, opc), L=L, norma=norma, metodo=metodo)
            sec_c = _sec_mat(m, f, rc["estacao"])[0]
            out.append({**rc, "razao": float(rc["razao"]), "parcelas": DV.parcelas_norma(rc, sec_c, E, Fy)})
            continue
        res = func(sec, E, nu, Fy, L, {c: pts}, metodo, **opc)
        rc = {"razao": res.razao, "eq": res.tipo, "combo": c, "estacao": res.estacao, "detalhes": res.detalhes,
              "L": L, "norma": norma, "metodo": metodo}
        rc["razao"] = float(rc["razao"])
        out.append({**rc, "parcelas": DV.parcelas_norma(rc, sec, E, Fy)})
    return out


def detalhes(proj, f: int, aisc: dict | None = None, abrac_res: dict | None = None, combos: bool = True) -> dict:
    """Tudo o que a janela mostra para a barra f: {"info", "norma": {resultado, parcelas, combos} | None,
    "tubo": {resultado, parcelas} | None, "abracadeiras": [{resultado, parcelas}]}."""
    m = proj.sap
    out = {"info": info_secao(m, f), "norma": None, "tubo": None, "abracadeiras": []}
    r = (aisc or {}).get(f)
    from nucleo.concreto import detalhes as DC
    if r and DC.e_concreto(r):                           # barra de concreto: parcelas próprias (22/dez)
        out["norma"] = {"resultado": r, "parcelas": DC.parcelas(r), "combos": []}
    elif r:
        sec, E, _, Fy = _sec_mat(m, f, r.get("estacao") or 0.0, r.get("secao"))
        out["norma"] = {"resultado": r, "parcelas": DV.parcelas_norma(r, sec, E, Fy),
                        "combos": por_combo(proj, f, r) if combos else []}
    te = (abrac_res or {}).get("tubos_en") or {}
    x = next((t for t in te.get("tubos", []) if t["barra"] == f), None)
    if x:
        out["tubo"] = {"resultado": x, "parcelas": DV.parcelas_tubo(x, te.get("gama_f"))}
    out["abracadeiras"] = [{"resultado": a, "parcelas": DV.parcelas_abracadeira(a)}
                           for a in DV.abracadeiras_da_barra(m, f, abrac_res)]
    return out


def tem_detalhes(proj, f: int, aisc: dict | None = None, abrac_res: dict | None = None) -> bool:
    """A barra tem algum resultado de verificação para detalhar."""
    if proj is None or f is None or f not in proj.sap.barras:
        return False
    if f in (aisc or {}):
        return True
    te = (abrac_res or {}).get("tubos_en") or {}
    return any(t["barra"] == f for t in te.get("tubos", [])) or bool(DV.abracadeiras_da_barra(proj.sap, f, abrac_res))
