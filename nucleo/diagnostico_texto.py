"""Texto do diagnóstico (nucleo.diagnostico) em português claro: secoes(diag) → [(título, [parágrafos])], usado
pela janela Diagnóstico (interface.janela.diagnostico), pelo log e pela seção DIAGNÓSTICO da memória de cálculo
(nucleo.memoria_calculo.gerar → secao_word). No en/es cada pedaço (onde, verificação, grandeza) é traduzido aqui, na
montagem (25/dez: "— nó 4", "Falha por …" saíam em português)."""
from __future__ import annotations

from .idioma import t
from .texto_br import num as _n


def _raz(x: dict) -> str:
    """Razão de um item do diagnóstico; barra instável da H1-1 (ASD 89/API) sem número, como o SAP2000 (erros-15)."""
    from .normas import instavel
    return instavel.ROTULO if x.get("tipo") == "barra" and x.get("erro") else _n(x["razao"])

TIPOS = {"barra": "Barra", "cortante": "Barra (cortante)", "tubo": "Tubo", "abracadeira": "Abraçadeira",
         "flecha": "Flecha"}
PLURAIS = {"barra": "barras", "cortante": "barra (cortante)", "tubo": "tubos", "abracadeira": "abraçadeiras",
           "flecha": "flechas"}


def onde(x: dict) -> str:
    """'barra 12 (W150X22.5)' / 'nó 7'."""
    if x["tipo"] == "abracadeira":
        return t(f"nó {x['nome']}")
    sec = f" ({x['secao']})" if x.get("secao") else ""
    return t(f"barra {x['nome']}") + sec


def _tipo(tp: str, n: int) -> str:
    """'barras' / 'barra (cortante)' — traduzido (o plural montado com .lower() + 's' não tinha tradução)."""
    return t(PLURAIS[tp] if n > 1 else TIPOS[tp][:1].lower() + TIPOS[tp][1:])


def veredito(diag: dict) -> str:
    """Uma frase: atende ou não, quantos itens falham, o pior (e o aviso se as barras não foram verificadas)."""
    v = _veredito(diag)
    if not diag["n_verificadas"] and diag["falhas"]:
        v += " As barras ainda não foram verificadas pela norma: rode Verificar norma (F6)."
    return v


def _veredito(diag: dict) -> str:
    fs = diag["falhas"]
    if not diag["n_verificadas"] and not fs:
        return ("Sem verificação pela norma: rode Verificar norma (F6) para o diagnóstico das barras. Abaixo, os "
                "maiores esforços e reações.")
    if not fs:
        at = diag["atencao"]
        extra = f" {len(at)} barra(s) estão no limite (razão ≥ 0,90)." if at else ""
        return f"A estrutura ATENDE: nenhuma barra, flecha ou ligação passa de 1,0.{extra}"
    p = fs[0]
    cont = {}
    for x in fs:
        cont[x["tipo"]] = cont.get(x["tipo"], 0) + 1
    partes = ", ".join(f"{n} {_tipo(tp, n)}" for tp, n in cont.items())
    return (f"A estrutura NÃO ATENDE: {len(fs)} item(ns) acima do limite ({partes}). Pior: {onde(p)}, razão "
                    f"{_raz(p)} na combinação {p['combo']} — {p['verificacao']}.")


