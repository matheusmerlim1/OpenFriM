"""Memória de cálculo: desenho cotado de cada seção e as contas das propriedades geométricas (19/dez).

Para cada perfil usado: figura própria (matplotlib, sem tela) com as partes numeradas, as cotas d, bf, tf, tw (ou
D e t do tubo), o centroide G e os eixos 2 e 3; tabela da decomposição; as contas de nucleo/memoria_calculo/
secao_props com a referência de cada fórmula; e a comparação com o valor do modelo (a diferença vem dos cantos
arredondados, desprezados nas contas, ou do contorno poligonal do perfil importado)."""
from __future__ import annotations

import tempfile
from pathlib import Path

from nucleo.memoria import br
from nucleo.memoria_calculo import secao_props as SP
from nucleo.memoria_calculo.simbolos import onde

ROTULOS = [("Area", "A (mm²)", 1), ("I33", "I33 (mm⁴)", 0), ("I22", "I22 (mm⁴)", 0), ("S33", "S33 mín. (mm³)", 1),
           ("S22", "S22 mín. (mm³)", 1), ("Z33", "Z33 (mm³)", 1), ("Z22", "Z22 (mm³)", 1), ("r33", "r33 (mm)", 2),
           ("r22", "r22 (mm)", 2), ("TorsConst", "J (mm⁴)", 1), ("Cw", "Cw (mm⁶)", 0)]


def _cota(ax, p, q, texto, desloc=(0, 0), cor="#1f4e79"):
    ax.annotate("", xy=p, xytext=q, arrowprops=dict(arrowstyle="<->", color=cor, lw=0.9, shrinkA=0, shrinkB=0))
    ax.text((p[0] + q[0]) / 2 + desloc[0], (p[1] + q[1]) / 2 + desloc[1], texto, color=cor, fontsize=8,
            ha="center", va="center", bbox=dict(fc="white", ec="none", pad=0.6))


_FEITAS: dict = {}           # chave do conteúdo → bytes do PNG (sessão; r29: a memória seguinte não redesenha)
_MAX_FEITAS = 64


def figura(nome: str, s: dict, dv: SP.Desenvolvimento, arq: Path) -> Path:
    """Desenho cotado da seção (PNG). O mesmo nome, seção e idioma na sessão: os bytes do desenho já feito (o
    desenvolvimento dv sai da própria seção; ~70 ms por figura no matplotlib, rodada 29 de tempo); noutra sessão, do
    cache em disco da memória (figura_guardada, r63)."""
    from nucleo.hash_estavel import NaoHashavel, hash_conteudo
    from nucleo.idioma import atual
    try:
        ch = hash_conteudo("secao_memoria", nome, s, dv, atual())
    except NaoHashavel:
        ch = None
    dados = _FEITAS.get(ch) if ch is not None else None
    if dados is not None:
        Path(arq).write_bytes(dados)
        return arq
    import sys
    from nucleo.memoria_calculo import figura_guardada as FG     # r63: e no cache em disco da memória
    chd = FG.chave("secao_memoria", (nome, s, dv), (sys.modules[__name__],)) if ch is not None else None
    FG.guardada(None, chd, arq, lambda a: _desenhar(nome, s, dv, a), sessao=False)
    if ch is not None:
        if len(_FEITAS) >= _MAX_FEITAS:
            _FEITAS.pop(next(iter(_FEITAS)))
        _FEITAS[ch] = Path(arq).read_bytes()
    return arq


