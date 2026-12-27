"""Passo a passo da verificação de UMA barra, no formato da janela "Steel Stress Check Information" do SAP2000
(cabeçalho, propriedades da seção e do material, esforços na estação, razão D/C com as parcelas, resistências) e as
contas de flambagem de cada norma escritas por extenso com os números da barra.

As contas repetem as fórmulas dos módulos das normas (nucleo/normas) e devolvem os valores finais, que os testes
comparam com os da verificação — o passo a passo nunca diverge do que o programa usou.

doc: qualquer objeto com par(texto, negrito, italico), eq(expr, sufixo) e tabela(titulo, cab, linhas) — o DocHtml da
Referência ou o _Doc da memória. Unidades internas N, mm, MPa; na tela kN e kN·m."""

from __future__ import annotations
import math
from nucleo.normas import aisc360_16 as A  # noqa: F401 (reexportado)
from nucleo.normas import asd89 as S  # noqa: F401 (reexportado)
from nucleo.normas import dnv_c101, nbr8800  # noqa: F401 (reexportado)
from nucleo.passo.base import _b, _eq, _fator_aisc, _n, _op_fator, _sec, _txt_valor, ficha_sap  # noqa: F401
from nucleo.passo.aisc import flambagem_aisc
from nucleo.passo.nbr_asd import flambagem_asd, flambagem_nbr


def flambagem(doc, proj, f: int, r: dict | None = None, norma: str | None = None, metodo: str | None = None,
              Cb: float | None = None) -> dict:
    """Contas de flambagem e das resistências da barra f pela norma (a do resultado r, se houver)."""
    from .normas import metodo_do_modelo, norma_do_modelo
    b, s, mat, sec = _sec(proj, f)
    m = proj.sap
    L = float(math.dist(m.juntas[b["i"]], m.juntas[b["j"]]))
    from dataclasses import replace
    norma = norma or (r or {}).get("norma") or norma_do_modelo(m)
    k = fatores_barra(proj, f, norma)                # comprimentos destravados (× K), os mesmos da verificação
    sec = replace(sec, kx=k[0], ky=k[1], kz=k[2])
    metodo = metodo or (r or {}).get("metodo") or metodo_do_modelo(m)
    d = (r or {}).get("detalhes", {})
    Cb = Cb if Cb is not None else d.get("Cb", 1.0)
    E, Fy, nu = mat["E"], mat["Fy"], mat.get("nu", 0.3)
    if norma.startswith("NBR") and "14762" in norma:          # NBR 14762 / as duas: contas do formado a frio
        from .normas.nbr14762 import secao_frio
        sec = secao_frio(sec) or sec
    if norma.startswith("NBR") and sec.composto is not None:      # perfil composto (NBR 8800 / NBR 14762)
        from .passo.composto import flambagem_composto
        return flambagem_composto(doc, sec, E, nu, Fy, L, Cb, d.get("gama_a1", nbr8800.GAMA_A1.get(metodo, 1.10)))
    if norma.startswith("NBR"):
        return flambagem_nbr(doc, sec, E, nu, Fy, L, Cb, d.get("gama_a1", nbr8800.GAMA_A1.get(metodo, 1.10)))
    if norma in ("AISC ASD 1989", "API RP 2A-WSD") and sec.forma in ("Box/Tube", "Angle", "Double Angle"):
        from .passo.asd_formas import flambagem_asd_formas        # erros-13 (nucleo.normas.asd89_formas)
        return flambagem_asd_formas(doc, sec, E, nu, Fy, L, d.get("acrescimo_1_3", False), norma == "API RP 2A-WSD")
    if norma in ("AISC ASD 1989", "API RP 2A-WSD"):
        return flambagem_asd(doc, sec, E, nu, Fy, L, Cb, d.get("acrescimo_1_3", False), norma == "API RP 2A-WSD")
    if sec.forma in ("Tee", "Rectangular", "Double Channel"):     # erros-33 (nucleo.passo.formas33)
        from .passo.formas33 import flambagem_formas
        return flambagem_formas(doc, sec, E, Fy, L, Cb, norma, metodo)
    if sec.forma == "Angle":                         # cantoneira simples (nucleo.normas.aisc_cantoneira), 25/dez
        from .passo.cantoneira import flambagem_cantoneira
        return flambagem_cantoneira(doc, sec, E, Fy, L, d, norma, metodo)
    if sec.forma == "Box/Tube":                      # tubo retangular (nucleo.normas.aisc_tubo_ret)
        from .passo.box import flambagem_box
        return flambagem_box(doc, sec, E, nu, Fy, L, norma, metodo)
    return flambagem_aisc(doc, sec, E, nu, Fy, L, Cb, norma, metodo)


