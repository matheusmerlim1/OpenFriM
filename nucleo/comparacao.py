"""Verificação das barras por VÁRIAS normas e parecer comparativo.

Cada norma usa as combinações dela: as geradas pelo tipo dos padrões (normas/combinacoes.py) quando a norma tem
gerador, senão as combinações marcadas 'Verificar aço' no modelo. O parecer diz, por norma, a maior razão, quantas
barras passam de 1,0, qual norma governa em cada barra, onde elas discordam (aprovada por uma, reprovada por outra) e
quanto as razões diferem em média.
"""
from __future__ import annotations

import copy
from contextlib import contextmanager
from dataclasses import dataclass, field

import numpy as np

from .conversor_sap import expandir
from .normas import NORMAS, combos_13_automaticas, gerar_combinacoes, opcoes_do_modelo
from .normas.combinacoes import categoria


# ---------------------------------------------------------------- combinações

def combos_majoradas(m, combos: list[str]) -> bool | None:
    """True se as permanentes entram com fator > 1 em alguma combinação (combinações de estado-limite último);
    False se todas com fator ≤ 1 (serviço / tensões admissíveis); None se não há padrão permanente."""
    perm = {nm for nm, p in m.padroes.items() if categoria(getattr(p, "tipo", ""), p.peso_proprio) == "G"}
    fat = []
    for c in combos:
        try:
            fat += [f for p, f in expandir(m, c) if p in perm]
        except ValueError:
            continue
    if not fat:
        return None
    return max(fat) > 1.0 + 1e-6


def aplicar_combinacoes(proj_ou_modelo, geracao, marcar: bool = False) -> list[str]:
    """Grava no modelo as combinações geradas (substitui as de mesmo nome). marcar=True: só elas ficam com
    'Verificar aço'. Resultados antigos de combinação com o mesmo nome e conteúdo diferente são descartados."""
    proj = proj_ou_modelo if hasattr(proj_ou_modelo, "sap") else None
    m = proj.sap if proj else proj_ou_modelo
    nomes = []
    for c in geracao.combos:
        velho = m.combos.get(c.nome)
        if velho and proj and sorted(velho["casos"]) != sorted(c.casos):
            proj._malhas.pop(c.nome, None)
            for k in [k for k in proj.rodadas if k[0] == c.nome]:
                proj.rodadas.pop(k)
        m.combos[c.nome] = {"tipo": "Linear Add", "aco": "Strength" if marcar else (velho or {}).get("aco"),
                            "casos": list(c.casos)}
        if getattr(c, "majorada", None) is not None:          # origem: gerador de ELU ou de tensões admissíveis
            m.combos[c.nome]["majorada"] = bool(c.majorada)
        nomes.append(c.nome)
    if marcar:
        for k, d in m.combos.items():
            if k not in nomes:
                d["aco"] = None
        m.verificacao["Combos13"] = "; ".join(c.nome for c in geracao.combos if c.mais_um_terco)
    return nomes


@dataclass
class Preparo:
    combos: list
    opcoes: dict
    fonte: str                     # "norma" (geradas) ou "modelo" (marcadas no modelo)
    avisos: list = field(default_factory=list)


def preparar(proj, norma: str, fonte: str = "norma", parametros: dict | None = None) -> Preparo:
    m = proj.sap
    e = NORMAS[norma]
    opc = dict(opcoes_do_modelo(m))
    avisos = []
    if fonte == "norma":
        ger = gerar_combinacoes(norma, m.padroes, **(parametros or {}).get(norma, {}))
        avisos += ger.avisos
        if ger.combos:
            nomes = aplicar_combinacoes(proj, ger)
            opc["combos_13"] = {c.nome for c in ger.combos if c.mais_um_terco}
            return Preparo(nomes, opc, "norma", avisos)
    combos = proj.combos_aco()
    if e["tensoes"] and not opc["combos_13"]:
        auto = combos_13_automaticas(m)
        opc["combos_13"] = {c.strip() for c in auto.split(";") if c.strip()}
        if auto:
            avisos.append(f"acréscimo de 1/3 nas combinações com carga ambiental: {auto}")
    maj = combos_majoradas(m, combos)
    metodo = e["metodos"][0]
    if maj is not None and maj != e["majoradas"](metodo):
        avisos.append("ATENÇÃO: as combinações do modelo são " + ("majoradas (estado-limite)" if maj else
                      "de serviço (sem fator)") + f", mas a {norma} pede combinações " +
                      ("majoradas" if e["majoradas"](metodo) else "de serviço") + " — o resultado desta norma não vale.")
    return Preparo(combos, opc, "modelo", avisos)


# ---------------------------------------------------------------- verificação e parecer

@contextmanager
def modelo_intacto(proj):
    """Tudo o que a verificação por várias normas mexe (combinações geradas, Combos13, rodadas e malhas) volta ao que
    era na saída — o relatório por várias normas não deixa nada no modelo do usuário (21/dez)."""
    m = proj.sap
    combos, verif = copy.deepcopy(m.combos), copy.deepcopy(m.verificacao)
    rods, malhas = dict(proj.rodadas), dict(proj._malhas)
    try:
        yield
    finally:
        m.combos.clear()
        m.combos.update(combos)
        m.verificacao.clear()
        m.verificacao.update(verif)
        proj.rodadas.clear()
        proj.rodadas.update(rods)
        proj._malhas.clear()
        proj._malhas.update(malhas)


