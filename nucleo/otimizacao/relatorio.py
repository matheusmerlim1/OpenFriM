"""Relatório comparativo da Análise otimizada (pedido de 22/dez: "gerar um relatório comparando, igual o relatório
para verificar normas — o que aumenta, diminui"): no estilo do relatório por várias normas (nucleo/comparacao e
nucleo/relatorio_normas) — resumo por norma, tabelas e parecer — com cada variante comparada ao modelo atual.

conteudo(...) monta os blocos (título, parágrafo, tabela, figura) uma vez; gerar(...) escreve nos formatos
escolhidos (os da aba 7 Resultados › Salvar como): Word (.docx, ABNT, pelo mesmo _Doc da memória de cálculo),
SMath Studio (.sm, pelo mesmo nucleo.smath.Relatorio) e Excel (.xlsx, pelo exportar_excel das Tabelas).
Redação afirmativa; números com vírgula. Gráficos (matplotlib, sem tela): massa × razão máxima, razão por norma e
(29/dez) a maior tensão nas barras de cada variante, na ordem da faixa (nucleo/otimizacao/grafico)."""
from __future__ import annotations

from pathlib import Path

from nucleo.otimizacao.rodar import otimo, variacao

FORMATOS = {"word": ".docx", "smath": ".sm", "excel": ".xlsx"}


def br(v, casas: int = 3) -> str:
    if v is None:
        return "–"
    if isinstance(v, str):
        return v
    s = f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", " ")
    return s


def pct(x) -> str:
    if x is None:
        return "–"
    if abs(x) < 0.0005:
        return "0,0 %"
    s = f"{x * 100:+.1f} %".replace(".", ",")
    return s.replace("+-", "−").replace("-", "−")


def tendencia(x, tol: float = 0.0005) -> str:
    if x is None:
        return "–"
    return "aumenta" if x > tol else "diminui" if x < -tol else "igual"


def valor(v) -> str:
    return br(v, 0) + " mm" if isinstance(v, (int, float)) else str(v)


def _descr(variaveis: list[dict], r: dict) -> str:
    por = {v["chave"]: v for v in variaveis}
    return "; ".join(f"{por[k]['rotulo']} = {valor(x)}" for k, x in r["valores"].items() if k in por)


def tabela_resultados(resultados, variaveis, normas, fator):
    por = {v["chave"]: v for v in variaveis}
    chaves = list(resultados[0]["valores"]) if resultados else []
    cab = ["Variante"] + [por[k]["rotulo"] if k in por else k for k in chaves] + ["Massa (kg)"] \
        + [f"Razão {n}" for n in normas] + ["Governa", f"Atende (≤ {br(fator, 2)})", "δmáx (mm)", "Reação máx. (kN)",
                                              "σmáx (MPa)"]
    lin = []
    for r in resultados:
        g = r.get("governa")
        lin.append([r.get("nome", "")] + [valor(r["valores"].get(k)) for k in chaves] + [br(r.get("massa"), 1)]
                   + [br((r["normas"].get(n) or {}).get("razao")) for n in normas]
                   + [f"{g[1]} ({g[2]}, {g[0]})" if g else (r.get("erro") or "–"),
                      "sim" if r.get("atende") else "não", br(r.get("desloc"), 2), br(r.get("reacao"), 1),
                      br(r.get("tensao"), 1)])
    return cab, lin


def tabela_variacao(resultados, normas):
    base = resultados[0]
    cab = ["Variante", "Massa", *[f"Razão {n}" for n in normas], "δmáx", "Reação máx.", "σmáx"]
    lin = []
    for r in resultados[1:]:
        cs = ["massa", *[f"norma:{n}" for n in normas], "desloc", "reacao", "tensao"]
        lin.append([r.get("nome", "")] + [f"{pct(x)} ({tendencia(x)})" if x is not None else "–"
                                          for x in (variacao(base, r, c) for c in cs)])
    return cab, lin


