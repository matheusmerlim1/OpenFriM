"""Propriedades desenvolvidas do perfil COMPOSTO (seção "General" com as partes, nucleo.perfil_composto — 20/dez) para
a memória de cálculo: contorno real de cada parte (como o modelo usa), e por parte a área, o centro e as inércias
próprias; o teorema dos eixos paralelos (Steiner) até o centroide G do conjunto; módulos elásticos e plásticos; raios
de giração; J pela fórmula de Bredt da célula fechada (solda contínua) ou soma das partes abertas; Cw = 0.

As integrais são as mesmas do modelo (nucleo.perfis_sw, pelo contorno poligonal), por isso o calculado bate com o
valor do modelo. Origem das coordenadas: canto inferior esquerdo do retângulo que envolve a seção; x = eixo 3
(horizontal), y = eixo 2 (vertical); I33 = ∫y²dA, I22 = ∫x²dA (como secao_props)."""
from __future__ import annotations

import math

import numpy as np

from nucleo.memoria_calculo.documento import _n
from nucleo.memoria_calculo.secao_props import BEER, BEER_MM, ROARK, Desenvolvimento


def _plastico(aneis, eixo: int) -> tuple[float, float, float]:
    """(posição da LNP, distância da LNP ao centroide da metade de cima/direita, idem da de baixo/esquerda)."""
    from nucleo import perfis_sw as PS
    tot = PS._integrais(aneis)
    A = tot[0]
    lo = min(a[:, eixo].min() for a in aneis)
    hi = max(a[:, eixo].max() for a in aneis)
    for _ in range(60):
        c = (lo + hi) / 2
        lo, hi = (c, hi) if PS._metade(aneis, eixo, c)[0] > A / 2 else (lo, c)
    c = (lo + hi) / 2
    _, m_sup = PS._metade(aneis, eixo, c)
    m_tot = (tot[1] if eixo == 0 else tot[2]) - c * A
    return c, m_sup / (A / 2), (m_sup - m_tot) / (A / 2)


def _soma(v, casas=1):
    return " + ".join(f"({_n(t, casas)})" if t < 0 else _n(t, casas) for t in v)


