"""Relatório por várias normas no SMath e no PowerPoint (21/dez): com mais de uma norma marcada no relatório
(dados["normas_res"] = nucleo.comparacao.verificar_normas), cada norma ganha o seu bloco — resumo (maior razão,
barras acima de 1,0, qual norma governa) e o passo a passo dela. Com uma norma só, nada muda."""
from __future__ import annotations

from .memoria import br
from .memoria_calculo.opcoes import filtrar_razao


def por_norma(aisc: dict | None, dados: dict | None) -> list[tuple[str | None, dict, list[str]]]:
    """[(norma ou None, barras, linhas do resumo)]: uma por norma com várias; senão [(None, aisc, [])]."""
    dados = dados or {}
    res = {n: r for n, r in ((dados.get("normas_res") or {}).get("normas") or {}).items() if r.get("barras")}
    if not aisc or len(res) < 2:
        return [(None, filtrar_razao(aisc, dados.get("passo_min")), [])]
    maior = {n: max(r["barras"].values(), key=lambda x: x["razao"])["razao"] for n, r in res.items()}
    gov = max(maior, key=maior.get)
    out = []
    for n, r in res.items():
        b = r["barras"]
        f, x = max(b.items(), key=lambda kv: kv[1]["razao"])
        acima = sum(v["razao"] > 1.0 for v in b.values())
        lin = [f"Método {r.get('metodo', '')}; {len(b)} barra(s) verificada(s).",
               f"Maior razão {br(x['razao'], 3)} na barra {f} ({x['secao']}, {x['combo']}).",
               f"{acima} barra(s) acima de 1,00 — " + ("ATENDE." if not acima else "NÃO ATENDE."),
               ("Esta norma governa (maior razão entre as marcadas)." if n == gov else
                f"Governa a {gov} (razão {br(maior[gov], 3)}).")]
        out.append((n, filtrar_razao(b, dados.get("passo_min")), lin))
    return out


def smath(r, proj, aisc, dados, passo: str):
    """Passo a passo no SMath, por norma (títulos e resumo antes de cada uma)."""
    from . import smath_passo
    for n, barras, lin in por_norma(aisc, dados):
        if n:
            r.titulo(f"Verificação das barras — {n}", nivel=1)
            for t in lin:
                r.texto(t, alinhamento="left")
        smath_passo.acrescentar(r, proj, barras, passo)


def pptx(ap, proj, aisc, dados, passo: str):
    """Slides do passo a passo, por norma: um slide de resumo de cada norma antes dos slides dela."""
    from .pptx_passo import DocPptx, acrescentar, slides
    for n, barras, lin in por_norma(aisc, dados):
        if n:
            doc = DocPptx()
            for t in lin:
                doc.par(t)
            slides(ap, f"Verificação das barras — {n}", doc)
        acrescentar(ap, proj, barras, passo)
