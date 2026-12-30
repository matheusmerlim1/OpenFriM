"""Gera a memória de cálculo (.docx) completa a partir do projeto analisado."""
from __future__ import annotations
import datetime as _dt
from pathlib import Path
from nucleo.memoria import br
from nucleo.projeto import ANALISES, Projeto
from nucleo.projeto_rodadas import em_ordem
from nucleo.relatorio_analise import tem as _tem
from nucleo.memoria_calculo.blocos import capa, criterios, justificar, onde, paragrafos, tabela_combinacoes
from nucleo.memoria_calculo.constantes import EQ_GERAIS, EQ_KL_GLOBAL, PADRAO_DADOS
from nucleo.memoria_calculo import flecha_secao as FS
from nucleo.memoria_calculo.documento import _Doc, _Numero, imagens_analise
from nucleo.memoria_calculo import criterios as CR, indices as IX, opcoes as OP, resumo as RS
from nucleo.memoria_calculo import secao_modelo as SMO, secao_resultados as RES, secao_verificacao as SV


def gerar(proj: Projeto, saida, res: list[dict], figuras: dict | None = None, aisc: dict | None = None,
          dados: dict | None = None, analise: str | None = None, analises: list[dict] | None = None) -> Path:
    """res = relatorio_analise.resumos(...); figuras = {chave: arquivo.png} (ver interface: imagens_memoria);
    aisc = resultado de Projeto.verificar_aisc (opcional); dados = capa e parâmetros (PADRAO_DADOS);
    analises = imagens de cada resultado em 4 ângulos (interface: imagens_pptx) — Apêndice B com as fotos de cada
    análise, a linha do resultado e a escala de cores. Figuras matplotlib guardadas no cache do projeto (r63)."""
    from nucleo.memoria_calculo import figura_guardada as FG
    with FG.projeto(proj):
        return _gerar(proj, saida, res, figuras, aisc, dados, analise, analises)