def desenvolver(s: dict) -> Desenvolvimento | None:
    """Contas do perfil composto (None se as partes não montam — perfil de catálogo removido, etc.)."""
    from nucleo import perfil_composto as PC
    from nucleo import perfis_sw as PS
    try:
        mt = PC.montar(s["Composto"], s.get("CompostoDados"))
    except (ValueError, KeyError, TypeError):
        return None
    por = mt["aneis"]
    o = np.vstack([a for rs in por for a in rs]).min(axis=0)
    por0 = [[a - o for a in rs] for rs in por]                    # origem no canto inferior esquerdo
    tudo = [a for rs in por0 for a in rs]
    dv = Desenvolvimento("General", "partes do perfil composto (contorno real)")
    dv.poligonos = por0
    dv.nomes = [PC.rotulo(p) for p in mt["partes"]]
    pp = [PS.propriedades(rs) for rs in por0]
    A = sum(p["A"] for p in pp)
    xg, yg = sum(p["A"] * p["cx"] for p in pp) / A, sum(p["A"] * p["cy"] for p in pp) / A
    for k, (nm, p) in enumerate(zip(dv.nomes, pp), 1):
        dy, dx = p["cy"] - yg, p["cx"] - xg
        dv.linhas.append([f"{k} – {nm}", p["A"], p["cx"], p["cy"], p["I33"], p["A"] * dy ** 2, p["I22"],
                          p["A"] * dx ** 2, p["I23"] + p["A"] * dx * dy])
    ids = range(1, len(pp) + 1)
    dv.txt("Área — soma das partes [" + BEER + ", cap. 5]:")
    dv.eq("A = " + " + ".join(f"A.{k}" for k in ids) + f" = {_soma([p['A'] for p in pp])} = {_n(A, 1)}'mm^2")
    dv.txt("Centroide G, medido a partir do canto inferior esquerdo do retângulo que envolve a seção [" + BEER + "]:")
    dv.eq("x.G = (" + " + ".join(f"A.{k}*x.{k}" for k in ids) + ")/A = ("
          + " + ".join(f"{_n(p['A'], 1)}*{_n(p['cx'], 3)}" for p in pp) + f")/{_n(A, 1)} = {_n(xg, 3)}'mm")
    dv.eq("y.G = (" + " + ".join(f"A.{k}*y.{k}" for k in ids) + ")/A = ("
          + " + ".join(f"{_n(p['A'], 1)}*{_n(p['cy'], 3)}" for p in pp) + f")/{_n(A, 1)} = {_n(yg, 3)}'mm")
    I33 = sum(ln[4] + ln[5] for ln in dv.linhas)
    I22 = sum(ln[6] + ln[7] for ln in dv.linhas)
    I23 = sum(ln[8] for ln in dv.linhas)
    dv.txt("Momentos de inércia pelo teorema dos eixos paralelos (Steiner), I = Σ (I próprio + A·d²) [" + BEER
           + ", cap. 9]:")
    dv.eq(f"I.33 = {' + '.join(f'({_n(ln[4], 0)} + {_n(ln[5], 0)})' for ln in dv.linhas)} = {_n(I33, 0)}'mm^4")
    dv.eq(f"I.22 = {' + '.join(f'({_n(ln[6], 0)} + {_n(ln[7], 0)})' for ln in dv.linhas)} = {_n(I22, 0)}'mm^4")
    if abs(I23) > 1e-6 * math.sqrt(I33 * I22):
        dv.eq(f"I.23 = {_soma([ln[8] for ln in dv.linhas], 0)} = {_n(I23, 0)}'mm^4")
    xmax, ymax = max(a[:, 0].max() for a in tudo), max(a[:, 1].max() for a in tudo)
    dv.cotas = {"t3": ymax, "t2": xmax}
    St, Sb, Sl, Sr = I33 / (ymax - yg), I33 / yg, I22 / xg, I22 / (xmax - xg)
    dv.txt("Módulos elásticos — S = I / distância do centroide à fibra mais afastada [" + BEER_MM + "]:")
    dv.eq(f"S.33sup = I.33/(d - y.G) = {_n(I33, 0)}/({_n(ymax, 2)} - {_n(yg, 3)}) = {_n(St, 1)}'mm^3")
    dv.eq(f"S.33inf = I.33/y.G = {_n(I33, 0)}/{_n(yg, 3)} = {_n(Sb, 1)}'mm^3")
    dv.eq(f"S.22esq = I.22/x.G = {_n(I22, 0)}/{_n(xg, 3)} = {_n(Sl, 1)}'mm^3")
    dv.eq(f"S.22dir = I.22/(b - x.G) = {_n(I22, 0)}/({_n(xmax, 2)} - {_n(xg, 3)}) = {_n(Sr, 1)}'mm^3")
    dv.txt("Módulos plásticos — a linha neutra plástica divide a área ao meio [AISC 360-16, F2-1; NBR 8800:2008, "
           "Anexo G]:")
    dv.eq(f"A/2 = {_n(A / 2, 1)}'mm^2")
    yp, ys, yi = _plastico(tudo, 1)
    xp, xd, xe = _plastico(tudo, 0)
    Z33, Z22 = A / 2 * (yi + ys), A / 2 * (xe + xd)
    dv.txt("Eixo 3 [AISC 360-16, F2-1]:")
    dv.eq(f"y.p = {_n(yp, 3)}'mm")
    dv.eq(f"Z.33 = A/2*(y.i + y.s) = {_n(A / 2, 1)}*({_n(yi, 3)} + {_n(ys, 3)}) = {_n(Z33, 1)}'mm^3")
    dv.txt("Eixo 2 [AISC 360-16, F2-1]:")
    dv.eq(f"x.p = {_n(xp, 3)}'mm")
    dv.eq(f"Z.22 = A/2*(x.e + x.d) = {_n(A / 2, 1)}*({_n(xe, 3)} + {_n(xd, 3)}) = {_n(Z22, 1)}'mm^3")
    dv.txt("Raios de giração, r = √(I/A) [AISC 360-16, E3; NBR 8800:2008, Anexo E]:")
    dv.eq(f"r.33 = sqrt(I.33/A) = sqrt({_n(I33, 0)}/{_n(A, 1)}) = {_n(math.sqrt(I33 / A), 2)}'mm")
    dv.eq(f"r.22 = sqrt(I.22/A) = sqrt({_n(I22, 0)}/{_n(A, 1)}) = {_n(math.sqrt(I22 / A), 2)}'mm")
    J = _torcao(dv, mt, o)
    dv.txt("Empenamento do perfil composto desprezado [" + ROARK + "]:")
    dv.eq("C.w = 0")
    cd = s.get("CompostoDados") or {}
    if cd.get("fechada") and cd.get("x0_calc") is not None:
        dv.txt("Centro de cisalhamento em relação a G, pela célula fechada [" + ROARK + "]:")
        dv.eq(f"x.0 = {_n(cd['x0_calc'], 2)}'mm")
        dv.eq(f"y.0 = {_n(cd['y0_calc'], 2)}'mm")
    dv.valores = {"Area": A, "I33": I33, "I22": I22, "I23": I23, "S33": min(St, Sb), "S22": min(Sl, Sr),
                  "Z33": Z33, "Z22": Z22, "r33": math.sqrt(I33 / A), "r22": math.sqrt(I22 / A), "TorsConst": J,
                  "Cw": 0.0}
    return dv


