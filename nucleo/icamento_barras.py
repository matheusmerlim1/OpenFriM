"""Barras do içamento pela AISC 360-16 LRFD (capítulos E, F, G e H1-1, com B1 do Apêndice 8) — pacote
"DNV-ST-N001 + AISC 360-16 LRFD (completo)" (nucleo/icamento_criterios.py).

Esforços: os de 1ª ordem da combinação ICAM_ESTATICO (peso × contingência) multiplicados, estação por estação, por
k = γf·DAF·SKL (DNV-ST-N001 16.8.2.4, Tab. 16-1, 16.2.6) e pelo γc da Tab. 16-5 pela distância ao olhal ativo mais
próximo (≤ distância escolhida → 1,15; além → 1,00). Análise linear: multiplicar os esforços = multiplicar as cargas.

B1 (Apêndice 8, A-8-3): B1 = Cm/(1 − α·Pr/Pe1) ≥ 1, α = 1,0 (LRFD), só em barra comprimida; Pe1 = π²·EI*/(K·L)²,
EI* = 0,8·τb·EI (análise direta, como o Steel Frame Design do SAP2000; τb pela C2-2a/b com Pns = Fy·A); Cm = 1,0
com carga transversal entre as pontas (cortante variando ao longo da barra), senão 0,6 − 0,4·M1/M2 (A-8-4). B2 = 1,0:
a peça pendurada não tem pórtico deslocável — o equilíbrio vem das lingas e a estabilização no gancho tem reação ≈ 0.
Com análise de 2ª ordem (analise ≠ "1a") os esforços já têm o efeito P-δ do motor e B1 = 1,0.

Resistências: as funções de nucleo/normas/aisc360_16.py (E, F, H1-1) e nucleo/normas/cortante.py (G) com φ do
LRFD — a verificação geral das barras (comparada ao SAP2000) não muda. Corrosão: seção fechada (tubo circular ou
retangular Box/Tube) perde corrosao_mm na face interna (faces = "internas") ou nas duas (faces = "todas", que também
reduz I e U em todas as faces); propriedades da seção reduzida pelas fórmulas de nucleo/edicao/secoes.
secao_parametrica (sem raios; o tubo retangular de canto vivo, como o SAP2000 o dimensiona)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from .texto_br import num as _n

COMBO = "ICAM_ESTATICO"
COLUNAS = ["Barra", "Seção", "L (mm)", "γc", "B1x", "B1y", "Pr (kN)", "Mrx (kN·m)", "Mry (kN·m)", "Eq.",
           "H1-1", "Cortante (G)", "UF"]


def secao_corroida(s: dict, c: float, faces: str) -> dict:
    """Seção (campos do SAP2000) descontada da corrosão; a mesma se não se aplica."""
    from nucleo.edicao.secoes import secao_parametrica
    forma = str(s.get("Shape", ""))
    if c <= 0 or faces == "nenhuma":
        return s
    nome, mat = s.get("SectionName", "X"), s.get("Material", "")
    if forma == "Pipe":
        D, t = float(s["t3"]), float(s["tw"])
        D2, t2 = (D, t - c) if faces == "internas" else (D - 2 * c, t - 2 * c)
        if t2 <= 0:
            raise ValueError(f"seção {nome}: a corrosão consome a parede do tubo")
        return dict(s, **secao_parametrica(nome, "Pipe", mat, D2, tw=t2))
    if forma == "Box/Tube":                         # tubo retangular (24/dez): paredes −c (internas) ou −2c e
        d, bf, tf, tw = (float(s[k]) for k in ("t3", "t2", "tf", "tw"))     # dimensões externas −2c (todas)
        d, bf, tf, tw = (d, bf, tf - c, tw - c) if faces == "internas" else (d - 2 * c, bf - 2 * c, tf - 2 * c,
                                                                              tw - 2 * c)
        if min(tf, tw) <= 0:
            raise ValueError(f"seção {nome}: a corrosão consome a parede do tubo")
        out = {k: v for k, v in s.items() if k != "FromFile"}          # dimensões reduzidas: não é a tabelada
        return dict(out, **secao_parametrica(nome, "Box", mat, d, bf, tf, tw))
    if faces == "todas" and forma in ("I/Wide Flange", "Channel"):
        d, bf, tf, tw = (float(s[k]) - 2 * c for k in ("t3", "t2", "tf", "tw"))
        return dict(s, **secao_parametrica(nome, "I" if forma.startswith("I") else "C", mat, d, bf, tf, tw))
    return s


def _cm(pts: list[dict], comp: str, vcomp: str) -> float:
    """Cm (Apêndice 8.2): 1,0 com carga transversal; senão 0,6 − 0,4·M1/M2 (M1/M2 > 0 em curvatura reversa)."""
    vs = [p[vcomp] for p in pts]
    vmax = max(abs(v) for v in vs)
    if max(vs) - min(vs) > 1e-3 * vmax + 1.0:
        return 1.0
    mi, mj = pts[0][comp], pts[-1][comp]
    m2 = max(abs(mi), abs(mj))
    if m2 <= 0:
        return 1.0
    razao = -math.copysign(1.0, mi * mj) * min(abs(mi), abs(mj)) / m2 if mi * mj else 0.0
    return 0.6 - 0.4 * razao


def b1(sec, E: float, Fy: float, L: float, pts: list[dict]) -> dict:
    """B1 em torno de x (M3) e de y (M2) — A-8-3 com EI* = 0,8·τb·EI e K = comprimento destravado da seção."""
    Pr = max(0.0, -min(p["P"] for p in pts))
    out = {"Pr": Pr, "tau": 1.0, "B1x": 1.0, "B1y": 1.0, "Cmx": 1.0, "Cmy": 1.0, "Pe1x": math.inf, "Pe1y": math.inf}
    if Pr <= 0 or L <= 0:
        return out
    a = Pr / (Fy * sec.A)
    tau = 1.0 if a <= 0.5 else 4 * a * (1 - a)
    out["tau"] = tau
    for e, inercia, k, comp, vc in (("x", sec.Ix, sec.kx, "M3", "V2"), ("y", sec.Iy, sec.ky, "M2", "V3")):
        Pe1 = math.pi ** 2 * 0.8 * tau * E * inercia / (k * L) ** 2
        Cm = _cm(pts, comp, vc)
        out[f"Pe1{e}"], out[f"Cm{e}"] = Pe1, Cm
        out[f"B1{e}"] = math.inf if Pr >= Pe1 else max(1.0, Cm / (1 - Pr / Pe1))
    return out


def _uma(sec, mat: dict, L: float, pts: list[dict], com_b1: bool) -> dict:
    from nucleo.normas import cortante
    from nucleo.normas.aisc360_16 import PHI, verificar_barra
    E, nu, Fy = mat["E"], mat.get("nu", 0.3), mat["Fy"]
    amp = b1(sec, E, Fy, L, pts) if com_b1 else b1(sec, E, Fy, 0.0, pts)
    if math.isinf(amp["B1x"]) or math.isinf(amp["B1y"]):
        return {"razao": math.inf, "eq": "A-8-3 (Pr ≥ Pe1)", "h1": math.inf, "rv": 0.0, "b1": amp, "det": {},
                "estacao": 0.0}
    ampl = [dict(p, M3=p["M3"] * amp["B1x"], M2=p["M2"] * amp["B1y"]) for p in pts]
    r = verificar_barra(sec, E, nu, Fy, L, {COMBO: ampl}, metodo="LRFD")
    Vc = cortante.resistencias(sec, E, Fy, L, lambda k: PHI[k])
    rv, eqv = 0.0, ""
    if Vc is not None:
        rv, eqv, _ = cortante.razao(Vc, max(abs(p["V2"]) for p in pts), max(abs(p["V3"]) for p in pts))
    eq = r.tipo if r.razao >= rv else eqv
    return {"razao": max(r.razao, rv), "eq": eq, "h1": r.razao, "rv": rv, "b1": amp, "det": r.detalhes,
            "estacao": r.estacao, "eq_h1": r.tipo}


def verificar(proj, cfg: dict, op: dict, k_base: float, analise: str = "1a", motor: str = "interno") -> tuple:
    """→ (entrada da verificação "barras" do pacote, {barra: resultado no formato de Projeto.verificar_aisc})."""
    from nucleo.conversor_sap import FORMAS_VERIFICADAS
    from nucleo.detalhes_barra import estacoes_por_barra
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.normas.destravado import fatores
    m = proj.sap
    rod = proj.rodadas.get((COMBO, analise)) or proj.rodar(COMBO, analise, motor)
    est = estacoes_por_barra(proj, rod)
    ks = fatores(m, set())
    olh = np.array([m.juntas[j] for j in cfg["olhais"]], float)
    dist, c, faces = float(op["distancia_gc"]), float(op["corrosao_mm"]), str(op["corrosao_faces"])
    from nucleo.sap.props_sap import de_projeto
    formas = FORMAS_VERIFICADAS + ("Angle", "Double Angle", "Box/Tube")
    barras, linhas, sem = {}, [], set()
    for f, b in sorted(m.barras.items()):
        if f in cfg["lingas"] or f not in est:
            continue
        s = m.secoes[b["secao"]]
        if str(s.get("Shape", "")) not in formas:
            sem.add(str(s.get("Shape", "")))
            continue
        mat = m.materiais[s["Material"]]
        kx, ky, kz = ks.get(f, (1.0, 1.0, 1.0))
        sc = secao_corroida(s, c, faces)
        sc = de_projeto(sc, b["secao"]) if sc.get("Shape") == "Box/Tube" else sc   # como a verificação geral
        sec = replace(Secao.do_sap(sc), kx=kx, ky=ky, kz=kz)
        Pi, Pj = (np.asarray(m.juntas[b[k]], float) for k in ("i", "j"))
        L = float(np.linalg.norm(Pj - Pi))
        pts, gcs = [], []
        for p in est[f]:
            pos = Pi + (p["x"] / L if L else 0.0) * (Pj - Pi)
            gc = 1.15 if float(np.min(np.linalg.norm(olh - pos, axis=1))) <= dist + 1e-6 else 1.0
            gcs.append(gc)
            k = k_base * gc
            pts.append({"x": p["x"], **{q: p[q] * k for q in ("P", "V2", "V3", "T", "M2", "M3")}})
        r = _uma(sec, mat, L, pts, analise == "1a")
        gc = max(gcs)
        det = r["det"]
        barras[f] = {"secao": b["secao"], "L": L, "Lx": L * kx, "Ly": L * ky, "razao": r["razao"], "eq": r["eq"],
                     "combo": COMBO, "estacao": r["estacao"], "metodo": "LRFD", "norma": "AISC 360-16",
                     "detalhes": dict(det, B1=r["b1"], gama_c=gc, k=k_base * gc, razao_v=r["rv"])}
        linhas.append([m.nome_barra(f), b["secao"], L, gc, r["b1"]["B1x"], r["b1"]["B1y"],
                       det.get("Pr", 0.0) / 1e3, det.get("Mrx", 0.0) / 1e6, det.get("Mry", 0.0) / 1e6,
                       r["eq"], r["h1"], r["rv"], r["razao"]])
    linhas.sort(key=lambda x: -x[-1])
    rz = max((x[-1] for x in linhas), default=0.0)
    nota = (f"Esforços de 1ª ordem de {COMBO} × γf·DAF·SKL = {_n(k_base, 3)} × γc (1,15 até {_n(dist, 0)} mm "
            "de um olhal ativo; 1,00 no resto); momentos × B1 (Ap. 8, EI* = 0,8·τb·EI; B2 = 1,0). UF = maior entre "
            "H1-1 (capítulos E e F) e cortante (capítulo G), LRFD.")
    if analise != "1a":
        nota += " Análise de 2ª ordem: B1 = 1,0 (o efeito P-δ vem do motor)."
    if c > 0 and faces != "nenhuma":
        nota += (f" Corrosão de {_n(c, 1)} mm por face interna descontada da parede dos tubos." if faces == "internas"
                 else f" Corrosão de {_n(c, 1)} mm por face descontada de todas as faces.")
    if sem:
        nota += f" Formas fora do capítulo verificado: {', '.join(sorted(sem))}."
    entrada = {"titulo": "Barras — AISC 360-16 LRFD (E, F, G, H1-1, B1)", "colunas": list(COLUNAS),
               "linhas": linhas, "razao_max": rz, "atende": rz <= 1.0, "nota": nota}
    return entrada, barras
