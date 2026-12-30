"""Figuras dos chumbadores na memória (24/dez): a planta das bases com um rótulo por grupo/apoio sem sobreposição
(geometria em nucleo/chumbadores_planta) e o croqui de cada configuração em planta e corte (geometria em
nucleo/chumbadores_croqui). matplotlib sem tela (Agg), textos traduzidos (traduzir_figura). Desenho próprio."""
from __future__ import annotations

from pathlib import Path

FONTE = 8.0                         # pt dos rótulos da planta
COR_COTA = "#1f4e79"
CORES = {"ressalto": "#d9d9d9", "laje": "#eeeeee", "concreto": "#eeeeee", "placa": "#9fb3c8", "membro": "#c9d3dd"}


def medir(texto: str, tam: float = FONTE) -> tuple[float, float]:
    """(largura, altura) pt do texto na fonte padrão do matplotlib."""
    from matplotlib.textpath import TextPath
    ext = TextPath((0, 0), texto, size=tam).get_extents()
    return float(ext.width), float(tam * 1.15)


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    return plt


def planta(m, res: list[dict], cfgs: list[dict], arq, proj=None) -> tuple[Path, dict]:
    """PNG da planta das bases; devolve (arquivo, layout) — o layout tem as caixas dos rótulos (pt). O mesmo layout
    não é desenhado de novo (figura_guardada; proj = o do cache em disco da memória, opcional)."""
    import sys
    from nucleo.chumbadores_planta import layout
    from nucleo.memoria_calculo import figura_guardada as FG
    L = layout(m, res, cfgs, medir)
    ch = FG.chave("planta_chumbadores", L, (sys.modules[__name__],))
    return FG.guardada(proj, ch, arq, lambda a: _planta(L, a)), L


def _planta(L: dict, arq) -> None:
    from nucleo.idioma.documentos import traduzir_figura
    plt = _plt()
    x0, y0, x1, y1 = _conteudo(L)
    fig = plt.figure(figsize=((x1 - x0) / 72, (y1 - y0) / 72), dpi=220)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")
    for p, q in L["linhas"]:
        ax.plot([p[0], q[0]], [p[1], q[1]], color="#b0b7bf", lw=0.5, zorder=1)
    marca = {"ressalto": "s", "laje": "o", "placa": "D"}
    for a in L["apoios"]:
        ax.plot([a["p"][0]], [a["p"][1]], marker=marca[a["e"]], ms=4.5, mfc="white", mec=a["cor"], mew=1.1,
                zorder=3)
    for r in L["rotulos"]:
        (x0, y0, x1, y1), (p, q) = r["caixa"], r["chamada"]
        ax.plot([p[0], q[0]], [p[1], q[1]], color=r["cor"], lw=0.6, zorder=2)
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc="white", ec=r["cor"], lw=0.7, zorder=4))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, r["texto"], fontsize=FONTE, ha="center", va="center_baseline",
                color="black", zorder=5)
    traduzir_figura(fig)
    fig.savefig(arq)
    plt.close(fig)


def _conteudo(L: dict, folga: float = 6.0) -> tuple[float, float, float, float]:
    """Retângulo (pt) do que foi desenhado — rótulos, apoios e barras — com folga: sem branco sobrando em volta."""
    xs, ys = [], []
    for r in L["rotulos"]:
        xs += [r["caixa"][0], r["caixa"][2]]
        ys += [r["caixa"][1], r["caixa"][3]]
    for a in L["apoios"]:
        xs.append(a["p"][0])
        ys.append(a["p"][1])
    for p, q in L["linhas"]:
        xs += [p[0], q[0]]
        ys += [p[1], q[1]]
    if not xs:
        return 0.0, 0.0, L["W"], L["H"]
    return min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga


def _cota(ax, pr: dict, esc: float) -> None:
    """Linha de cota com setas e o texto ao lado (lado +1 = acima/direita da linha)."""
    (x0, y0), (x1, y1) = pr["p"]
    ax.annotate("", xy=(x0, y0), xytext=(x1, y1), zorder=6,
                arrowprops=dict(arrowstyle="<|-|>", color=COR_COTA, lw=0.7, shrinkA=0, shrinkB=0,
                                mutation_scale=6))
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    if min(dx, dy) > 0.2 * max(dx, dy):                   # inclinada (raio): texto deitado depois da ponta
        ax.text(x1 + 6.0 * esc, y1 - 6.0 * esc, pr["texto"], color=COR_COTA, fontsize=6.5, ha="left", va="top",
                bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.85), zorder=6)
        return
    vert = dx < dy
    d = 9.0 * esc * pr.get("lado", 1)
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    ax.text(xm + (d if vert else 0), ym + (0 if vert else d), pr["texto"], color=COR_COTA, fontsize=6.5,
            ha="center", va="center", rotation=90 if vert else 0,
            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.85), zorder=6)


