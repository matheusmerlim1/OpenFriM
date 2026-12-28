"""Verificação AISC 360 da barra NÃO PRISMÁTICA (seção Nonprismatic do SAP2000), erros-38.

Antes a barra cônica ficava "sem verificação de norma". Como o Steel Frame Design do SAP2000 26 (medido em
bateria_sap_erros38 "np_pilar"/"np_viga", W200X35.9 → W200X26.6), cada ESTAÇÃO é verificada com a seção do ponto:
- propriedades de projeto (props_sap.de_projeto, sem modificadores) das seções do início e do fim do trecho
  interpoladas LINEARMENTE no x da estação (A, S, Z, J, Cw, AS…); I33/I22 com I^(1/n) linear (EI33Var/EI22Var);
- raios de giração R33/R22 interpolados linearmente (não √(I/A)): o SAP2000 usa assim no Pc (E3) e no Lp (F2);
- Cb (F1-1) do diagrama da barra inteira; comprimentos destravados da barra (como as prismáticas);
- cortante (cap. G) também com a seção da estação, sem o Ω = 1,50 / φ = 1,00 do I laminado (G2.1a): o SAP2000 dá
  Vc2 = 0,6·Fy·d·tw/1,67 na barra cônica; a razão da barra é a maior das estações.
Só seções em que todos os trechos ligam perfis da mesma forma verificada (ex. I com I); as outras continuam sem
verificação. Fy e E do material da seção do início."""
from __future__ import annotations

import math
from dataclasses import replace

INTERP_FIXO = ("I33", "I22", "R33", "R22")


def _projeto(secoes: dict, nome: str) -> dict:
    from ..sap.props_sap import de_projeto
    return de_projeto(secoes[nome], nome)


def _r(s: dict, c: str, i: str) -> float:
    return float(s.get(c) or 0.0) or math.sqrt(float(s.get(i) or 0.0) / float(s.get("Area") or 1.0))


def secao_no_ponto(secoes: dict, s: dict, L: float, x: float) -> dict:
    """Dicionário da seção (como sap.secoes) no ponto x (mm) da barra de comprimento L com a seção não prismática s."""
    from ..sap.nao_prismatica import N_EI, _limites
    tr = s["np"]
    lim = _limites(tr, L)
    k = next((i for i, (a, b) in enumerate(lim) if x <= b + 1e-9), len(tr) - 1)
    a, b = lim[k]
    r = min(max((x - a) / (b - a), 0.0), 1.0) if b > a else 0.0
    s0, s1 = _projeto(secoes, tr[k]["ini"]), _projeto(secoes, tr[k]["fim"])
    out = dict(s0, SectionName=s["SectionName"])
    for c, v0 in s0.items():
        v1 = s1.get(c)
        if c not in INTERP_FIXO and isinstance(v0, (int, float)) and not isinstance(v0, bool) \
                and isinstance(v1, (int, float)) and not isinstance(v1, bool):
            out[c] = (1 - r) * float(v0) + r * float(v1)
    for c, var in (("I33", tr[k]["ei33"]), ("I22", tr[k]["ei22"])):
        n = N_EI.get(var, 1)
        out[c] = ((1 - r) * float(s0[c]) ** (1 / n) + r * float(s1[c]) ** (1 / n)) ** n
    out["R33"] = (1 - r) * _r(s0, "R33", "I33") + r * _r(s1, "R33", "I33")
    out["R22"] = (1 - r) * _r(s0, "R22", "I22") + r * _r(s1, "R22", "I22")
    return out


def verificavel(secoes: dict, s: dict, formas) -> bool:
    """Todos os trechos ligam seções existentes da mesma forma verificada."""
    tr = s.get("np") or []
    ss = [secoes.get(t[k]) for t in tr for k in ("ini", "fim")]
    return bool(tr) and all(x and "Area" in x for x in ss) and len({str(x.get("Shape")) for x in ss}) == 1 \
        and str(ss[0].get("Shape")) in formas