def _torcao(dv, mt, o) -> float:
    """J: Bredt da célula + J aberto do que sobra das partes (solda contínua) ou soma das partes abertas."""
    from nucleo import perfil_composto_celula as CEL
    js = [float(x.get("TorsConst", 0) or 0) for x in mt["secoes"]]
    ids = range(1, len(js) + 1)
    aberto = sum(js)
    if not (mt["opcoes"]["solda_continua"] and mt["celulas"]):
        dv.txt("Constante de torção da seção aberta — soma das partes [" + ROARK + "]:")
        dv.eq("J = " + " + ".join(f"J.{k}" for k in ids) + f" = {_soma(js)} = {_n(aberto, 1)}'mm^4")
        return aberto
    bs = [CEL.bredt(c, mt["aneis"]) for c in mt["celulas"]]
    dv.linhas_media = [b["linha"] - o for b in bs]
    dv.txt("Constante de torção da célula fechada (fórmula de Bredt), na linha média das paredes [" + ROARK + "]:")
    for b in bs:
        lad = np.linalg.norm(np.roll(b["linha"], -1, axis=0) - b["linha"], axis=1)
        dv.eq(f"A.m = {_n(b['Am'], 1)}'mm^2")
        dv.eq("s.t = " + " + ".join(f"{_n(c, 2)}/{_n(t, 3)}" for c, t in zip(lad, b["t"])) + f" = {_n(b['ds_t'], 3)}")
        dv.eq(f"J.B = 4*A.m^2/s.t = 4*{_n(b['Am'], 1)}^2/{_n(b['ds_t'], 3)} = {_n(b['J'], 0)}'mm^4")
    jb, jc = sum(b["J"] for b in bs), sum(b["ab"] for b in bs)
    J = jb + max(aberto - jc, 0.0)
    dv.txt("Parcela aberta das partes fora da célula [" + ROARK + "]:")
    dv.eq("J.p = " + " + ".join(f"J.{k}" for k in ids) + f" = {_soma(js)} = {_n(aberto, 1)}'mm^4")
    lt = [(c, t) for b in bs for c, t in zip(np.linalg.norm(np.roll(b["linha"], -1, axis=0) - b["linha"], axis=1),
                                             b["t"])]
    dv.eq("J.c = (" + " + ".join(f"{_n(c, 2)}*{_n(t, 3)}^3" for c, t in lt) + f")/3 = {_n(jc, 1)}'mm^4")
    dv.eq(f"J = J.B + J.p - J.c = {_n(jb, 0)} + {_n(aberto, 1)} - {_n(jc, 1)} = {_n(J, 0)}'mm^4")
    return J