def _pintar(ax, prims: list[dict], esc: float, corte: bool = False) -> None:
    """Primitivas de nucleo/chumbadores_croqui; hachura só no concreto cortado (corte)."""
    plt = _plt()
    from matplotlib import patches
    for p in prims:
        t = p["t"]
        if t == "ret":
            hatch = "////" if corte and p["e"] in ("laje", "concreto", "ressalto") else None
            placa = p["e"] == "placa"
            ax.add_patch(patches.Rectangle((p["x0"], p["y0"]), p["x1"] - p["x0"], p["y1"] - p["y0"],
                                           fc=CORES.get(p["e"], "white"), ec="#1f4e79" if placa else "#555555",
                                           lw=0.8 if p["e"] != "laje" or corte else 0.5, hatch=hatch,
                                           ls="--" if placa else "-", alpha=0.55 if placa else 0.9,
                                           zorder=3 if p["e"] == "membro" else 2))
        elif t == "circ":
            barra = p["e"] == "barra"
            ax.add_patch(plt.Circle(p["c"], p["r"], fc="#b71c1c" if barra else CORES["membro"],
                                    ec="#7f0000" if barra else "#37474f", lw=0.6 if barra else 0.9,
                                    zorder=5 if barra else 3, alpha=1.0 if barra else 0.8))
        elif t == "linha":
            xs, ys = zip(*p["p"])
            est = {"chumbador": dict(color="#b71c1c", lw=1.8), "cabeca": dict(color="#b71c1c", lw=2.6),
                   "borda": dict(color="#444444", lw=1.0, ls="-."), "eixo": dict(color=COR_COTA, lw=0.4, ls=":")}
            ax.plot(xs, ys, zorder=5, **est.get(p["e"], {}))
        elif t == "cota":
            _cota(ax, p, esc)


def _limites(prims: list[dict]) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for p in prims:
        if p["t"] == "ret":
            xs += [p["x0"], p["x1"]]
            ys += [p["y0"], p["y1"]]
        elif p["t"] == "circ":
            xs += [p["c"][0] - p["r"], p["c"][0] + p["r"]]
            ys += [p["c"][1] - p["r"], p["c"][1] + p["r"]]
        else:
            for x, y in p["p"]:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def croqui(cfg: dict, arq, proj=None) -> Path:
    """PNG do croqui da configuração: planta à esquerda, corte à direita (mm). As mesmas primitivas não são
    desenhadas de novo (figura_guardada)."""
    import sys
    from nucleo.chumbadores_croqui import desenho
    from nucleo.memoria_calculo import figura_guardada as FG
    d = desenho(cfg)
    ch = FG.chave("croqui_chumbador", (cfg["letra"], d), (sys.modules[__name__],))
    return FG.guardada(proj, ch, arq, lambda a: _croqui(cfg, d, a))


def _croqui(cfg: dict, d: dict, arq) -> None:
    from nucleo.idioma.documentos import traduzir_figura
    plt = _plt()
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.6), dpi=200, gridspec_kw={"width_ratios": [1, 1]})
    for ax, chave, tit in ((axs[0], "planta", "Planta"), (axs[1], "corte", "Corte")):
        x0, y0, x1, y1 = _limites(d[chave])
        tam = max(x1 - x0, y1 - y0)
        esc = tam / 200.0                                 # mm por "unidade de texto" para afastar os textos
        with plt.rc_context({"hatch.color": "#a0a0a0", "hatch.linewidth": 0.5}):
            _pintar(ax, d[chave], esc, corte=chave == "corte")
        ax.set_xlim(x0 - 0.12 * tam, x1 + 0.12 * tam)
        ax.set_ylim(y0 - 0.12 * tam, y1 + 0.12 * tam)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(tit, fontsize=8)
    fig.suptitle(f"Configuração {cfg['letra']} — cotas em mm", fontsize=9)
    traduzir_figura(fig)
    fig.tight_layout()
    fig.savefig(arq)
    plt.close(fig)