def secao_norma(secoes: dict, s: dict, L: float, x: float, **k):
    """Secao (aisc360_16) da norma no ponto x, com R33/R22 lineares; k = kx, ky, kz, cb_fixo…"""
    from .aisc360_16 import Secao
    d = secao_no_ponto(secoes, s, L, x)
    return replace(Secao.do_sap(d), r33=d["R33"], r22=d["R22"], **k)


def material(m, s: dict) -> dict:
    """Material da seção do início do 1º trecho."""
    return m.materiais[m.secoes[s["np"][0]["ini"]]["Material"]]


def verificar_barra(secoes: dict, s: dict, E, nu, Fy, L, estacoes: dict, k: tuple, func, metodo, opc: dict):
    """(Resultado PMM, cortante (razão, eq, detalhes, combo, x) | None) da barra não prismática: cada estação com a
    seção do ponto; Cb do diagrama de cada combinação."""
    from . import cortante
    from .aisc360_16 import Resultado, _fator, cb
    from .sobrescritas import cb_da_secao
    fator = _fator(metodo, None)
    fv = (lambda c: fator("v" if c == "v_laminado_I" else c))           # sem o G2.1(a) do I laminado
    kx, ky, kz = k
    melhor, corte = Resultado(), None
    for combo, pts in estacoes.items():
        base = secao_norma(secoes, s, L, 0.0, kx=kx, ky=ky, kz=kz)
        Cb = cb_da_secao(base, [(float(p["x"]), float(p["M3"])) for p in pts], L, cb)
        for p in pts:
            sec = secao_norma(secoes, s, L, float(p["x"]), kx=kx, ky=ky, kz=kz, cb_fixo=Cb)
            r = func(sec, E, nu, Fy, L, {combo: [p]}, metodo, **opc)
            if r.razao > melhor.razao:
                melhor = r
            Vc = cortante.resistencias(sec, E, Fy, L, fv)
            if Vc is not None:
                rv = cortante.razao((Vc[0], Vc[1], Vc[2].replace(" (G2.1a)", ""), Vc[3]), p["V2"], p["V3"])
                if corte is None or rv[0] > corte[0]:
                    corte = (*rv, combo, float(p["x"]))
    return melhor, corte


def resultado(melhor, corte, **extra) -> dict:
    """Dicionário de resultado da barra (como verificar_modelo): o maior entre PMM e cortante."""
    o = {"razao": melhor.razao, "eq": melhor.tipo, "combo": melhor.combo, "estacao": melhor.estacao,
         "detalhes": melhor.detalhes, "nao_prismatica": True, **extra}
    if corte is not None:
        o["detalhes"] = {**(o["detalhes"] or {}), "cortante": corte[2]}
        if corte[0] > o["razao"]:
            o.update(razao=corte[0], eq=corte[1], combo=corte[3], estacao=corte[4])
    return o


def verificar(sap, dados: list, norma: str, metodo, opc: dict, ks: dict, formas) -> dict:
    """{barra: resultado} das barras não prismáticas (mesmas chaves das de verificar_modelo), só AISC 360."""
    from . import NORMAS
    from .lote import estacoes_completas
    if not norma.startswith("AISC 360") or not dados:
        return {}
    func = NORMAS[norma]["func"]
    opc = {k: v for k, v in opc.items() if k not in ("kl_global", "kl_avisos", "lz")}
    com = set().union(*(cd.pos for cd in dados))
    out: dict = {}
    for f, b in sorted(sap.barras.items()):
        s = sap.secoes.get(b["secao"]) or {}
        if f not in com or not s.get("np") or not verificavel(sap.secoes, s, formas):
            continue
        mat = material(sap, s)
        L = float(sum((sap.juntas[b["j"]] - sap.juntas[b["i"]]) ** 2) ** 0.5)
        k = ks.get(f, (1.0, 1.0, 1.0))
        melhor, corte = verificar_barra(sap.secoes, s, mat["E"], mat["nu"], mat["Fy"], L,
                                        estacoes_completas(dados, f), k, func, metodo, opc)
        out[f] = resultado(melhor, corte, secao=b["secao"], L=L, Lx=L * k[0], Ly=L * k[1], metodo=metodo,
                           norma=norma)
    return out