def _desenhar(nome: str, s: dict, dv: SP.Desenvolvimento, arq: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import patches
    from matplotlib import pyplot as plt
    fig, ax = plt.subplots(figsize=(5.2, 4.6), dpi=170)
    ax.set_aspect("equal")
    ax.axis("off")
    if dv.tubo:
        D, t = dv.tubo
        ax.add_patch(patches.Wedge((0, 0), D / 2, 0, 360, width=t, fc="#c9d3dd", ec="black", lw=1))
        xg = yg = 0.0
        L = D / 2
        _cota(ax, (-D / 2, -0.75 * D), (D / 2, -0.75 * D), f"D = {br(D, 2)}")
        ax.plot([-D / 2, -D / 2], [-0.05 * D, -0.8 * D], color="#888", lw=0.5)
        ax.plot([D / 2, D / 2], [-0.05 * D, -0.8 * D], color="#888", lw=0.5)
        ax.annotate(f"t = {br(t, 3)}", xy=(D / 2 - t / 2, 0.0), xytext=(0.85 * D, 0.45 * D), fontsize=8,
                    color="#1f4e79", arrowprops=dict(arrowstyle="->", color="#1f4e79", lw=0.8))
        ax.set_ylim(-0.95 * D, 0.8 * D)
        ax.set_xlim(-0.95 * D, 1.35 * D)
    elif dv.poligonos:                                  # perfil composto: contorno real das partes (20/dez)
        from nucleo.memoria_calculo.secao_composto import figura as figura_composto
        xg, yg, L = figura_composto(ax, dv)
    else:
        P = dv.partes
        A = sum(r.A for r in P)
        xg, yg = sum(r.A * r.xc for r in P) / A, sum(r.A * r.yc for r in P) / A
        for k, r in enumerate(P, 1):
            ax.add_patch(patches.Rectangle((r.x0, r.y0), r.b, r.h, fc="white" if r.sinal < 0 else "#c9d3dd",
                                           ec="black", lw=1, zorder=2 if r.sinal < 0 else 1))
            if len(P) > 1:                           # nº fora do eixo 2 (mesas a 80 % do comprimento, alma a 75 % da altura)
                px, py = (r.x0 + 0.8 * r.b, r.yc) if r.b >= r.h else (r.xc, r.y0 + 0.75 * r.h)
                ax.text(px, py, str(k), fontsize=7, ha="center", va="center", zorder=3,
                        bbox=dict(boxstyle="circle,pad=0.15", fc="white", ec="#555", lw=0.6))
        W, H = max(r.x0 + r.b for r in P), max(r.y0 + r.h for r in P)
        L = max(W, H) / 2
        c = dv.cotas
        e = 0.16 * max(W, H)
        _cota(ax, (-e, 0), (-e, H), f"d = {br(c['t3'], 2)}", (-0.09 * max(W, H), 0))
        _cota(ax, (0, H + e), (W, H + e), f"bf = {br(c['t2'], 2)}", (0, 0.06 * max(W, H)))
        if dv.forma in ("Channel", "I/Wide Flange", "Box/Tube", "Angle"):
            topo = [r for r in P if r.nome in ("Mesa superior", "Aba horizontal", "Externo")][0]
            y_tf = (topo.y0, topo.y0 + c["tf"]) if topo.nome != "Externo" else (H - c["tf"], H)
            _cota(ax, (W + 0.4 * e, y_tf[0]), (W + 0.4 * e, y_tf[1]), f"tf = {br(c['tf'], 3)}", (0.2 * max(W, H), 0))
            alma = [r for r in P if r.nome in ("Alma", "Aba vertical")]
            x_tw = (alma[0].x0, alma[0].x0 + c["tw"]) if alma else (0, c["tw"])
            yb = alma[0].y0 + 0.3 * alma[0].h if alma else 0.3 * H
            _cota(ax, (x_tw[0], yb), (x_tw[1], yb), "", (0, 0))
            ax.text(x_tw[1] + 0.05 * W, yb, f"tw = {br(c['tw'], 3)}", fontsize=8, color="#1f4e79", va="center")
        if nome.upper().startswith("2L") and dv.forma == "Channel":
            ax.plot([0, c["tw"]], [H / 2, H / 2], color="black", lw=1.6)     # junção das 2 cantoneiras
        ax.set_xlim(-0.55 * max(W, H), W + 0.75 * max(W, H))
        ax.set_ylim(-0.35 * max(W, H), H + 0.45 * max(W, H))
    ax.plot([xg - 0.9 * L, xg + 1.15 * L], [yg, yg], ls="-.", color="#c0392b", lw=0.8)
    ax.plot([xg, xg], [yg - 1.15 * L, yg + 0.9 * L], ls="-.", color="#c0392b", lw=0.8)
    ax.text(xg + 1.18 * L, yg, "3", color="#c0392b", fontsize=9, va="center")
    ax.text(xg, yg - 1.2 * L, "2", color="#c0392b", fontsize=9, ha="center", va="top")
    ax.plot([xg], [yg], marker="o", ms=5, mfc="white", mec="#c0392b", zorder=4)
    ax.text(xg + 0.04 * L, yg - 0.1 * L, "G", color="#c0392b", fontsize=8, zorder=4)
    ax.set_title(f"{nome} — cotas em mm", fontsize=9)
    from nucleo.idioma.documentos import traduzir_figura
    traduzir_figura(fig)
    fig.tight_layout()
    fig.savefig(arq)
    plt.close(fig)


def rotulo(t: str) -> str:
    """Passo de texto do desenvolvimento → só o nome da grandeza (sem explicação nem referência entre colchetes).
    O nome cortado é traduzido aqui (25/dez): a frase inteira montada com as referências não tinha tradução e o
    pedaço ("Raios de giração") saía em português no en/es (traduções em nucleo/idioma/*_nucleo_13.json)."""
    from nucleo import idioma as I
    t = t.strip()
    if t.startswith("("):
        return ""
    corte = len(t)
    for sep in (" — ", " [", ", ", ": ", " pelo ", " pela ", " (", ":"):
        i = t.find(sep)
        if 0 < i < corte:
            corte = i
    return I.t(t[:corte].strip())


def escrever(doc, num, m, usadas: list[str]):
    """Subseção 'Propriedades geométricas desenvolvidas' (dentro de SEÇÕES)."""
    secs = [(nm, m.secoes[nm], SP.desenvolver(m.secoes[nm])) for nm in usadas]
    secs = [x for x in secs if x[2] is not None]
    if not secs:
        return
    doc.titulo(num.sub("Propriedades geométricas desenvolvidas"), 2)
    with tempfile.TemporaryDirectory(prefix="openfrim-secoes-") as tmp:
        for k, (nm, s, dv) in enumerate(secs, 1):
            doc.titulo(f"{nm}", 3)
            png = figura(nm, s, dv, Path(tmp) / f"s{k}.png")
            doc.figura(png, f"Seção {nm} — partes, cotas, centroide G e eixos 2 e 3 (desenho próprio)", 9.5)
            if dv.poligonos:
                doc.tabela(f"{nm} — partes e Steiner até G (mm; centro da parte medido do canto inferior esquerdo)",
                           ["Parte", "A (mm²)", "x", "y", "I33 própria", "A·dy²", "I22 própria", "A·dx²"],
                           [[ln[0]] + [br(v, 1 if j < 3 else 0) for j, v in enumerate(ln[1:8])]
                            for ln in dv.linhas], fonte=7)
            elif dv.linhas:
                doc.tabela(f"{nm} — decomposição (mm; centro da parte medido do canto inferior esquerdo)",
                           ["Parte", "b", "h", "A (mm²)", "x", "y", "b·h³/12", "A·dy²", "h·b³/12", "A·dx²"],
                           [[l[0]] + [br(v, 3 if j < 2 else (1 if j < 5 else 0)) for j, v in enumerate(l[1:])]
                            for l in dv.linhas], fonte=7)
            vistos: set = set()
            for tipo, t in dv.passos:                  # só o nome da grandeza, a fórmula, a conta e o resultado (20/dez)
                if tipo == "eq":
                    doc.eq(t)
                    onde(doc, t, vistos)               # legenda "onde:" com os símbolos novos da seção
                elif rotulo(t):
                    doc.par(rotulo(t), negrito=True)
            mo = SP.valores_modelo(s)
            lin = []
            for ch, rot, c in ROTULOS:
                if ch in dv.valores and ch in mo:
                    a, b = dv.valores[ch], mo[ch]
                    lin.append([rot, br(a, c), br(b, c), (br(100 * (a - b) / b, 1) + " %") if b else "—"])
            doc.tabela(f"{nm} — calculado × modelo", ["Propriedade", "Calculado", "Modelo (análise)", "Diferença"],
                       lin, fonte=8)


RESUMO = [("Area", "A (mm²)", 1), ("I33", "Ix = I33 (mm⁴)", 0), ("I22", "Iy = I22 (mm⁴)", 0),
          ("S33", "Wx = S33 mín. (mm³)", 1), ("S22", "Wy = S22 mín. (mm³)", 1), ("r33", "rx = r33 (mm)", 2),
          ("r22", "ry = r22 (mm)", 2), ("TorsConst", "J (mm⁴)", 1)]


def resumido(doc, num, m, usadas: list[str]):
    """Subseção 'Propriedades das seções' resumida (21/dez, opção do relatório): o desenho do perfil e uma tabela
    com os valores finais do modelo (A, Ix, Iy, Wx, Wy, rx, ry, J) — sem as contas."""
    if not usadas:
        return
    doc.titulo(num.sub("Propriedades das seções"), 2)
    with tempfile.TemporaryDirectory(prefix="openfrim-secoes-") as tmp:
        for k, nm in enumerate(usadas, 1):
            s = m.secoes[nm]
            doc.titulo(f"{nm}", 3)
            dv = SP.desenvolver(s)
            if dv is not None:
                doc.figura(figura(nm, s, dv, Path(tmp) / f"s{k}.png"), f"Seção {nm} — desenho próprio", 7.5)
            mo = SP.valores_modelo(s)
            doc.tabela(f"{nm} — propriedades geométricas", ["Propriedade", "Valor"],
                       [[rot, br(mo[ch], c)] for ch, rot, c in RESUMO if ch in mo], fonte=8)
