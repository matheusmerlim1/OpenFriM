"""Conclusão no início da memória (20/dez, pedido do usuário): logo depois das REFERÊNCIAS, se a estrutura atende ou
não, os fatores aplicados e o resumo dos resultados por perfil — em tabelas. Os resultados só existem no fim da
geração; a seção é marcada no lugar certo (marcar) e preenchida no fim (escrever), movendo os elementos do Word."""
from __future__ import annotations

from nucleo.memoria import br
from nucleo.memoria_calculo import criterios as CR


def marcar(doc, num):
    """Título da seção CONCLUSÃO e um parágrafo-âncora; devolve a âncora (onde o conteúdo entra depois)."""
    doc.titulo(num.sec("CONCLUSÃO"))
    return doc.d.add_paragraph()


def _fatores(norma: str, metodo: str) -> str:
    """Fatores da norma com o uso de cada um; o mesmo fator em vários usos (γ = 1,10 de tração, flexão e cortante
    da NBR 14762) uma vez, com todos os usos (25/dez: só o 1º uso saía, os outros eram descartados)."""
    from nucleo.idioma import t
    fat = [(x, False) for x in CR.FATORES.get(CR._chave(norma, metodo), [])]
    if "14762" in norma:                              # γa1 da NBR 8800 e γ da 14762 de mesmo valor: separados
        fat += [(x, True) for x in CR.FATORES_14762]
    grupos: dict = {}
    for (d, v, i), de_14762 in fat:
        if d == "Critério":
            continue
        d = t(d)                                      # traduzido antes (o pedaço minúsculo não tinha tradução)
        uso = f"{d[:1].lower() + d[1:]}, {t(i)}"      # só a 1ª letra: "perfil I", "Ωv", "G2.1(a)"
        usos = grupos.setdefault((v, de_14762), [])
        if uso not in usos:
            usos.append(uso)
    return "; ".join(f"{v} ({'; '.join(us)})" for (v, _), us in grupos.items()) or "—"


def _por_secao(aisc: dict) -> list[list]:
    pior: dict = {}
    for f, r in aisc.items():
        if r["razao"] > pior.get(r["secao"], (-1, None))[0]:
            pior[r["secao"]] = (r["razao"], f)
    from nucleo.normas.instavel import texto                # fa ≥ F'e (ASD 89/API): sem número (erros-15)
    return [[s, texto(aisc[f], 3, br), str(f), aisc[f]["combo"], "ATENDE" if rz <= 1 else "NÃO ATENDE"]
            for s, (rz, f) in sorted(pior.items(), key=lambda kv: -kv[1][0])]


def _flecha(flecha, lim: float):
    """(razão, texto, ok) do deslocamento que governa; None sem verificação."""
    if not flecha:
        return None
    g = flecha[0]
    if isinstance(g, dict):
        return g["razao"], f"{br(g['delta'], 2)} mm ≤ {g['limite']} = {br(g['adm'], 2)} mm" if g["ok"] else \
            f"{br(g['delta'], 2)} mm > {g['limite']} = {br(g['adm'], 2)} mm", all(r["ok"] for r in flecha)
    f0, (dlt, L, x, c) = g
    adm = L / lim
    return dlt / adm, f"{br(dlt, 2)} mm (barra {f0}) — L/{br(lim, 0)} = {br(adm, 2)} mm", dlt <= adm


def _situacao(ok: bool, nao: list, fl, extras: list, aisc: dict | None, texto_norma: str) -> str:
    """Frase da conclusão. Quando não atende, diz o que reprova e o que passa (23/dez: a frase antiga dizia que o
    deslocamento não atendia só porque um perfil reprovava)."""
    # pedaços traduzidos aqui (25/dez): a frase montada não tinha tradução inteira e saía em português no en/es
    from nucleo.idioma import t
    objeto = t(f" à {texto_norma}") if aisc or not extras else t(" às verificações apresentadas")
    if ok:
        return t("A estrutura ATENDE") + objeto + (t(" e ao limite de deslocamento em serviço.") if fl else ".")
    falhas = [x for x in extras if x[-1] != "ATENDE"]
    partes = [t("A estrutura NÃO ATENDE") + (objeto if nao else t(" às verificações apresentadas")) + "."]
    if aisc and not nao:
        partes.append(t("Os perfis ATENDEM") + objeto + ".")
    if fl:
        partes.append(t("O deslocamento em serviço ATENDE ao limite.") if fl[2] else
                      t("O deslocamento em serviço NÃO ATENDE ao limite."))
    if falhas:
        partes.append(t("NÃO ATENDE: ") + ", ".join(str(x[0]) for x in falhas) + ".")
    return " ".join(partes)


def escrever(doc, ancora, aisc: dict | None, flecha, pior_t: dict | None, lim: float, norma: str, metodo: str,
             dados: dict, texto_norma: str, texto_flecha: str, extras: list | None = None, nota: str = ""):
    """Escreve a conclusão no fim do documento e a move para a âncora. extras = linhas das verificações
    complementares (secao_verificacao.complementares): entram no resumo e na situação."""
    corpo = doc.d.element.body
    n0 = len(corpo) - (1 if len(corpo) and corpo[-1].tag.endswith("sectPr") else 0)   # novos entram antes do sectPr
    nao = [f for f, r in (aisc or {}).items() if r["razao"] > 1]
    fl = _flecha(flecha, lim)
    extras = extras or []
    ok = (bool(aisc) or bool(extras)) and not nao and (fl is None or fl[2]) and \
        all(x[-1] == "ATENDE" for x in extras)
    doc.par(_situacao(ok, nao, fl, extras, aisc, texto_norma), negrito=True)
    if nota:                                          # várias normas: qual governa (21/dez)
        doc.par(nota)
    crit = [["Norma de verificação", texto_norma], ["Fatores de resistência", _fatores(norma, metodo)],
            ["Combinações", CR.COMBOS.get(CR._chave(norma, metodo), "—")],
            ["Deslocamento limite", texto_flecha]]
    crit += [["Critério do projeto", x.strip()] for x in str(dados.get("criterios", "")).splitlines() if x.strip()]
    doc.tabela("Critérios e fatores aplicados", ["Item", "Valor"], crit)
    lin = _por_secao(aisc) if aisc else []
    if fl:
        lin.append(["Deslocamento em serviço", br(fl[0], 3), "—", fl[1], "ATENDE" if fl[2] else "NÃO ATENDE"])
    lin += [list(x) for x in extras]
    if pior_t and pior_t.get("critica", {}).get("fy"):
        c = pior_t["critica"]
        lin.append(["Tensão normal (estimada)", br(c["sigma"] / c["fy"], 3), str(c["barra"]),
                    f"{br(c['sigma'], 1)} MPa", "—"])
    if lin:
        doc.tabela("Resumo dos resultados (maior razão de cada perfil)",
                   ["Perfil / verificação", "Razão", "Barra", "Combinação / valor", "Situação"], lin)
    novos = [e for e in list(corpo)[n0:] if not e.tag.endswith("sectPr")]
    alvo = ancora._p
    for e in novos:                                   # na ordem, logo depois da âncora
        alvo.addnext(e)
        alvo = e
    ancora._p.getparent().remove(ancora._p)
    return ok