def conclusao(resultados, variaveis, normas, fator) -> list[str]:
    if not resultados:
        return ["Nenhuma variante foi rodada."]
    base = resultados[0]
    k = otimo(resultados, fator)
    out = []
    if base.get("razao_max") is not None:
        out.append(f"O modelo atual tem massa de {br(base['massa'], 1)} kg e razão máxima de "
                   f"{br(base['razao_max'])} ({base['governa'][0]}, barra {base['governa'][1]}); "
                   + ("atende" if base.get("atende") else "não atende") + f" ao fator {br(fator, 2)}.")
    if k is None:
        boas = [r for r in resultados if r.get("razao_max") is not None]
        melhor = min(boas, key=lambda r: r["razao_max"]) if boas else None
        out.append(f"Nenhuma das {len(resultados)} variantes atende todas as normas com razão ≤ {br(fator, 2)}."
                   + (f" A de menor razão é a {melhor['nome']} ({_descr(variaveis, melhor)}), com "
                      f"{br(melhor['razao_max'])}." if melhor else ""))
        return out
    r = resultados[k]
    if k == 0:
        out.append("O modelo atual já é a variante mais leve que atende ao critério entre as estudadas.")
        return out
    dm = variacao(base, r, "massa")
    out.append(f"A variante {r['nome']} ({_descr(variaveis, r)}) é a mais leve que atende todas as normas com razão "
               f"≤ {br(fator, 2)}: massa de {br(r['massa'], 1)} kg, {pct(dm)} em relação ao modelo atual "
               f"({tendencia(dm)}).")
    for n in normas:
        a, b = (base["normas"].get(n) or {}).get("razao"), (r["normas"].get(n) or {}).get("razao")
        if a is not None and b is not None:
            out.append(f"Pela {n}, a razão máxima passa de {br(a)} para {br(b)} ({tendencia(b - a)}); governa a "
                       f"barra {r['normas'][n]['barra']} ({r['normas'][n]['secao']}).")
    for c, nome, un, casas in (("desloc", "O maior deslocamento", "mm", 2), ("reacao", "A maior reação", "kN", 1),
                               ("tensao", "A maior tensão normal nas barras", "MPa", 1)):
        if base.get(c) is not None and r.get(c) is not None:
            out.append(f"{nome} passa de {br(base[c], casas)} {un} para {br(r[c], casas)} {un} "
                       f"({pct(variacao(base, r, c))}).")
    return out


