"""Sugestões do diagnóstico (nucleo.diagnostico): o que fazer numa barra que não passa, com números.

- trocar o perfil pela PRÓXIMA seção da mesma família do catálogo (nucleo.edicao.secoes.catalogo) que passa com os
  mesmos esforços — refaz a verificação da norma só para a barra, em todas as combinações já rodadas;
- travar a barra no meio do comprimento (comprimento de flambagem / destravado L/2) e ver a razão que daria;
- perfil com inércia suficiente para a flecha (I necessário = I atual × flecha/limite, a flecha é ∝ 1/I);
- cortante: estimativa simples Vr/Vc com Vn = 0,6·Fy·Aw (a norma de barras do programa não soma o cortante).

Tudo é estimativa com os esforços da análise já feita: trocar perfil muda a rigidez e redistribui esforços em
estrutura hiperestática — rode a análise de novo para confirmar (o texto do diagnóstico avisa)."""
from __future__ import annotations

import numpy as np

from nucleo.detalhes_barra import _sec_mat, estacoes_barra
from nucleo.normas import NORMAS, opcoes_do_modelo

MAX_CANDIDATOS = 60                      # perfis testados por barra (os mais leves acima do atual)


def estacoes_todas(proj, f: int, analise: str = "1a", combos: list[str] | None = None) -> dict:
    """{combo: estações da barra} das combinações de aço já rodadas (não roda nada). combos = proj.combos_aco()
    já calculado (o diagnóstico chama para todas as barras)."""
    out = {}
    for c in (proj.combos_aco() if combos is None else combos):
        rod = proj.rodadas.get((c, analise))
        if rod is not None:
            pts = estacoes_barra(proj, f, rod)
            if pts:
                out[c] = pts
    return out


def razao_com(proj, f: int, r: dict, pts: dict, sec=None, L: float | None = None) -> float | None:
    """Razão da barra f pela mesma norma/método de r, com outra seção (Secao) e/ou outro comprimento L (mm)."""
    norma = r.get("norma")
    if norma not in NORMAS or not pts:
        return None
    s0, E, nu, Fy = _sec_mat(proj.sap, f)
    if s0 is None:
        return None
    sec = s0 if sec is None else sec
    L = L or r.get("L")
    try:
        res = NORMAS[norma]["func"](sec, E, nu, Fy, L, pts, r.get("metodo"), **opcoes_do_modelo(proj.sap))
    except (ValueError, ZeroDivisionError, KeyError, TypeError):
        return None
    return float(res.razao)


def _familia(proj, f: int) -> tuple[str | None, dict, list[str]]:
    """(nome do perfil no catálogo | None, seção do modelo, nomes candidatos da mesma família/forma)."""
    from nucleo.edicao.secoes import catalogo
    cat = catalogo()
    s = proj.sap.secoes.get(proj.sap.barras[f]["secao"], {})
    nome = s.get("SectionName") if s.get("SectionName") in cat else None
    if nome is None and proj.sap.barras[f]["secao"] in cat:
        nome = proj.sap.barras[f]["secao"]
    fam = cat[nome].get("familia") if nome else None
    from nucleo.edicao.constantes import FORMAS
    forma = str(s.get("Shape", ""))
    ch = (forma, fam)
    if _CANDS.get("cat") is not cat or _CANDS.get("n") != len(cat):     # catálogo novo/mudado: esquece as listas
        _CANDS.clear()
        _CANDS.update(cat=cat, n=len(cat))
    if ch not in _CANDS:                             # a mesma lista para todas as barras da família (18/dez)
        formas = {**FORMAS, "Box": "Box/Tube"}       # tubo retangular do catálogo: verificado na AISC 360 (24/dez)
        _CANDS[ch] = [k for k, p in cat.items() if "forma" in p and formas.get(p["forma"]) == forma and "A" in p
                      and (fam is None or p.get("familia") == fam)]
    return nome, s, list(_CANDS[ch])


_CANDS: dict = {}                                    # {"cat": catálogo, "n": tamanho, (forma, família): [nomes]}