def secoes(diag: dict, max_falhas: int = 30) -> list[tuple[str, list[str]]]:
    """[(título, [parágrafos])] do diagnóstico, na ordem: veredito, maiores esforços, o que falha (e o que fazer),
    no limite, apoios, recomendações gerais."""
    out = [("Resumo", [veredito(diag)])]
    if diag["maximos"]:
        out.append(("Maiores esforços e deslocamentos", [
            t(f"{t(x['grandeza'])}: {_n(x['valor'])} {x['unidade']} — {t(x['onde'])}, combinação {x['combo']}.")
            for x in diag["maximos"]]))
    fs = diag["falhas"]
    if fs:
        pars = []
        for x in fs[:max_falhas]:
            pars.append(t(f"{t(TIPOS[x['tipo']])} — {onde(x)}: razão {_raz(x)} ({x['combo']}). "
                          f"Falha por {t(x['verificacao'])}."))
            pars += [(f"   → {t(s['texto'])}") for s in x.get("sugestoes", [])]
        if len(fs) > max_falhas:
            pars.append(f"(mais {len(fs) - max_falhas} item(ns) acima do limite — ver tabela da verificação)")
        out.append(("Onde a estrutura falha e o que fazer", pars))
    if diag["atencao"]:
        out.append(("No limite (razão entre 0,90 e 1,00)", [
            "; ".join((f"barra {a['nome']} ({a['secao']}) {_n(a['razao'])}") for a in diag["atencao"][:20])
            + "."]))
    re_ = diag["reacoes"]
    if re_["maiores"]:
        pars = []
        for r in re_["maiores"]:
            pars.append(f"Nó {r['nome']}: |R| = {_n(r['F'], 1)} kN (F1 {_n(r['F1'], 1)}, F2 {_n(r['F2'], 1)}, "
                        f"F3 {_n(r['F3'], 1)} kN) — {r['combo']}.")
            pars += [f"   → {s['texto']}" for s in r.get("sugestoes", [])]          # pé de andaime
        for a in re_["arrancamento"][:10]:
            pars.append((f"Arrancamento no nó {a['nome']}: F3 = {_n(a['F3'], 1)} kN ({a['combo']}) — "
                                 "chumbadores/ancoragem têm de resistir a essa tração."))
            pars += [f"   → {s['texto']}" for s in a.get("sugestoes", [])]
        out.append(("Apoios com as maiores reações", pars))
    if diag["gerais"]:
        out.append(("Recomendações gerais", list(diag["gerais"])))
    return out


def texto(diag: dict) -> str:
    """Diagnóstico como texto simples (log, área de transferência)."""
    lin = []
    for tit, pars in secoes(diag):
        lin += [tit.upper()] + pars + [""]
    return "\n".join(lin).rstrip()


def html(diag: dict) -> str:
    """Diagnóstico em HTML simples (QTextBrowser): títulos, parágrafos e as sugestões em lista."""
    from html import escape
    cor = "#2e7d32" if diag["ok"] else "#c62828"
    h = []
    for k, (tit, pars) in enumerate(secoes(diag)):
        h.append(f"<h3>{escape(tit)}</h3>")
        for p in pars:
            if p.startswith("   → "):
                h.append(f"<p style='margin-left:24px'>&#8594; {escape(p[5:])}</p>")
            elif k == 0:
                h.append(f"<p style='color:{cor}'><b>{escape(p)}</b></p>")
            else:
                h.append(f"<p>{escape(p)}</p>")
    return "\n".join(h)


def secao_word(doc, titulo_sec: str, diag: dict) -> None:
    """Seção DIAGNÓSTICO da memória de cálculo (doc = nucleo.memoria_calculo.documento._Doc)."""
    doc.titulo(titulo_sec)
    for k, (tit, pars) in enumerate(secoes(diag)):
        if k:
            doc.titulo(tit, 2)
        for p in pars:
            if p.startswith("   → "):
                doc.item(p[5:])
            else:
                doc.par(p, negrito=(k == 0))


def _blocos(pars: list[str]) -> list[str]:
    """Junta cada parágrafo com as suas sugestões ("   → …") num bloco só (menos regiões no SMath)."""
    out: list[str] = []
    for p in pars:
        if p.startswith("   → ") and out:
            out[-1] += "\n→ " + p[5:]
        else:
            out.append(p)
    return out


def secao_smath(r, titulo_sec: str, diag: dict, nivel: int = 1) -> None:
    """Seção DIAGNÓSTICO no SMath Studio (r = nucleo.smath.Relatorio): o mesmo conteúdo da seção do Word."""
    r.titulo(titulo_sec, nivel=nivel)
    for k, (tit, pars) in enumerate(secoes(diag)):
        if k:
            r.titulo(tit, nivel=min(nivel + 1, 3))
        for b in _blocos(pars):
            r.texto(b, negrito=(k == 0), alinhamento="left")


def secao_pptx(ap, titulo_sec: str, diag: dict) -> int:
    """Slides do DIAGNÓSTICO no PowerPoint (ap = pptx.Presentation), paginados como o passo a passo
    (nucleo.pptx_passo); o mesmo conteúdo da seção do Word. Devolve o nº de slides."""
    from nucleo.pptx_passo import DocPptx, slides
    doc = DocPptx()
    for k, (tit, pars) in enumerate(secoes(diag)):
        if k:
            doc.titulo(tit, 2)
        for p in pars:
            if p.startswith("   → "):
                doc.item(p[5:])
            else:
                doc.par(p, negrito=(k == 0))
    return slides(ap, titulo_sec, doc)
