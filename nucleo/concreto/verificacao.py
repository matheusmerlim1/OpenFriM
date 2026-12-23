"""Verificação das barras de concreto (pilares e vigas) pela norma de concreto do modelo, junto com o "Verificar norma"
do aço (nucleo.normas.lote.verificar_modelo junta os resultados; as barras de aço não mudam).

Para cada combinação marcada e cada estação: esforços de cálculo (× γf se a combinação é de serviço e × 1 se já é
majorada — marca "combinação já majorada (ELU)" de cada combinação, nucleo.combos_majoradas), então
- flexo-compressão/tração oblíqua: razão radial no diagrama N–M real (nucleo.concreto.interacao), com α = 1;
  pilar: momento mínimo de 1ª ordem e 2ª ordem local (pilar-padrão) pela norma, nos dois casos (mínimo/2ª ordem só
  em M2 ou só em M3), vale o pior;
- cortante: V2 (largura b, altura útil d na direção 2, ramos2 + grampos) e V3 (largura h, ramos3), com o espaçamento das
  pontas (s_ext) dentro de L_ext de cada nó;
- viga: As necessária (bloco retangular) e x/d no maior momento, para o relatório.
A razão da barra é a maior entre flexão e cortante (como o SAP2000 mostra a governante)."""
from __future__ import annotations

import math

import numpy as np

from . import armadura as AR
from . import interacao as I
from .detalhamento import avisos, contexto
from .normas import norma as obter_norma, norma_do_modelo
from .secoes import e_concreto


def _norma_majorada(norma_aco: str, metodo) -> bool | None:
    """A norma do aço espera combinações majoradas? (None: norma desconhecida → a do modelo)."""
    try:
        from ..normas import NORMAS
        return bool(NORMAS[norma_aco]["majoradas"](metodo))
    except (KeyError, TypeError):
        return None


def gamas_f(sap, nomes, nm, norma_aco: str = "", metodo=None) -> dict:
    """{combinação: γf} — 1 nas já majoradas (ELU), nm.GAMA_F (1,4) nas de serviço (nucleo.combos_majoradas)."""
    from nucleo.combos_majoradas import gama_f
    nmaj = _norma_majorada(norma_aco, metodo)
    return {c: gama_f(sap, c, nm.GAMA_F, nmaj) for c in nomes}


def curvas(s: dict, m, nm) -> dict:
    """Curvas N–M da seção (eixo 3: barras por y, altura h; eixo 2: por z, altura b) nos dois sentidos."""
    ctx = contexto(s, m)
    espiral = (ctx["conc"].get("estribo") or {}).get("tipo") == "Spiral"
    P = nm.parametros(ctx["fck"], ctx["fyk"], ctx["forma"], espiral)
    b, h, bs, f = ctx["b"], ctx["h"], ctx["barras"], ctx["forma"]
    by = [(y, d) for y, _, d in bs]
    bz = [(z, d) for _, z, d in bs]
    return {"ctx": ctx, "P": P,
            "3": (I.curva(P, f, b, h, by, 1), I.curva(P, f, b, h, by, -1)),
            "2": (I.curva(P, f, h, b, bz, 1), I.curva(P, f, h, b, bz, -1))}


def as_necessaria(Md: float, b: float, d: float, P: dict) -> tuple[float, float]:
    """(As, x/d) da flexão simples com o bloco retangular (armadura simples)."""
    if Md <= 0 or d <= 0:
        return 0.0, 0.0
    fc, lam, fy = P["fc_bloco"], P["lam"], P["fy"]
    disc = 1 - 2 * Md / (fc * b * d * d)
    if disc < 0:
        return math.inf, math.inf
    y = d * (1 - math.sqrt(disc))                           # y = λ·x
    return Md / (fy * (d - y / 2)), y / lam / d