def fatores_modelo(proj) -> dict:
    """normas.destravado.fatores do modelo (os k de TODAS as barras: ~75 ms no galpão de 1 913 barras) — uma vez por
    modelo congelado (nucleo/cache_disco.congelado, a memória inteira) em vez de uma vez por barra do passo a passo
    (r28: no modo "todos" eram N × 75 ms). Fora de congelado (modelo podendo mudar), a conta de sempre."""
    from .normas.destravado import fatores
    ch = getattr(proj, "__dict__", {}).get("_cache_modelo")
    if ch is None:
        return fatores(proj.sap)
    g = proj.__dict__.get("_fatores_destravados")
    if g is None or g[0] != ch or g[1] is not proj.sap:
        g = proj.__dict__["_fatores_destravados"] = (ch, proj.sap, fatores(proj.sap))
    return g[2]


def fatores_barra(proj, f: int, norma: str) -> tuple:
    """(kx, ky, kz) da barra como na verificação: comprimento destravado ÷ L e, na AISC ASD 89 / API RP 2A-WSD, × o K
    do pilar no pórtico deslocável (nucleo.normas.fator_k, como o SAP2000; erros-11)."""
    from .normas.fator_k import NORMAS_K, fatores_k
    k = fatores_modelo(proj).get(f, (1.0, 1.0, 1.0))
    if norma not in NORMAS_K:
        return k
    ch = getattr(proj, "__dict__", {}).get("_cache_modelo")
    g = proj.__dict__.get("_fatores_k") if ch is not None else None
    if g is None or g[0] != ch or g[1] is not proj.sap:
        g = (ch, proj.sap, fatores_k(proj.sap))
        if ch is not None:
            proj.__dict__["_fatores_k"] = g
    kk = g[2].get(f, (1.0, 1.0))
    return tuple(round(x, 6) for x in (k[0] * kk[0], k[1] * kk[1], k[2]))     # como em normas.lote


PASSO_MODOS = {"pior": "Pior caso — a barra mais solicitada de cada seção",
               "todos": "Cada elemento — todas as barras verificadas",
               "nenhum": "Nenhum — só as tabelas de resultado"}


def barras_do_passo(aisc: dict, modo: str = "pior") -> list[tuple[int, dict]]:
    """Barras que ganham o passo a passo: "pior" = a de maior razão de cada seção (seções da pior para a melhor);
    "todos" = todas, em ordem de número (como o relatório por elemento do SAP2000)."""
    if not aisc or modo == "nenhum":
        return []
    if modo == "todos":
        return sorted(aisc.items())
    out = []
    for s in dict.fromkeys(x["secao"] for x in sorted(aisc.values(), key=lambda x: -x["razao"])):
        out.append(max(((f, x) for f, x in aisc.items() if x["secao"] == s), key=lambda kv: kv[1]["razao"]))
    return out


def titulo_barra(f: int, r: dict) -> str:
    razao = f"{r['razao']:.3f}".replace(".", ",")
    return f"Barra {f} — {r['secao']} — {r.get('norma', '')}: razão {razao}"


def barra_completa(doc, proj, f: int, r: dict):
    """Ficha do SAP + flambagem passo a passo + interação (o detalhe da memória de cálculo)."""
    from .memoria_mc import detalhe_barra
    doc.par("Resumo da verificação (como o Steel Stress Check Information do SAP2000)", negrito=True)
    ficha_sap(doc, proj, f, r)
    doc.par("Flambagem e resistências — passo a passo", negrito=True)
    flambagem(doc, proj, f, r)
    doc.par("Solicitações e interação — passo a passo", negrito=True)
    detalhe_barra(doc, proj, f, r)