def figuras(resultados, normas, fator, pasta, valores_por_variavel: dict | None = None) -> list[tuple[str, str]]:
    """PNG dos gráficos: massa × razão máxima (ótimo em destaque), razão máxima de cada norma por variante e a maior
    tensão de cada variante na ordem da faixa."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    ok = [r for r in resultados if r.get("massa") is not None and r.get("razao_max") is not None]
    if not ok:
        return []
    k = otimo(resultados, fator)
    out = []
    fig = Figure(figsize=(7.5, 4.2), dpi=150)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    for r in ok:
        cor = "#2e7d32" if r.get("atende") else "#c62828"
        ax.scatter(r["massa"], r["razao_max"], s=60 if r is resultados[0] else 34, color=cor,
                   marker="s" if r is resultados[0] else "o", zorder=3)
        ax.annotate(r.get("nome", ""), (r["massa"], r["razao_max"]), textcoords="offset points", xytext=(4, 4),
                    fontsize=7)
    if k is not None:
        ax.scatter(resultados[k]["massa"], resultados[k]["razao_max"], s=220, facecolors="none",
                   edgecolors="#1565c0", linewidths=2, zorder=4, label=f"ótima ({resultados[k]['nome']})")
    ax.axhline(fator, color="#ef6c00", ls="--", lw=1.2, label=f"fator {br(fator, 2)}")
    ax.set_xlabel("Massa (kg)")
    ax.set_ylabel("Razão máxima (todas as normas)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    a1 = pasta / "otimizada_massa_razao.png"
    fig.savefig(a1)
    out.append((str(a1), "Massa × razão máxima de cada variante (quadrado = modelo atual; verde = atende)"))
    fig = Figure(figsize=(7.5, 4.0), dpi=150)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    nomes = [r.get("nome", "") for r in ok]
    w = 0.8 / max(1, len(normas))
    for i, n in enumerate(normas):
        ys = [(r["normas"].get(n) or {}).get("razao") or 0.0 for r in ok]
        ax.bar([j + (i - (len(normas) - 1) / 2) * w for j in range(len(ok))], ys, w, label=n)
    ax.axhline(fator, color="#ef6c00", ls="--", lw=1.2)
    ax.set_xticks(range(len(ok)))
    ax.set_xticklabels(nomes, rotation=90 if len(ok) > 12 else 0, fontsize=7)
    ax.set_ylabel("Razão máxima")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    a2 = pasta / "otimizada_razao_normas.png"
    fig.savefig(a2)
    out.append((str(a2), "Razão máxima por norma em cada variante (tracejado = fator pedido)"))
    a3 = _figura_tensao(resultados, valores_por_variavel, k, pasta)
    if a3:
        out.append((a3, "Maior tensão normal nas barras em cada variante, na ordem da faixa (círculo = ótima)"))
    return out


def _figura_tensao(resultados, valores_por_variavel, k, pasta) -> str | None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from nucleo.otimizacao.grafico import serie
    s = serie(resultados, "tensao", (), valores_por_variavel)
    ys = s["linhas"][0][1]
    if not any(y is not None for y in ys):
        return None
    fig = Figure(figsize=(7.5, 4.0), dpi=150)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    xs = list(range(len(ys)))
    ax.plot(xs, [float("nan") if y is None else y for y in ys], "-o", color="#1565c0", ms=4, lw=1.4)
    for j, i in enumerate(s["idx"]):
        if ys[j] is not None:
            ax.scatter([j], [ys[j]], s=34, zorder=3, color="#2e7d32" if resultados[i].get("atende") else "#c62828")
            if i == k:
                ax.scatter([j], [ys[j]], s=220, facecolors="none", edgecolors="#1565c0", linewidths=2, zorder=4)
    ax.set_xticks(xs)
    ax.set_xticklabels(s["x"], rotation=90 if len(xs) > 8 else 0, fontsize=7)
    ax.set_ylabel("Tensão normal máx. (MPa)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    a = Path(pasta) / "otimizada_tensao.png"
    fig.savefig(a)
    return str(a)


def conteudo(resultados, variaveis, normas, fator, faixas_txt: dict | None = None, modelo: str = "",
             figs=()) -> list[tuple]:
    """Blocos do relatório: ("titulo", texto, nível) | ("par", texto) | ("tabela", título, cab, linhas) |
    ("figura", arquivo, legenda)."""
    por = {v["chave"]: v for v in variaveis}
    chaves = list(resultados[0]["valores"]) if resultados else []
    b = [("titulo", "Análise otimizada — comparação de variantes", 0),
         ("titulo", "1 Objetivo", 1),
         ("par", f"Este relatório compara {len(resultados)} variante(s) do modelo{' ' + modelo if modelo else ''}, "
                 f"verificadas pelas normas {', '.join(normas)}, para identificar a mais leve que atende todas elas "
                 f"com razão de utilização máxima de {br(fator, 2)}. A variante \"Atual\" é o modelo como está e "
                 "serve de referência para as variações.")]
    b.append(("titulo", "2 Variáveis estudadas", 1))
    b.append(("tabela", "Variáveis e valores estudados", ["Variável", "Valor atual", "Valores estudados"],
              [[por[k]["rotulo"], valor(por[k]["atual"]), (faixas_txt or {}).get(k, "")] for k in chaves if k in por]))
    b.append(("titulo", "3 Critério", 1))
    b.append(("par", "Cada variante é uma cópia do modelo com os valores indicados, analisada em 1ª ordem com as "
                     "combinações de cada norma. A variante atende quando a maior razão de todas as barras é menor "
                     f"ou igual a {br(fator, 2)} em todas as normas. A variante ótima é a de menor massa entre as que "
                     "atendem. Deslocamento, reação e tensão normal (|P|/A + |M3|/S33 + |M2|/S22) são os maiores das "
                     "combinações verificadas."))
    b.append(("titulo", "4 Resultados", 1))
    cab, lin = tabela_resultados(resultados, variaveis, normas, fator)
    b.append(("tabela", "Resultados de cada variante", cab, lin))
    if len(resultados) > 1:
        b.append(("titulo", "5 Comparação com o modelo atual", 1))
        b.append(("par", "Variação de cada grandeza em relação à variante Atual (positivo = aumenta, negativo = "
                         "diminui)."))
        cab, lin = tabela_variacao(resultados, normas)
        b.append(("tabela", "O que aumenta e o que diminui em relação ao modelo atual", cab, lin))
    for arq, leg in figs:
        b.append(("figura", arq, leg))
    b.append(("titulo", "6 Conclusão" if len(resultados) > 1 else "5 Conclusão", 1))
    for t in conclusao(resultados, variaveis, normas, fator):
        b.append(("par", t))
    return b


def _word(blocos, arq: Path) -> Path:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from nucleo.memoria_calculo.documento import _Doc
    doc = _Doc("Análise otimizada", "")
    for bl in blocos:
        if bl[0] == "titulo":
            doc.titulo(bl[1], bl[2])
        elif bl[0] == "par":
            doc.par(bl[1]).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif bl[0] == "tabela":
            doc.tabela(bl[1], bl[2], bl[3], fonte=7 if len(bl[2]) > 8 else 8, dividir=False)
        elif bl[0] == "figura":
            doc.figura(bl[1], bl[2])
    from nucleo.idioma.documentos import traduzir_docx
    traduzir_docx(doc.d)
    from nucleo.docx_salvar import salvar
    salvar(doc.d, str(arq))                            # PNG sem recompressão (r28)
    return arq


def _smath(blocos, arq: Path) -> Path:
    from nucleo.smath import Relatorio
    r = Relatorio()
    for bl in blocos:
        if bl[0] == "titulo":
            r.titulo(bl[1], nivel=max(1, bl[2]))
        elif bl[0] == "par":
            r.texto(bl[1], alinhamento="left")
        elif bl[0] == "tabela":
            r.texto(bl[1], negrito=True, alinhamento="left")
            for ln in bl[3]:
                r.texto("   ".join(f"{c} = {v}" for c, v in zip(bl[2], ln) if str(v) not in ("", "–")),
                        alinhamento="left", left=18)
        elif bl[0] == "figura":
            r.imagens([(bl[1], bl[2])], colunas=1)
    return r.salvar(arq)


def _excel(blocos, arq: Path) -> Path:
    from nucleo.tabelas_sap import exportar_excel
    tabs = [(bl[1], bl[2], bl[3]) for bl in blocos if bl[0] == "tabela"]
    tabs.append(("Conclusão", ["Texto"], [[bl[1]] for bl in blocos if bl[0] == "par"]))
    return exportar_excel(tabs, arq)


def gerar(saidas: dict, resultados, variaveis, normas, fator, faixas_txt: dict | None = None,
          modelo: str = "", valores_por_variavel: dict | None = None) -> dict:
    """saidas = {"word"|"smath"|"excel": caminho} → {formato: arquivo gerado}. Figuras ao lado (pasta imagens)."""
    if not saidas:
        return {}
    pasta = Path(next(iter(saidas.values()))).parent
    figs = figuras(resultados, normas, fator, pasta / "imagens", valores_por_variavel) \
        if {"word", "smath"} & set(saidas) else []
    blocos = conteudo(resultados, variaveis, normas, fator, faixas_txt, modelo, figs)
    escrever = {"word": _word, "smath": _smath, "excel": _excel}
    out = {}
    for fmt, arq in saidas.items():
        if fmt in escrever:
            arq = Path(arq).with_suffix(FORMATOS[fmt])
            arq.parent.mkdir(parents=True, exist_ok=True)
            out[fmt] = escrever[fmt](blocos, arq)
    return out
