"""Figura de resultados da verificação (como nas memórias de cálculo): planta/elevação com cada barra colorida pela
faixa do índice de utilização U (0–0,5 / 0,5–0,7 / 0,7–0,9 / 0,9–1,0 / > 1,0), o valor escrito na barra, apoios como
triângulos, pilares verticais (que na planta viram ponto) como círculos, barra de cores em faixas à direita e a
legenda embaixo. Uma ou mais vistas lado a lado (planta geral + detalhe da região mais solicitada)."""
from __future__ import annotations

from pathlib import Path

import numpy as np

LIMITES = [0.5, 0.7, 0.9, 1.0]
CORES = ["#00e5ff", "#22b14c", "#ffee00", "#ff8c00", "#e00000"]      # ciano, verde, amarelo, laranja, vermelho
COR_APOIO = "#c0392b"
EIXOS = {"XY": (0, 1), "XZ": (0, 2), "YZ": (1, 2)}
NOME_PLANO = {"XY": "Planta", "XZ": "Elevação XZ", "YZ": "Elevação YZ"}


def br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def cor_faixa(u: float) -> str:
    for lim, c in zip(LIMITES, CORES):
        if u <= lim:
            return c
    return CORES[-1]


def plano_automatico(m, barras=None) -> str:
    """Modelo espacial → planta (XY), como nas memórias. Modelo plano (pórtico numa elevação) → o plano dele."""
    fs = list(m.barras) if barras is None else list(barras)
    js = {m.barras[f][k] for f in fs for k in ("i", "j")}
    if not js:
        return "XY"
    P = np.array([m.juntas[j] for j in js])
    ext = np.ptp(P, axis=0)
    tam = max(float(ext.max()), 1e-9)
    for plano, normal in (("XZ", 1), ("YZ", 0), ("XY", 2)):
        if ext[normal] < 0.05 * tam:
            return plano
    return "XY"


def texto_combos(combos) -> str:
    combos = list(combos)
    if not combos:
        return "das combinações"
    if len(combos) == 1:
        return f"da combinação {combos[0]}"
    return f"das combinações {combos[0]} a {combos[-1]}" if len(combos) > 3 else \
        "das combinações " + ", ".join(combos[:-1]) + f" e {combos[-1]}"


def regiao_mais_solicitada(m, razoes: dict, fracao: float = 0.18, minimo: int = 40) -> list | None:
    """Barras perto da barra de maior U (raio = fração do tamanho do modelo). None se o modelo é pequeno."""
    if len(m.barras) < minimo or not razoes:
        return None
    f0 = max(razoes, key=razoes.get)
    P = np.array(list(m.juntas.values()))
    raio = fracao * float(np.linalg.norm(P.max(axis=0) - P.min(axis=0)))
    c0 = (m.juntas[m.barras[f0]["i"]] + m.juntas[m.barras[f0]["j"]]) / 2
    perto = [f for f, b in m.barras.items()
             if np.linalg.norm((m.juntas[b["i"]] + m.juntas[b["j"]]) / 2 - c0) <= raio]
    return perto if 3 <= len(perto) < len(m.barras) else None


def _rotulos_sem_sobrepor(itens, dist):
    """itens = [(xy, u, texto)] → os que ficam (maior U primeiro; descarta os que caem em cima de outro)."""
    ficam = []
    for xy, u, t in sorted(itens, key=lambda x: -x[1]):
        if all(np.linalg.norm(np.asarray(xy) - np.asarray(o[0])) >= dist for o in ficam):
            ficam.append((xy, u, t))
    return ficam


def _desenhar_vista(ax, m, razoes, barras, plano, titulo, fs):
    a, c = EIXOS[plano]
    fs_ = list(m.barras) if barras is None else [f for f in barras if f in m.barras]
    P2 = {j: np.array([q[a], q[c]]) for j, q in m.juntas.items()}
    usadas = {m.barras[f][k] for f in fs_ for k in ("i", "j")}
    pts = np.array([P2[j] for j in usadas]) if usadas else np.zeros((1, 2))
    tam = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]), 1.0))
    curta = 0.01 * tam
    rot, pilares = [], {}
    for f in sorted(fs_, key=lambda f: razoes.get(f, 0.0)):                # as mais solicitadas por cima
        b = m.barras[f]
        p, q = P2[b["i"]], P2[b["j"]]
        u = float(razoes.get(f, 0.0))
        if np.linalg.norm(q - p) <= curta:                                  # pilar: vira ponto na vista
            k = (round(p[0], 1), round(p[1], 1))
            pilares[k] = max(pilares.get(k, 0.0), u)
            continue
        ax.plot([p[0], q[0]], [p[1], q[1]], color=cor_faixa(u), lw=5.5, solid_capstyle="butt", zorder=2)
        rot.append(((p + q) / 2, u, br(u)))
    if pilares:
        C = np.array(list(pilares))
        ax.scatter(C[:, 0], C[:, 1], s=150, color=[cor_faixa(u) for u in pilares.values()], edgecolors="black",
                   linewidths=1.2, zorder=4)
    for (x, y), u in pilares.items():
        rot.append((np.array([x, y]) - np.array([0, 0.045 * tam]), u, f"pilar {br(u)}"))
    apoios = [j for j in usadas if any(m.restricoes.get(j, ()) or ())]
    if apoios:
        A = np.array([P2[j] for j in apoios])
        ax.scatter(A[:, 0], A[:, 1] - 0.012 * tam, marker="^", s=110, color=COR_APOIO, zorder=5)
    for xy, u, t in _rotulos_sem_sobrepor(rot, 0.035 * tam):
        ax.text(xy[0], xy[1], t, fontsize=fs, ha="center", va="center", zorder=6,
                bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.9))
    ax.set_title(titulo, fontsize=fs + 3, fontweight="bold")
    ax.set_aspect("equal")
    ax.margins(0.08)
    ax.axis("off")
    return len(fs_)