def proximo_perfil(proj, f: int, r: dict, pts: dict | None = None, inercia_min: float | None = None) -> dict | None:
    """O perfil mais leve da mesma família (ou da mesma forma, se o atual não é do catálogo), mais pesado que o
    atual, que passa (razão ≤ 1) com os mesmos esforços — e, se inercia_min (mm⁴) for dado, com I33 ≥ inercia_min.
    {perfil, familia, razao, area_atual, area, acrescimo (%)} ou None."""
    from nucleo.edicao.secoes import catalogo, secao_catalogo
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.sap.props_sap import de_projeto
    pts = estacoes_todas(proj, f) if pts is None else pts
    nome, s, cands = _familia(proj, f)
    if not cands or not s.get("Area") or s.get("Concreto"):      # concreto: a saída é armadura, não perfil de aço
        return None
    cat = catalogo()
    a0 = float(s["Area"])
    acima = sorted((k for k in cands if cat[k]["A"] > a0 * 1.0001 and k != nome), key=lambda k: cat[k]["A"])
    for k in acima[:MAX_CANDIDATOS]:
        try:
            sd = secao_catalogo(k, s.get("Material", ""))
            sec = Secao.do_sap(de_projeto(sd, k))           # como o SAP2000 dimensiona o perfil trocado (r24)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        if inercia_min and float(sd.get("I33", 0.0)) < inercia_min:
            continue
        rz = razao_com(proj, f, r, pts, sec=sec) if r else 0.0
        if rz is not None and rz <= 1.0:
            return {"perfil": k, "familia": cat[k].get("familia", ""), "razao": rz, "area_atual": a0,
                    "area": float(cat[k]["A"]), "acrescimo": 100 * (cat[k]["A"] / a0 - 1)}
    return None


def travamento(proj, f: int, r: dict, pts: dict | None = None) -> dict | None:
    """Razão estimada com a barra travada no meio (L/2 para flambagem e flambagem lateral). {razao, L, L2} | None."""
    pts = estacoes_todas(proj, f) if pts is None else pts
    L = r.get("L")
    if not L or (r.get("detalhes") or {}).get("concreto"):
        return None
    rz = razao_com(proj, f, r, pts, L=L / 2)
    return None if rz is None else {"razao": rz, "L": L, "L2": L / 2}


def fator_cortante(norma: str, metodo: str) -> tuple[float, str]:
    """(multiplicador de Vn, texto) do método: φ = 0,90 (LRFD), 1/Ω = 1/1,67 (ASD), 1/γa1 (NBR), 1/γM (DNV)."""
    norma, metodo = str(norma or ""), str(metodo or "")
    if norma.startswith("NBR"):
        return 1 / 1.10, "Vn/γa1 (γa1 = 1,10)"
    if norma.startswith("DNV"):
        return 1 / 1.15, "Vn/γM (γM = 1,15)"
    if metodo == "LRFD":
        return 0.90, "φ·Vn (φ = 0,90)"
    return 1 / 1.67, "Vn/Ω (Ω = 1,67)"


def cortante(proj, f: int, pts: dict, norma: str, metodo: str) -> dict | None:
    """Estimativa Vr/Vc da barra: Vn = 0,6·Fy·Aw, Aw = área de cisalhamento (AS2 para V2, AS3 para V3).
    {razao, V (kN), Vc (kN), eixo, combo, estacao, criterio} da pior estação, ou None (sem área/material)."""
    s = proj.sap.secoes.get(proj.sap.barras[f]["secao"], {})
    mat = proj.sap.materiais.get(s.get("Material"), {})
    Fy = mat.get("Fy")
    if not Fy:
        return None
    k, crit = fator_cortante(norma, metodo)
    melhor = None
    for eixo, Aw in (("V2", s.get("AS2")), ("V3", s.get("AS3"))):
        if not Aw:
            continue
        Vc = k * 0.6 * Fy * float(Aw)                                   # N
        for c, lst in pts.items():
            for p in lst:
                rz = abs(p[eixo]) / Vc
                if melhor is None or rz > melhor["razao"]:
                    melhor = {"razao": rz, "V": abs(p[eixo]) / 1e3, "Vc": Vc / 1e3, "eixo": eixo, "combo": c,
                              "estacao": p["x"], "criterio": f"0,6·Fy·Aw → {crit}"}
    return melhor


