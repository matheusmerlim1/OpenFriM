"""Item "Verificação de deformação" da memória (20/dez): figura (indeformada, cor = deslocamento) à esquerda, contas
do elemento que governa à direita e, embaixo, a tabela de todos os elementos com a situação. Critério padrão: NBR
8800 Anexo C (serviço, vão do elemento, Tabela C.1 — nucleo/memoria_calculo/flecha_els); "barra" = o anterior
(cada barra, combinações escolhidas, L/limite relativo à reta entre as pontas)."""
from __future__ import annotations

from nucleo.memoria import br
from nucleo.memoria_calculo import flecha_els as FE
from nucleo.memoria_calculo.blocos import figura_e_contas
from nucleo.memoria_calculo.calculos import flechas
from nucleo.passo.base import _n

CRITERIOS = {"anexo_c": "NBR 8800 Anexo C (serviço, vão do elemento)",
             "barra": "Por barra, L/limite nas combinações escolhidas"}


def criterio(dados: dict) -> str:
    c = dados.get("criterio_flecha") or "anexo_c"
    return c if c in CRITERIOS else "anexo_c"


def texto_criterio(dados: dict, proj=None) -> str:
    """Linha "Deslocamento limite" da tabela de critérios."""
    if criterio(dados) == "barra":
        return f"L/{br(dados['limite_flecha'], 0)}, relativo à reta entre as pontas de cada barra"
    esc = dados.get("tipo_flecha") or {}
    v = FE.TABELA_C1[esc.get("viga") or FE.AUTO["viga"]]
    p = FE.TABELA_C1[esc.get("pilar") or FE.AUTO["pilar"]]
    # nome do elemento traduzido antes de passar a minúsculas (25/dez: em minúsculas não tinha tradução no en/es)
    return (f"NBR 8800 Anexo C, combinações de serviço; {_min(v[0])}: L/{v[1]} (balanço: L = 2 × comprimento); "
            f"{_min(p[0])}: H/{p[1]}")


def _min(nome: str) -> str:
    from nucleo.idioma import t
    return t(nome).lower()


def _sit(ok: bool) -> str:
    return "ATENDE" if ok else "NÃO ATENDE"


def secao(doc, proj, rods_escolhidas: dict, dados: dict, figuras: dict, analise: str | None = None):
    if criterio(dados) == "barra":
        return _por_barra(doc, proj, rods_escolhidas, float(dados["limite_flecha"]), figuras)
    rods, _ = FE.rodadas_servico(proj, analise or "1a")
    lin = FE.verificar(proj, rods, dados.get("tipo_flecha"))
    if not lin:
        return None
    g = lin[0]
    contas = [(f"Delta.adm = {g['gr']}/{g['div']} = {_n(g['Lref'], 0)}/{g['div']} = {_n(g['adm'], 2)}'mm",
               f"  ({_min(g['tipo'])})"),
              (f"Delta = {_n(g['delta'], 2)}'mm", f"  ({g['combo']}, elemento {g['elemento']})"),
              (f"{_n(g['delta'], 2)}'mm {'<=' if g['ok'] else '>'} {_n(g['adm'], 2)}'mm", "  → " + _sit(g["ok"]))]
    figura_e_contas(doc, figuras.get(f"servico:{g['combo']}"),
                    f"Deslocamento (mm) — geometria indeformada — {g['combo']} (serviço)", contas)
    doc.tabela("Deslocamentos em serviço por elemento (maiores razões)",
               ["Elemento", "Seção", "Tipo", "L (mm)", "Δ (mm)", "Limite", "Δadm (mm)", "Δ/Δadm", "Comb.",
                "Situação"],
               [[r["elemento"], r["secao"], r["tipo"], br(r["L"], 0), br(r["delta"], 2), r["limite"],
                 br(r["adm"], 2), br(r["razao"], 3), r["combo"], _sit(r["ok"])] for r in lin[:20]], fonte=7)
    return lin


def _por_barra(doc, proj, rods: dict, lim: float, figuras: dict):
    """Critério anterior: flecha relativa de cada barra na envoltória das combinações escolhidas."""
    m = proj.sap
    env = {}
    for c, rod in rods.items():
        if rod.passos[-1].desloc is None:
            continue
        for f, (dlt, L, x) in flechas(proj, rod).items():
            if f not in env or dlt > env[f][0]:
                env[f] = (dlt, L, x, c)
    if not env:
        return None
    pior = sorted(env.items(), key=lambda kv: kv[1][0] / (kv[1][1] / lim), reverse=True)
    f0, (dlt, L, x, c) = pior[0]
    ok = dlt <= L / lim
    contas = [(f"Delta.adm = L/{_n(lim, 0)} = {_n(L, 0)}/{_n(lim, 0)} = {_n(L / lim, 2)}'mm", f"  (barra {f0})"),
              (f"Delta = delta.x - ((1 - x/L)*delta.i + x/L*delta.j) = {_n(dlt, 2)}'mm", f"  ({c}, x = {br(x, 0)} mm)"),
              (f"{_n(dlt, 2)}'mm {'<=' if ok else '>'} {_n(L / lim, 2)}'mm", "  → " + _sit(ok))]
    figura_e_contas(doc, figuras.get(f"Deformada:{c}"), f"Deslocamento (mm) — geometria indeformada — {c}", contas)
    doc.tabela("Flechas relativas por barra (maiores razões)",
               ["Barra", "Seção", "L (mm)", "Δ (mm)", f"L/{br(lim, 0)} (mm)", "Δ/Δadm", "Comb.", "Situação"],
               [[f, m.barras[f]["secao"], br(L, 0), br(dl, 2), br(L / lim, 2), br(dl / (L / lim), 3), c,
                 _sit(dl <= L / lim)] for f, (dl, L, x, c) in pior[:15]])
    return pior


def conclusao(res, lim: float) -> str:
    """Frase da conclusão com o elemento (ou barra) que governa."""
    if isinstance(res, list) and res and isinstance(res[0], dict):
        g = res[0]
        nao = sum(1 for r in res if not r["ok"])
        return (f"Maior deslocamento em serviço em relação ao limite: {br(g['delta'], 2)} mm no elemento "
                f"{g['elemento']} ({g['limite']} = {br(g['adm'], 2)} mm) — "
                + ("todos os elementos atendem." if not nao else f"{nao} elemento(s) NÃO atendem."))
    f0, (dlt, L, x, c) = res[0]
    return (f"Maior flecha relativa: {br(dlt, 2)} mm na barra {f0} (limite L/{br(lim, 0)} = {br(L / lim, 2)} mm) — "
            + ("atende." if dlt <= L / lim else "NÃO atende."))