def figura_utilizacao(m, razoes: dict, arquivo, vistas: list[dict] | None = None, plano: str = "auto",
                      norma: str = "AISC 360-16", metodo: str = "ASD", combos=(), dpi: int = 200) -> Path:
    """Grava o PNG. razoes = {barra: U}. vistas = [{'titulo', 'barras' (None = todas), 'plano' opcional}];
    padrão: vista geral e, em modelo grande, o detalhe da região de maior U."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from matplotlib.cm import ScalarMappable

    if plano == "auto":
        plano = plano_automatico(m)
    from matplotlib import font_manager
    if any(f.name == "Arial" for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = "Arial"                    # como nas memórias (Word)
    if vistas is None:
        vistas = [{"titulo": f"{NOME_PLANO[plano]} geral", "barras": None}]
        det = regiao_mais_solicitada(m, razoes)
        if det is not None:
            vistas.append({"titulo": "Detalhe – região de maior utilização", "barras": det})
    n = len(vistas)
    larg = [1.0] * n + [0.045]
    fig = plt.figure(figsize=(6.2 * n + 1.4, 5.6))
    gs = fig.add_gridspec(1, n + 1, width_ratios=larg, wspace=0.12, left=0.02, right=0.93, top=0.9, bottom=0.12)
    fs = 9
    for k, v in enumerate(vistas):
        ax = fig.add_subplot(gs[0, k])
        _desenhar_vista(ax, m, razoes, v.get("barras"), v.get("plano", plano), v["titulo"], fs)
    umax = max([1.2] + [float(x) for x in razoes.values()])
    limites = [0.0] + LIMITES + [umax]
    cmap = ListedColormap(CORES)
    sm = ScalarMappable(norm=BoundaryNorm(limites, cmap.N), cmap=cmap)
    cax = fig.add_subplot(gs[0, n])
    cb = fig.colorbar(sm, cax=cax, ticks=[0.0] + LIMITES)
    cb.ax.set_yticklabels(["0"] + [br(x, 1) for x in LIMITES])
    cb.set_label(f"U ({norma}, {metodo})", fontsize=fs + 1)
    fig.text(0.01, 0.025, f"Valor = índice de utilização máximo da barra na envoltória {texto_combos(combos)}. "
                          "Triângulos = apoios; círculo = pilar vertical.", fontsize=fs, color="#333333")
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(arquivo, dpi=dpi, facecolor="white")
    plt.close(fig)
    return arquivo


def barras_na_caixa(m, plano: str, u0: float, u1: float, v0: float, v1: float) -> list:
    """Barras com as duas pontas dentro do retângulo (coordenadas do plano da figura: XY → x, y; XZ → x, z…)."""
    a, c = EIXOS[plano]
    lo_u, hi_u, lo_v, hi_v = min(u0, u1), max(u0, u1), min(v0, v1), max(v0, v1)

    def dentro(q):
        return lo_u - 1e-6 <= q[a] <= hi_u + 1e-6 and lo_v - 1e-6 <= q[c] <= hi_v + 1e-6
    return [f for f, b in m.barras.items() if dentro(m.juntas[b["i"]]) and dentro(m.juntas[b["j"]])]


def barras_do_grupo(m, grupo: str) -> list:
    return [f for f in m.grupos.get(grupo, []) if f in m.barras]


def vista_detalhe(m, razoes: dict, fonte: dict) -> dict | None:
    """Detalhe escolhido pelo usuário → {'titulo', 'barras'}. fonte = {'tipo': 'grupo'|'caixa'|'barras'|'maior_u',
    'titulo', ...}. None se não sobrar barra."""
    t = fonte["tipo"]
    if t == "grupo":
        fs = barras_do_grupo(m, fonte["grupo"])
    elif t == "caixa":
        fs = barras_na_caixa(m, fonte.get("plano", "XY"), *fonte["caixa"])
    elif t == "barras":
        fs = [f for f in fonte["barras"] if f in m.barras]
    elif t == "maior_u":
        fs = regiao_mais_solicitada(m, razoes, fonte.get("fracao", 0.18), minimo=1) or []
    else:
        raise ValueError(f"detalhe desconhecido: {t}")
    return {"titulo": fonte.get("titulo") or "Detalhe", "barras": fs} if fs else None
