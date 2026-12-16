"""Cargas e combinações da EN 12811-1:2003 para um Andaime (6.2.9.2 e 10.3.2.1) — gera os padrões
(nucleo/en12811_cargas.py) e as combinações do modelo, em dois conjuntos com os mesmos números:

- ENUnn — cálculo: γF = 1,5 nas permanentes e variáveis, 1,0 na acidental (guarda-corpo para baixo);
- ENKnn — característica (γF = 1,0): estado-limite de serviço (flechas, 6.3) e as verificações que multiplicam por
  γF sozinhas (abraçadeiras, tubos).

Serviço (a): peso próprio + q1 (ou q2) no nível principal + 50 % de q1 no vizinho + vento de serviço OU carga
horizontal de trabalho, em ±U e ±V; também sem a carga de plataforma (6.2.9.2: zero quando favorável).
Fora de serviço (b): peso próprio + 0/25/50 % de q1 no nível principal + vento máximo, e sem a carga de plataforma.
A imperfeição (10.2.2.2) acompanha cada carga vertical, no sentido da força horizontal da combinação.
10.3.1 pede 2ª ordem: as combinações EN devem rodar com a análise "2a" (todos os motores fazem P-Delta) — a
verificação de abraçadeiras faz isso sozinha (verificar_abracadeiras)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from nucleo import en12811_cargas as C
from nucleo import en12811_dados as D
from nucleo import en12811_geo as G

CALC, CARAC = "ENU", "ENK"


def eh_combo_en(nome: str) -> bool:
    return bool(re.fullmatch(rf"({CALC}|{CARAC})\d+", str(nome)))


@dataclass
class Opcoes:
    classe: int = 3
    niveis: list = field(default_factory=list)       # índices em geometria()["z"] com plataforma (níveis de trabalho)
    q50: float = 0.0                                 # kN/m² — pressão dinâmica de 50 anos do local (vento máximo)
    fator_estatistico: float = 1.0                   # ≥ 0,7 (6.2.7.4.1)
    cs_normal: float = 1.0                           # cs⊥ da Figura 6 (vento ±V, normal à fachada)
    gaiola: bool | None = None                       # None: pela geometria (mais de 2 montantes nas 2 direções)
    q2: bool = True                                  # classes 4–6: combinações também com a área parcial q2
    icamento: dict | None = None                     # {"no", "peso" kN, "motorizado", "horizontal"}
    guarda_corpo: list = field(default_factory=list)
    rodape: list = field(default_factory=list)
    tan_psi: float = D.TAN_PSI_MIN                   # eq. (6) (≥ 0,01)
    imperfeicao: bool = True
    permanentes: list | None = None                  # padrões permanentes do modelo (None: os de peso próprio/Dead)
    servico: list = field(default_factory=list)      # outros padrões variáveis que entram só em serviço
    calculo: bool = True                             # gerar ENU
    caracteristica: bool = True                      # gerar ENK


@dataclass
class Resultado:
    padroes: list = field(default_factory=list)
    combos: dict = field(default_factory=dict)       # nome → descrição
    avisos: list = field(default_factory=list)
    memoria: list = field(default_factory=list)      # linhas com os valores usados (item da norma)


def permanentes_padrao(m) -> list[str]:
    from nucleo.normas.combinacoes import categoria
    return [p for p, x in m.padroes.items() if not p.startswith(C.PREFIXO)
            and categoria(getattr(x, "tipo", "") or ("Dead" if x.peso_proprio else ""), x.peso_proprio) == "G"]


def gerar(m, t: dict, op: Opcoes) -> Resultado:
    """Apaga os EN_ / ENU / ENK anteriores, cria padrões e combinações. Erro → nada muda no modelo."""
    import copy
    salvo = (copy.deepcopy(m.padroes), copy.deepcopy(m.combos))
    try:
        return _gerar(m, t, op)
    except Exception:
        m.padroes, m.combos = salvo
        raise


def _gerar(m, t, op: Opcoes) -> Resultado:
    cl = D.dados_classe(op.classe)
    geo = G.geometria(m, t)
    if any(k < 0 or k >= len(geo["z"]) for k in op.niveis):
        raise ValueError("nível de trabalho fora da lista de níveis do andaime")
    if op.tan_psi < D.TAN_PSI_MIN - 1e-12:
        raise ValueError(f"tan ψ = {op.tan_psi:g} < {D.TAN_PSI_MIN:g} (10.2.2.2)")
    q_max = D.q_vento_maximo(op.q50, op.fator_estatistico)
    C.apagar(m)
    r = Resultado()
    perm = permanentes_padrao(m) if op.permanentes is None else [p for p in op.permanentes if p in m.padroes]
    serv = [p for p in op.servico if p in m.padroes and p not in perm]
    gaiola = G.gaiola(geo) if op.gaiola is None else bool(op.gaiola)
    niveis = sorted(set(op.niveis))
    q1 = cl["q1"]
    r.memoria += [f"{D.NORMA} — {geo['nome']}: classe {op.classe} (Tabela 3): q1 = {q1:g} kN/m², F1 = {cl['F1']:g} kN, "
                  f"F2 = {cl['F2']:g} kN" + (f", q2 = {cl['q2']:g} kN/m², ap = {cl['ap']:g}" if cl["q2"] else ""),
                  f"Plataformas (6.2.2.1): F1 = {cl['plataforma']['F1']:g} kN, F2 = {cl['plataforma']['F2']:g} kN"
                  + (" (classe 1 → carga da classe 2)" if op.classe == 1 else "")]
    Q1, Q2, HT, HT50 = {}, {}, {}, {}
    ret_gaiola = G.retangulo_gaiola(geo, D.GAIOLA_AREA) if gaiola else None
    usa_q2 = op.q2 and cl["q2"] is not None
    for k in niveis:
        z = geo["z"][k]
        Q1[k] = f"{C.PREFIXO}Q1_N{k}"
        if gaiola and q1 > D.GAIOLA_RESTO:
            tot = C.plataforma(m, geo, z, Q1[k], D.GAIOLA_RESTO, ret_gaiola, q1)
        else:
            tot = C.plataforma(m, geo, z, Q1[k], q1)
        r.memoria.append(f"Nível {k} (z = {z:g} mm): q1 nas travessas, resultante {tot:.2f} kN"
                         + (" — gaiola 6.2.2.6: q1 em até 6 m², 0,75 kN/m² no resto" if gaiola else ""))
        if usa_q2:
            Q2[k] = f"{C.PREFIXO}Q2_N{k}"
            tot2 = C.plataforma(m, geo, z, Q2[k], 0.0, G.retangulo_q2(geo, cl["ap"]), cl["q2"])
            r.memoria.append(f"Nível {k}: área parcial q2 = {cl['q2']:g} kN/m² (6.2.2.4, Fig. 5), {tot2:.2f} kN")
        HT[k], HT50[k] = {}, {}
        for eixo in ("U", "V"):
            for frac, dest in ((1.0, HT), (D.ADJACENTE, HT50)):
                nm = f"{C.PREFIXO}H{'50' if frac < 1 else ''}_N{k}_{eixo}"
                tot_h, faltam = C.horizontal_trabalho(m, geo, z, nm, frac * q1, eixo)
                dest[k][eixo] = nm
                if faltam:
                    r.avisos.append(f"6.2.3, nível {k}: {faltam} vão(s) sem nó de montante na cota — sem força")
            r.memoria.append(f"Nível {k}: carga horizontal de trabalho (6.2.3) {eixo}: "
                             f"{_tot(m, HT[k][eixo]):.2f} kN (50 % no vizinho: {_tot(m, HT50[k][eixo]):.2f} kN)")
    barras = C.barras_vento(m, t)
    zs = [geo["z"][k] for k in niveis]
    VT, VM = {}, {}
    for d in C.DIRECOES:
        cs = D.CS_PARALELO if d[1] == "U" else op.cs_normal
        VT[d] = f"{C.PREFIXO}VS{d.replace('+', 'P').replace('-', 'N')}"
        tt = C.vento(m, geo, barras, zs, VT[d], d, D.Q_SERVICO, cs, D.FAIXA_SERVICO)
        r.memoria.append(f"Vento de serviço {d} (6.2.7.4.2): q = {D.Q_SERVICO:g} kN/m², cs = {cs:g}, cf = {D.CF:g}, "
                         f"faixa {D.FAIXA_SERVICO:g} mm → {tt:.2f} kN")
        if q_max > 0:
            VM[d] = f"{C.PREFIXO}VM{d.replace('+', 'P').replace('-', 'N')}"
            tm = C.vento(m, geo, barras, zs, VM[d], d, q_max, cs, D.FAIXA_MAXIMO)
            r.memoria.append(f"Vento máximo {d} (6.2.7.4.1): q = {q_max:.3g} kN/m² ({op.fator_estatistico:g} × "
                             f"{op.q50:g}), cs = {cs:g}, faixa {D.FAIXA_MAXIMO:g} mm → {tm:.2f} kN")
    if q_max <= 0:
        r.avisos.append("Sem vento máximo (q = 0): as combinações fora de serviço ficam só com o peso próprio")
    ic = None
    if op.icamento:
        x = op.icamento
        ic = C.icamento(m, int(x["no"]), float(x["peso"]), bool(x.get("motorizado")), bool(x.get("horizontal")), geo)
        r.memoria.append(f"Item içado (6.2.8): {x['peso']:g} kN" + (" × 1,2 (meio motorizado)" if x.get("motorizado")
                                                                   else "") + (", 10 % na horizontal" if x.get("horizontal") else ""))
    gc = C.protecao_lateral(m, geo, op.guarda_corpo, op.rodape)
    IMP = {}
    n_u, n_v = len(geo["xu"]), len(geo["xv"])
    tan = {"U": D.tan_psi_n(op.tan_psi, n_u), "V": D.tan_psi_n(op.tan_psi, n_v)}
    if op.imperfeicao:
        fontes = {"G": perm, **{Q1[k]: [Q1[k]] for k in Q1}, **{Q2[k]: [Q2[k]] for k in Q2}}
        if ic:
            fontes[ic["vertical"]] = [ic["vertical"]]
        for p in serv:
            fontes[p] = [p]
        for chave, fs in fontes.items():
            if not fs:
                continue
            IMP[chave] = {}
            for eixo in ("U", "V"):
                nm = f"{C.PREFIXO}IMP_{chave.removeprefix(C.PREFIXO)}_{eixo}"
                _, ign = C.imperfeicao(m, fs, nm, geo[eixo], tan[eixo])
                IMP[chave][eixo] = nm
                if ign and eixo == "U":
                    r.avisos.append(f"Imperfeição: {ign} carga(s) de área de {chave} sem força horizontal equivalente")
        r.memoria.append(f"Imperfeição (10.2.2.2): tan ψ = {op.tan_psi:g}; eq. (7) com n = {n_u} montantes em U → "
                         f"tan ψn = {tan['U']:.4f}; n = {n_v} em V → {tan['V']:.4f}")
    r.padroes = [p for p in m.padroes if p.startswith(C.PREFIXO)]
    casos = _combinacoes(op, cl, perm, serv, niveis, Q1, Q2, HT, HT50, VT, VM, ic, gc, IMP)
    r.combos = _gravar(m, casos, op)
    r.memoria.append(D.explicacoes()["segunda_ordem"])
    return r


def _tot(m, nome) -> float:
    import numpy as np
    return float(np.linalg.norm(sum((F[:3] for _, F in m.padroes[nome].nos), np.zeros(3)))) / 1e3


def _combinacoes(op, cl, perm, serv, niveis, Q1, Q2, HT, HT50, VT, VM, ic, gc, IMP) -> list:
    """[(descrição, [(padrão, fator característico, acidental?)])]."""
    out = []

    def imp(chave, eixo, s, f):
        return [(IMP[chave][eixo], s * f, False)] if chave in IMP else []
    base = [(p, 1.0, False) for p in perm]
    for d in C.DIRECOES:
        s, eixo = (1.0 if d[0] == "+" else -1.0), d[1]
        g_imp = imp("G", eixo, s, 1.0)
        ic_c = []
        if ic:
            ic_c = [(ic["vertical"], 1.0, False)] + imp(ic["vertical"], eixo, s, 1.0)
            if eixo in ic["horizontal"]:
                ic_c.append((ic["horizontal"][eixo], s, False))
        sv = [(p, 1.0, False) for p in serv] + [x for p in serv for x in imp(p, eixo, s, 1.0)]
        for k in niveis:
            viz = next((n for n in niveis if n > k), None)
            viz = viz if viz is not None else next((n for n in reversed(niveis) if n < k), None)
            adj = ([(Q1[viz], D.ADJACENTE, False)] + imp(Q1[viz], eixo, s, D.ADJACENTE)) if viz is not None else []
            for carga, nome_c in [(Q1, "q1")] + ([(Q2, "q2")] if Q2 else []):
                prin = [(carga[k], 1.0, False)] + imp(carga[k], eixo, s, 1.0)
                cab = f"serviço: {nome_c} no nível {k}" + (f" + 50 % de q1 no nível {viz}" if viz is not None else "")
                out.append((f"{cab} + vento de serviço {d}", base + g_imp + prin + adj + ic_c + sv + [(VT[d], 1.0, False)]))
                ht = [(HT[k][eixo], s, False)] + ([(HT50[viz][eixo], s, False)] if viz is not None else [])
                out.append((f"{cab} + carga horizontal de trabalho {d}", base + g_imp + prin + adj + ic_c + sv + ht))
            pct = cl["fora_de_servico"]
            if pct > 0 and d in VM:
                out.append((f"fora de serviço: {pct:.0%} de q1 no nível {k} + vento máximo {d}",
                            base + g_imp + [(Q1[k], pct, False)] + imp(Q1[k], eixo, s, pct) + [(VM[d], 1.0, False)]))
        out.append((f"serviço sem carga de plataforma (6.2.9.2) + vento de serviço {d}",
                    base + g_imp + ic_c + sv + [(VT[d], 1.0, False)]))
        if d in VM:
            out.append((f"fora de serviço sem carga de plataforma + vento máximo {d}", base + g_imp + [(VM[d], 1.0, False)]))
    if "baixo" in gc:
        out.append(("guarda-corpo: 1,25 kN para baixo (acidental, 6.2.5.1)", base + [(gc["baixo"], 1.0, True)]))
    for ch, txt in (("hor", "0,3 kN horizontal (6.2.5.2)"), ("cima", "0,3 kN para cima (6.2.5.3)"),
                    ("rodape", "rodapé 0,15 kN horizontal (6.2.5.2)")):
        if ch in gc:
            out.append((f"guarda-corpo: {txt}", base + [(gc[ch], 1.0, False)]))
    return out


def _gravar(m, casos: list, op: Opcoes) -> dict:
    out = {}
    n = 0
    vistos = set()
    for desc, lst in casos:
        soma: dict = {}
        acid: dict = {}
        for p, f, a in lst:
            soma[p] = soma.get(p, 0.0) + f
            acid[p] = a
        chave = tuple(sorted((p, round(f, 9)) for p, f in soma.items() if abs(f) > 1e-12))
        if not chave or chave in vistos:
            continue
        vistos.add(chave)
        n += 1
        for pref, ativo in ((CALC, op.calculo), (CARAC, op.caracteristica)):
            if not ativo:
                continue
            nome = f"{pref}{n:02d}"
            fat = (lambda p: D.GAMA_F_ACIDENTAL if acid[p] else D.GAMA_F) if pref == CALC else (lambda p: D.GAMA_F_ELS)
            m.combos[nome] = {"tipo": "Linear Add", "aco": None, "casos": [(p, round(f * fat(p), 9)) for p, f in chave],
                              "descricao": f"EN 12811-1 {'cálculo' if pref == CALC else 'característica'} — {desc}"}
            out[nome] = m.combos[nome]["descricao"]
    return out


# ---------------------------------------------------------------- abraçadeiras em 2ª ordem

def gemea(nome: str) -> str:
    """ENU07 ↔ ENK07."""
    return (CARAC if nome.startswith(CALC) else CALC) + nome[3:]


def verificar_abracadeiras(proj, combos, classe="B", gama_f=1.5, gama_m=1.1, motor="interno", progresso=None) -> dict:
    """nucleo.abracadeiras.verificar com as combinações EN em 2ª ordem (10.3.1): ENU (já majoradas) com γF = 1,0 e a
    análise "2a"; ENK cuja ENU foi marcada saem (seriam a mesma conta); ENK sozinha roda em "2a" com γF do usuário;
    as demais combinações seguem como antes (1ª ordem, γF do usuário). Sem combinação EN: igual a verificar."""
    from nucleo import abracadeiras as AB
    combos = list(combos or proj.combos)
    enu = [c for c in combos if eh_combo_en(c) and c.startswith(CALC)]
    enk = [c for c in combos if eh_combo_en(c) and c.startswith(CARAC) and gemea(c) not in enu]
    outras = [c for c in combos if not eh_combo_en(c)]
    if not enu and not enk:
        return AB.verificar(proj, combos, classe, gama_f, gama_m, motor, progresso=progresso)
    partes = []
    for cs, gf, an in ((enu, 1.0, "2a"), (enk, gama_f, "2a"), (outras, gama_f, "1a")):
        if cs:
            partes.append(AB.verificar(proj, cs, classe, gf, gama_m, motor, analise=an, progresso=progresso))
    res = partes[0]
    for p in partes[1:]:
        res["abracadeiras"] = [a if a["razao"] >= b["razao"] else b for a, b in zip(res["abracadeiras"], p["abracadeiras"])]
        res["combos"] = res["combos"] + p["combos"]
        res["tubos_en"] = _juntar_tubos(res.get("tubos_en"), p.get("tubos_en"))
    res["gama_f"] = gama_f
    res["avisos_en"] = [f"{D.NORMA} 10.3.1: combinações EN em 2ª ordem (P-Delta)"
                        + (f"; {len(enu)} ENU já majoradas (γF 1,5) verificadas com γF = 1,0" if enu else "")]
    return res


def _juntar_tubos(a: dict | None, b: dict | None) -> dict | None:
    """Tubos pela equação (9) de duas partes (2ª ordem EN e 1ª ordem): a pior razão de cada barra (16/dez — sem isto
    o resultado dos tubos ficava só com a primeira parte)."""
    if not a or not b:
        return a or b
    pior = {x["barra"]: x for x in a["tubos"]}
    for x in b["tubos"]:
        if x["barra"] not in pior or x["razao"] > pior[x["barra"]]["razao"]:
            pior[x["barra"]] = x
    return {**a, "tubos": [pior[f] for f in sorted(pior)], "combos": a["combos"] + b["combos"]}