def _pmm_casos(cv, ctx, nm, N, M2, M3, L):
    """([(curvas, [momentos por eixo])], nota): os casos de momento (mínimo / 2ª ordem) cuja razão radial N–M de cada
    estação é a da barra (o pior dos casos). As razões saem em _pmm_lote, de todas as combinações de uma vez."""
    if ctx["forma"] == "Circle":
        Mr = np.hypot(M2, M3)
        if ctx["elemento"] == "pilar":
            Mmin = np.array([nm.momento_minimo(n, ctx["h"]) for n in N])
            Mt = np.array([nm.segunda_ordem(n, max(abs(m), mm), L, ctx["h"], ctx["Ac"], ctx["fck"])[0]
                           for n, m, mm in zip(N, Mr, Mmin)])
            Mr = np.maximum(Mr, Mt)
        return [([cv["3"]], [Mr])], ""
    if ctx["elemento"] != "pilar":
        return [([cv["3"], cv["2"]], [M3, M2])], ""
    casos, nota = [], ""
    for eixo, dim in (("3", ctx["h"]), ("2", ctx["b"])):
        Ms = {"3": M3.copy(), "2": M2.copy()}
        M = Ms[eixo]
        Mmin = np.array([nm.momento_minimo(n, dim) for n in N])
        tot = []
        for n, m, mm in zip(N, M, Mmin):
            Mt, _lam, nt = nm.segunda_ordem(n, max(abs(m), mm), L, dim, ctx["Ac"], ctx["fck"])
            nota = nota or nt
            tot.append(math.copysign(Mt, m if m else 1.0))
        Ms[eixo] = np.array(tot)
        casos.append(([cv["3"], cv["2"]], [Ms["3"], Ms["2"]]))
    return casos, nota


def _pmm_lote(Ns: list, casos: list) -> list:
    """Razão N–M de cada estação de cada combinação: uma razao_radial por caso com as estações de TODAS as barras
    da seção × combinações juntas (22/dez: era uma por barra × combinação × caso, 70 bisseções cada — ~30 s num
    prédio de concreto de 390 barras e 13 combinações). A bisseção é ponto a ponto: razões iguais bit a bit."""
    if not Ns:
        return []
    corte = np.cumsum([len(n) for n in Ns])[:-1]
    N = np.concatenate(Ns)
    rp = None
    for j, (curvas, _) in enumerate(casos[0]):
        Ms = [np.concatenate([np.asarray(c[j][1][e], float) for c in casos]) for e in range(len(curvas))]
        r = I.razao_radial(curvas, N, Ms)
        rp = r if rp is None else np.maximum(rp, r)
    return np.split(rp, corte)


def _cortante(ctx, nm, V2, V3, N, xs, L):
    e = ctx["conc"].get("estribo") or {}
    s, s_ext, L_ext = float(e.get("s", 150)), float(e.get("s_ext") or 0), float(e.get("L_ext") or 0)
    ss = np.where(((xs < L_ext) | (xs > L - L_ext)) & (s_ext > 0), s_ext if s_ext else s, s)
    a = AR.area(float(e.get("d", 6.3)))
    b, h = ctx["b"], ctx["h"]
    if ctx["forma"] == "Circle":
        dirs = ((V2, h, 0.8 * h, 2), (V3, h, 0.8 * h, 2))
    else:
        ramos2 = int(e.get("ramos2", 2)) + int(e.get("grampos", 0) or 0)            # grampos somam ramos em V2
        dirs = ((V2, b, ctx["d"], ramos2), (V3, h, _altura_util_z(ctx), int(e.get("ramos3", 2))))
    r, info = np.zeros(len(xs)), None
    for k, (V, bw, d, ramos) in enumerate(dirs):
        for i, (v, sv, n) in enumerate(zip(V, ss, N)):
            c = nm.cortante(ctx["fck"], ctx["fywk"], bw, d, ramos * a / sv, n)
            q = max(abs(v) / c["VRd_max"] if c["VRd_max"] else math.inf, abs(v) / c["VRd"] if c["VRd"] else math.inf)
            if q > r[i]:
                r[i] = q
                if info is None or q >= info["razao"]:
                    info = {"razao": q, "V": abs(v), "eixo": "V2" if k == 0 else "V3", "estacao": i, "s": sv, **c}
    return r, info


def _altura_util_z(ctx) -> float:
    bs = [q for q in ctx["barras"] if q[1] < 0]
    if not bs:
        return 0.9 * ctx["b"]
    A = AR.area_aco(bs)
    return ctx["b"] / 2 - sum(AR.area(d) * z for _, z, d in bs) / A