def cortantes_acima(proj, fs: list, analise: str, combos: list[str], norma: str, metodo: str) -> dict | None:
    """{barra: cortante(...)} das barras de fs com razão Vr/Vc > 1 — a mesma conta de cortante() com
    estacoes_todas(), em lote por combinação (18/dez: ~2 s no modelo grande, barra a barra). Mesma ordem de busca
    (eixo V2, V3; combinações; estações) e a mesma estação vencedora (a 1ª da maior razão); o dict da vencedora sai
    da mesma linha da tabela. None (quem chama usa cortante()) se aparece NaN nos esforços."""
    import numpy as np

    from nucleo.abracadeiras_lote import colunas
    from nucleo.detalhes_barra import _estacao
    from nucleo.projeto_rodadas import esforcos_guardados
    from nucleo.saida_sap import tabela_esforcos
    m = proj.sap
    k, crit = fator_cortante(norma, metodo)
    fa = np.asarray(sorted(set(fs)), np.int64)
    if not len(fa):
        return {}
    vc = np.full((len(fa), 2), np.nan)
    for q, f in enumerate(fa.tolist()):
        s = m.secoes.get(m.barras[f]["secao"], {})
        Fy = m.materiais.get(s.get("Material"), {}).get("Fy")
        for e, Aw in enumerate((s.get("AS2"), s.get("AS3"))):
            if Fy and Aw:
                vc[q, e] = k * 0.6 * Fy * float(Aw)
    tem, best = np.zeros(len(fa), bool), np.zeros(len(fa))
    info: dict = {}
    for e, eixo in enumerate(("V2", "V3")):
        for c in combos:
            rod = proj.rodadas.get((c, analise))
            if rod is None:
                continue
            fr, _, cols = colunas(proj, rod)
            pos = np.minimum(np.searchsorted(fa, fr), len(fa) - 1)
            linhas = np.flatnonzero((fa[pos] == fr) & ~np.isnan(vc[pos, e]))
            if not len(linhas):
                continue
            g = pos[linhas]
            rz = np.abs(cols[eixo][linhas] * 1e3) / vc[g, e]
            if np.isnan(rz).any():
                return None
            mx = np.full(len(fa), -np.inf)
            np.maximum.at(mx, g, rz)
            pri = np.full(len(fa), len(fr))
            eq = rz == mx[g]
            np.minimum.at(pri, g[eq], linhas[eq])
            presente = pri < len(fr)
            upd = presente & (~tem | (mx > best))
            for q in np.flatnonzero(upd).tolist():
                info[q] = (c, eixo, int(pri[q]), float(vc[q, e]))
            best = np.where(upd, mx, best)
            tem |= presente
    out = {}
    for q in np.flatnonzero(tem & (best > 1.0)).tolist():
        c, eixo, lin, Vc = info[q]
        p = _estacao(esforcos_guardados(proj, proj.rodadas[(c, analise)], -1, tabela_esforcos, copiar=False)[lin])
        out[int(fa[q])] = {"razao": abs(p[eixo]) / Vc, "V": abs(p[eixo]) / 1e3, "Vc": Vc / 1e3, "eixo": eixo,
                           "combo": c, "estacao": p["x"], "criterio": f"0,6·Fy·Aw → {crit}"}
    return out


def inercia_para_flecha(proj, f: int, razao_flecha: float) -> dict | None:
    """Perfil da mesma família, o mais leve com I33 ≥ I33 atual × razão da flecha (flecha ∝ 1/I)."""
    s = proj.sap.secoes.get(proj.sap.barras[f]["secao"], {})
    i0 = float(s.get("I33", 0.0) or 0.0)
    if not i0:
        return None
    p = proximo_perfil(proj, f, {}, pts={}, inercia_min=i0 * razao_flecha)
    if p:
        p["I_necessario"] = i0 * razao_flecha
        p["I_atual"] = i0
    return p


def _vertical(m, f) -> bool:
    """Barra mais vertical que horizontal (|dz|/L > 0,7): pilar/montante no texto e nas sugestões do diagnóstico."""
    b = m.barras[f]
    d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
    L = float(np.linalg.norm(d))
    return L > 0 and abs(d[2]) / L > 0.7