def verificar_normas(proj, normas: list[str], analise: str = "1a", motor: str = "opensees", fonte: str = "norma",
                     parametros: dict | None = None, progresso=None) -> dict:
    """{'normas': {norma: {'barras': {f: resultado}, 'combos', 'fonte', 'avisos', 'metodo'}}, 'parecer': [linhas]}"""
    if not normas:
        raise ValueError("escolha ao menos uma norma")
    res = {}
    for k, n in enumerate(normas):
        if progresso:
            progresso(k, len(normas), n)
        pr = preparar(proj, n, fonte, parametros)
        metodo = NORMAS[n]["metodos"][0]
        barras = proj.verificar_aisc(analise, True, motor, None, norma=n, metodo=metodo, combos=pr.combos,
                                     opcoes=pr.opcoes)
        res[n] = {"barras": barras, "combos": pr.combos, "fonte": pr.fonte, "avisos": pr.avisos, "metodo": metodo}
    return {"normas": res, "tabela": tabela_comparativa(res), "parecer": parecer(res)}


def tabela_comparativa(res: dict) -> list[dict]:
    """Uma linha por barra: razão por norma, norma que governa, situação."""
    normas = list(res)
    barras = sorted({f for r in res.values() for f in r["barras"]})
    linhas = []
    for f in barras:
        rz = {n: res[n]["barras"][f]["razao"] for n in normas if f in res[n]["barras"]}
        if not rz:
            continue
        gov = max(rz, key=rz.get)
        ok = {n: r <= 1.0 for n, r in rz.items()}
        sit = "aprovada" if all(ok.values()) else ("reprovada" if not any(ok.values()) else "diverge")
        sec = next(res[n]["barras"][f]["secao"] for n in rz)
        linhas.append({"barra": f, "secao": sec, "razoes": rz, "governa": gov, "situacao": sit,
                       "eq": {n: res[n]["barras"][f]["eq"] for n in rz},
                       "combo": {n: res[n]["barras"][f]["combo"] for n in rz}})
    return linhas


def _br(v, c=3):
    return f"{v:.{c}f}".replace(".", ",")


def parecer(res: dict) -> list[str]:
    normas = list(res)
    tab = tabela_comparativa(res)
    if not tab:
        return ["Nenhuma barra verificada (perfis I, U ou tubo circular com combinações de verificação)."]
    out = [f"Comparação de {len(normas)} norma(s) em {len(tab)} barra(s) verificadas."]
    resumo = {}
    for n in normas:
        b = res[n]["barras"]
        if not b:
            out.append(f"• {n}: nenhuma barra verificada.")
            continue
        f, r = max(b.items(), key=lambda kv: kv[1]["razao"])
        nf = sum(x["razao"] > 1.0 for x in b.values())
        resumo[n] = (r["razao"], nf)
        out.append(f"• {n} ({res[n]['metodo']}; {len(res[n]['combos'])} combinações "
                   f"{'geradas pela norma' if res[n]['fonte'] == 'norma' else 'do modelo'}): maior razão "
                   f"{_br(r['razao'])} na barra {f} ({r['secao']}, {r['combo']}, {r['eq']}); "
                   f"{nf} barra(s) acima de 1,0.")
    gov = {n: sum(1 for t in tab if t["governa"] == n) for n in normas}
    if len(normas) > 1:
        mais = max(resumo, key=lambda n: resumo[n][0]) if resumo else normas[0]
        out.append(f"Norma mais restritiva (maior razão do conjunto): {mais}. Governa em: "
                   + "; ".join(f"{n} {gov[n]} barra(s)" for n in normas) + ".")
        ref = normas[0]
        for n in normas[1:]:
            q = [t["razoes"][n] / t["razoes"][ref] for t in tab if n in t["razoes"] and t["razoes"].get(ref, 0) > 1e-9]
            if q:
                q = np.array(q) - 1.0
                out.append(f"{n} × {ref}: razões em média {_pct(q.mean())} (de {_pct(q.min())} a {_pct(q.max())}).")
    ap = [t for t in tab if t["situacao"] == "aprovada"]
    rp = [t for t in tab if t["situacao"] == "reprovada"]
    dv = [t for t in tab if t["situacao"] == "diverge"]
    out.append(f"Aprovadas por todas: {len(ap)}; reprovadas por todas: {len(rp)}; resultado depende da norma: {len(dv)}.")
    for t in sorted(dv, key=lambda t: -max(t["razoes"].values()))[:10]:
        rep = [f"{n} {_br(r)}" for n, r in t["razoes"].items() if r > 1.0]
        apr = [f"{n} {_br(r)}" for n, r in t["razoes"].items() if r <= 1.0]
        out.append(f"   barra {t['barra']} ({t['secao']}): reprovada por {', '.join(rep)}; aprovada por {', '.join(apr)}.")
    if len(dv) > 10:
        out.append(f"   … e mais {len(dv) - 10} barra(s) divergentes (ver tabela).")
    aprov = [n for n in resumo if resumo[n][1] == 0]
    reprov = [n for n in resumo if resumo[n][1] > 0]
    if not reprov:
        out.append("PARECER: estrutura APROVADA por todas as normas comparadas.")
    elif not aprov:
        out.append("PARECER: estrutura REPROVADA por todas as normas comparadas — reforçar as barras acima de 1,0.")
    else:
        out.append(f"PARECER: o resultado depende da norma — aprovada por {', '.join(aprov)}; reprovada por "
                   f"{', '.join(reprov)}. Vale a norma do contrato/especificação do projeto; a diferença vem dos "
                   "coeficientes de carga e de resistência de cada uma (ver bases abaixo).")
    out.append("Bases:")
    for n in normas:
        out.append(f"   {n}: {NORMAS[n]['nota']}")
    for n in normas:
        for a in res[n]["avisos"]:
            out.append(f"Aviso ({n}): {a}")
    return out


def _pct(x: float) -> str:
    return f"{x * 100:+.0f} %".replace("+-", "-")