def verificar(sap, dados: list, norma_aco: str = "", metodo=None, nome_norma: str | None = None) -> dict:
    """{barra: resultado} das barras de concreto (mesmo formato de Projeto.verificar_aisc, com "concreto": True)."""
    nm = obter_norma(nome_norma or norma_do_modelo(sap))
    gf = gamas_f(sap, {cd.nome for cd in dados}, nm, norma_aco, metodo)       # γf por combinação
    cache, out, barras = {}, {}, []
    for f, b in sorted(sap.barras.items()):
        s = sap.secoes.get(b.get("secao"))
        if not e_concreto(s):
            continue
        if b["secao"] not in cache:
            try:
                cache[b["secao"]] = curvas(s, sap, nm)
            except (KeyError, ValueError, ZeroDivisionError):
                cache[b["secao"]] = None
        cv = cache[b["secao"]]
        if cv is None:
            continue
        L = float(np.linalg.norm(np.asarray(sap.juntas[b["j"]]) - np.asarray(sap.juntas[b["i"]])))
        barras.append((f, b, s, cv, L, _preparar(cv, nm, dados, f, gf, L)))
    por_secao: dict = {}                             # razões N–M de todas as barras da seção de uma vez
    for k, (_f, b, _s, _cv, _L, pre) in enumerate(barras):
        por_secao.setdefault(b["secao"], []).append(k)
    rps: dict = {}
    for ks in por_secao.values():
        pres = [p for k in ks for p in barras[k][5]]
        rs = iter(_pmm_lote([p[2] for p in pres], [p[7] for p in pres]))
        for k in ks:
            rps[k] = [next(rs) for _ in barras[k][5]]
    for k, (f, b, s, cv, L, pre) in enumerate(barras):
        r = _barra(cv, nm, pre, rps[k], gf, L)
        if r is not None:
            r.update(secao=b["secao"], L=L, Lx=L, Ly=L, norma=nm.NOME, metodo="ELU", concreto=True)
            r["detalhes"]["avisos"] = avisos(s, sap, nm.NOME)
            out[f] = r
    return out


def _preparar(cv, nm, dados, f, gf, L) -> list:
    """Estações e casos de momento de cada combinação da barra (as razões N–M saem depois, em lote)."""
    ctx, pre = cv["ctx"], []
    for cd in dados:
        k = cd.pos.get(f)
        if k is None:
            continue
        i0, i1 = int(cd.ini[k]), int(cd.fim[k])
        g = gf[cd.nome]
        xs = np.asarray(cd.xs[i0:i1], float)
        N = -np.asarray(cd.P[i0:i1], float) * g
        M2, M3 = (np.asarray(getattr(cd, c)[i0:i1], float) * g for c in ("M2", "M3"))
        V2, V3 = (np.asarray(getattr(cd, c)[i0:i1], float) * g for c in ("V2", "V3"))
        casos, nota = _pmm_casos(cv, ctx, nm, N, M2, M3, L)
        pre.append((cd, xs, N, M2, M3, V2, V3, casos, nota))
    return pre


def _barra(cv, nm, pre, rps, gf, L):
    ctx = cv["ctx"]
    melhor = None
    from .cortante_lote import cortantes
    for (cd, xs, N, M2, M3, V2, V3, _casos, nota), rp, (rv, iv) in zip(pre, rps, cortantes(ctx, nm, pre, L)):
        ip, iq = int(np.argmax(rp)), int(np.argmax(rv))
        cand = [(float(rp[ip]), "PMM", ip), (float(rv[iq]), "V", iq)]
        r, tipo, i = max(cand)
        if melhor is None or r > melhor["razao"]:
            det = {"concreto": True, "elemento": ctx["elemento"], "gama_f": gf[cd.nome], "razao_pmm": float(rp.max()),
                   "razao_cortante": float(rv.max()), "N": float(N[ip]), "M2": float(M2[ip]), "M3": float(M3[ip]),
                   "As": ctx["As"], "rho": ctx["As"] / ctx["Ac"], "d": ctx["d"], "nota": nota,
                   "cortante": iv, "legenda": AR.legenda(ctx["conc"], ctx["forma"], ctx["b"], ctx["h"])}
            if ctx["elemento"] == "viga":
                Mp, Mn = float(max(M3.max(), 0)), float(max(-M3.min(), 0))
                det["As_nec_inf"], det["x_d_inf"] = as_necessaria(Mp, ctx["b"], ctx["d"], cv["P"])
                det["As_nec_sup"], det["x_d_sup"] = as_necessaria(
                    Mn, ctx["b"], AR.altura_util(ctx["conc"], "Rectangular", ctx["b"], ctx["h"], False), cv["P"])
            eq = (f"{'17.2.5' if nm.NOME.startswith('NBR') else '22.4'} N–M2–M3" if tipo == "PMM"
                  else (iv or {}).get("eq", "V"))
            melhor = {"razao": r, "eq": eq, "combo": cd.nome, "estacao": float(xs[i]), "detalhes": det}
    return melhor