def _gerar(proj, saida, res, figuras, aisc, dados, analise, analises) -> Path:
    from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
    dados = {**PADRAO_DADOS, **(dados or {})}
    figuras = figuras or {}
    fotos = analises or []          # "analises" é reusado abaixo (nomes das análises rodadas)
    m = proj.sap
    data = dados["data"] or _dt.date.today().strftime("%d/%m/%Y")
    conteudo = dados.get("conteudo")                 # None = completo; senão só as partes escolhidas (10/dez)
    num = _Numero()
    on = lambda k: OP.on(dados, k)                    # noqa: E731 — seções escolhidas no relatório (21/dez)
    doc = _Doc(dados["titulo"], dados["numero"], OP.formato(dados))
    doc.titulo_no_cabecalho = bool(dados.get("titulo_cabecalho", True))
    d = doc.d
    combos = [x["combo"] for x in res]
    rods = {c: rod for (c, a), rod in em_ordem(proj) if c in combos and (analise is None or a == analise)}
    from nucleo.concreto import memoria as MCO, tabelas as TCO             # concreto: seção própria (22/dez)
    aisc, conc = TCO.separar(aisc)
    norma = next(iter(aisc.values()))["norma"] if aisc else norma_do_modelo(m)
    metodo = next(iter(aisc.values()))["metodo"] if aisc else metodo_do_modelo(m)
    if not OP.verif(dados, "barras"):                # verificação das barras desligada no relatório (21/dez)
        aisc = None
    usadas = sorted({b["secao"] for b in m.barras.values() if not b.get("linga")})   # lingas: tabela própria
    mats = sorted({m.secoes[s]["Material"] for s in usadas})

    # ---- capa (folha de dados; índice de revisões só se houver revisão — 20/dez)
    if on("capa"):
        capa(doc, dados, data, Path(str(proj.arquivo)).name)
    doc.cabecalho()
    if on("capa"):
        doc.quebra()
    # ---- sumário, listas de figuras/tabelas e de símbolos (cada um opcional — 21/dez)
    anc_simb = IX.escrever(doc, on, bool(dados.get("lista_simbolos")))

    # 1 INTRODUÇÃO
    if on("introducao"):
        doc.titulo(num.sec("INTRODUÇÃO"))
        for x in paragrafos(dados["introducao"]) or [
                f"Apresentar a análise e o dimensionamento da estrutura do modelo {Path(str(proj.arquivo)).name}: "
                f"{len(m.barras)} barras, {len(m.juntas)} nós e {len(m.restricoes)} apoios, com os carregamentos e "
                f"as combinações descritos a seguir, verificada pela {NORMAS.get(norma, {}).get('titulo', norma)}."]:
            doc.par(x)
    # 2 REFERÊNCIAS
    if on("referencias"):
        doc.titulo(num.sec("REFERÊNCIAS"))
        doc.titulo(num.sub("Documentos de projeto"), 2)
        docs_ = [x.strip() for x in str(dados["documentos"]).splitlines() if x.strip()]
        for k, x in enumerate(docs_ or ["Modelo estrutural " + Path(str(proj.arquivo)).name], 1):
            doc.par(f"[{k}] {x}")
        doc.titulo(num.sub("Regras, códigos e normas"), 2)
        refs = CR.referencias(norma, NORMAS, dados)
        for k, x in enumerate(refs, len(docs_ or [1]) + 1):
            doc.par(f"[{k}] {x}")

    # 3 CONCLUSÃO (resumo no início; preenchida no fim, quando os resultados existem — 20/dez)
    ancora = RS.marcar(doc, num) if on("conclusao") else None

    # 4 METODOLOGIA
    analises = sorted({ANALISES.get(r.analise, r.analise) for r in rods.values()})
    if on("metodologia") or on("equacoes") or on("criterios"):
        doc.titulo(num.sec("METODOLOGIA"))
    motores = sorted({"OpenSees" if r.motor == "opensees" else "solver interno do OpenFriM" for r in rods.values()})
    kl = any((r.get("detalhes") or {}).get("kl_global") for r in (aisc or {}).values())
    from nucleo.normas import opcoes_do_modelo
    lz = opcoes_do_modelo(m).get("lz")
    if on("metodologia"):
        doc.par(f"A estrutura foi modelada em três dimensões com elementos de barra (pórtico espacial, 6 graus de "
                f"liberdade por nó, deformação por cortante incluída — Timoshenko), com os perfis, materiais, apoios, "
                f"liberações e cargas descritos nos itens seguintes. Análise: {', '.join(analises) or '—'}; cálculo "
                f"pelo {' e '.join(motores) or '—'}. Unidades: N, mm (forças em kN, momentos em kN·m, tensões em MPa).")
        criterios(doc, [("Norma de verificação", NORMAS.get(norma, {}).get("titulo", norma)), ("Método", metodo),
                        ("Comprimento de flambagem", "pela flambagem global da estrutura: KL = π·√(E·I/(λ·N)), "
                         "λ do 1º modo positivo da mesma combinação (AISC 360 Apêndice 7; NBR 8800 Anexo E)" if kl else
                         "K = 1, comprimento destravado = comprimento da barra (como o SAP2000)"),
                        *([("Comprimento à torção e FLT (Lz)", f"{br(lz, 0)} mm em todas as barras")] if lz else []),
                        *CR.kl_partes(aisc),
                        ("Deslocamento limite", FS.texto_criterio(dados))])
    if on("equacoes"):
        doc.par("Equações da norma usadas na verificação:", negrito=True)
        for desc, e in EQ_GERAIS.get(norma, EQ_GERAIS["AISC 360"]) + ([EQ_KL_GLOBAL] if kl else []):
            if desc:
                doc.par(desc, italico=True)
            doc.eq(e)
            onde(doc, e)
    if on("criterios"):
        CR.escrever(doc, num, m, norma, metodo, dados, analises, mats)

    if _tem(conteudo, "modelo"):                       # materiais, seções, apoios, modelo e cargas
        SMO.escrever(doc, num, m, mats, usadas, figuras, on, dados)

    # 9 COMBINAÇÕES
    if on("combinacoes"):
        doc.titulo(num.sec("COMBINAÇÕES DE CARREGAMENTO"))
        doc.par("Carregamentos e fatores de cada combinação analisada:")
        tabela_combinacoes(doc, m, combos)

    # 10 RESULTADOS
    lim = float(dados["limite_flecha"])
    doc.titulo(num.sec("RESULTADOS"))
    flecha, pior_t = RES.escrever(doc, num, proj, res, rods, dados, figuras, analise, conteudo)
    titulo_norma = NORMAS.get(norma, {}).get("titulo", norma)
    varias = {n: r for n, r in ((dados.get("normas_res") or {}).get("normas") or {}).items() if r.get("barras")}
    varias = varias if aisc and len(varias) > 1 else {}       # relatório por várias normas (21/dez)
    if aisc and _tem(conteudo, "verificacao"):
        if not varias:
            SV.barras(doc, num, proj, aisc, dados, figuras, titulo_norma, metodo)
        for k, (n, r) in enumerate(varias.items()):
            SV.barras(doc, num, proj, r["barras"], dados, figuras if k == 0 else {},
                      NORMAS.get(n, {}).get("titulo", n), r["metodo"], n)

    if _tem(conteudo, "verificacao") and MCO.tem_concreto(m):
        MCO.escrever(doc, num, proj, conc, dados.get("lajes_res"))
    if aisc and _tem(conteudo, "diagnostico"):            # o que falha e o que fazer (nucleo.diagnostico, 18/dez)
        from nucleo import diagnostico as DG, diagnostico_texto as DT
        lim_d = 0.0 if FS.criterio(dados) == "anexo_c" else lim    # Anexo C: a flecha já está na verificação de
        diag = DG.diagnosticar(proj, aisc, dados.get("abrac_res"), analise or "1a", lim_d)   # deformação (por vão)
        if not diag["ok"]:                                # tudo atende: a memória não leva o "o que fazer" (20/dez)
            DT.secao_word(doc, num.sec("DIAGNÓSTICO"), diag)
    extras = SV.complementares(doc, num, proj, rods, dados, figuras) if _tem(conteudo, "verificacao") else []
    lin_n, nota_n = SV.por_norma(varias) if varias and _tem(conteudo, "verificacao") else ([], "")
    if ancora is not None:
        RS.escrever(doc, ancora, aisc if _tem(conteudo, "verificacao") else None, flecha, pior_t, lim, norma, metodo,
                    dados, titulo_norma, FS.texto_criterio(dados), lin_n + extras, nota_n)
    # APÊNDICES
    doc.quebra()
    from nucleo.memoria_calculo import secao_apendices as AP
    letras = iter("ABCDEFG")
    if _tem(conteudo, "modelo") and on("apendice_a"):
        AP.identificacao(doc, m, figuras, f"APÊNDICE {next(letras)} – IDENTIFICAÇÃO DOS ELEMENTOS")
    if _tem(conteudo, "modelo") and on("cargas"):
        AP.aplicacao_cargas(doc, m, figuras, f"APÊNDICE {next(letras)} – APLICAÇÃO DOS CARREGAMENTOS")
    if _tem(conteudo, "imagens"):
        doc.titulo(f"APÊNDICE {next(letras)} – RESULTADOS POR COMBINAÇÃO")
        for a in fotos:
            imagens_analise(doc, a)
        for c in ([] if fotos else combos):
            tem = [k for k in figuras if k.endswith(f":{c}")]
            if not tem:
                continue
            doc.titulo(c, 2)
            for k in sorted(tem):
                doc.figura(figuras[k], f"{k.split(':')[0]} — {c}", 14.0)
    IX.preencher_simbolos(doc, anc_simb)
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    justificar(doc)
    from nucleo.idioma.documentos import traduzir_docx
    traduzir_docx(d)                                   # outro idioma (nucleo/idioma); português: nada
    from nucleo.docx_salvar import salvar
    salvar(d, str(saida))                              # PNG sem recompressão (r28)
    return saida