def figura(ax, dv):
    """Desenha as partes (contorno real, numeradas), a linha média da célula e as cotas totais; devolve (xg, yg, L)."""
    from matplotlib import patches
    from matplotlib.path import Path as MPath
    from nucleo import perfis_sw as PS
    from nucleo.memoria import br
    from nucleo.memoria_calculo.secao_memoria import _cota
    W, H = dv.cotas["t2"], dv.cotas["t3"]
    D = max(W, H)
    A = sum(ln[1] for ln in dv.linhas)
    xg = sum(ln[1] * ln[2] for ln in dv.linhas) / A
    yg = sum(ln[1] * ln[3] for ln in dv.linhas) / A
    for k, rs in enumerate(dv.poligonos, 1):
        for a in rs:
            furo = PS.area_assinada(a) < 0                         # anéis orientados: furo no sentido horário
            ax.add_patch(patches.Polygon(a, closed=True, fc="white" if furo else "#c9d3dd", ec="black", lw=1,
                                         zorder=2 if furo else 1))
        caminho = MPath(max(rs, key=lambda a: abs(PS.area_assinada(a))))
        lo, hi = np.vstack(rs).min(axis=0), np.vstack(rs).max(axis=0)
        gx, gy = np.meshgrid(np.linspace(lo[0], hi[0], 61), np.linspace(lo[1], hi[1], 61))
        pts = np.c_[gx.ravel(), gy.ravel()]
        pts = pts[caminho.contains_points(pts)]
        longe = pts[((pts - [xg, yg]) ** 2).sum(axis=1) > (0.15 * D) ** 2]   # nº fora do G e dos eixos
        pts = longe if len(longe) else pts
        c = np.array([ln[2:4] for ln in dv.linhas][k - 1], float)
        p = pts[np.argmin(((pts - c) ** 2).sum(axis=1))] if len(pts) else c
        ax.text(p[0], p[1], str(k), fontsize=7, ha="center", va="center", zorder=5,
                bbox=dict(boxstyle="circle,pad=0.15", fc="white", ec="#555", lw=0.6))
    for m in getattr(dv, "linhas_media", []):
        ax.add_patch(patches.Polygon(m, closed=True, fill=False, ec="#1f4e79", lw=0.7, ls="--", zorder=3))
    e = 0.16 * D
    _cota(ax, (-e, 0), (-e, H), f"d = {br(H, 2)}", (-0.09 * D, 0))
    _cota(ax, (0, H + e), (W, H + e), f"b = {br(W, 2)}", (0, 0.06 * D))
    pa = np.vstack([a for rs in dv.poligonos for a in rs])
    for x in (0, W):                                          # linhas de chamada a partir dos pontos extremos
        q = pa[np.isclose(pa[:, 0], x, atol=1e-6)]
        if len(q):
            ax.plot([x, x], [q[:, 1].max(), H + 1.1 * e], color="#888", lw=0.5)
    for y in (0, H):
        q = pa[np.isclose(pa[:, 1], y, atol=1e-6)]
        if len(q):
            ax.plot([q[:, 0].min(), -1.1 * e], [y, y], color="#888", lw=0.5)
    ax.text(W / 2, -0.4 * D, "\n".join(f"{k} – {nm}" for k, nm in enumerate(dv.nomes, 1)), fontsize=7,
            ha="center", va="top")
    ax.set_xlim(-0.55 * D, W + 0.75 * D)
    ax.set_ylim(-0.4 * D - 0.12 * D * len(dv.nomes), H + 0.45 * D)
    return xg, yg, D / 2
