"""Verificação na memória (saiu de gerar.py, 21/dez): barras pela norma (figura da razão, tabelas e passo a passo) e
as verificações complementares que o modelo tiver — chumbadores, fadiga, abraçadeiras e içamento —, cada uma ligada
ou desligada no relatório. Devolve as linhas de cada complementar para o resumo da conclusão."""
from __future__ import annotations

import math

from nucleo.memoria import br
from nucleo.memoria_calculo import opcoes as OP
from nucleo.memoria_calculo.blocos import tabela_por_perfil
from nucleo.memoria_calculo.razao_rotulos import LIMITE_PADRAO, rotuladas


def barras(doc, num, proj, aisc: dict, dados: dict, figuras: dict, titulo_norma: str, metodo: str,
           norma_fatores: str | None = None):
    """Subseção da verificação das barras pela norma. norma_fatores = com várias normas no relatório, a tabela de
    fatores dessa norma abre a subseção."""
    doc.titulo(num.sub(f"Verificação das barras — {titulo_norma}"), 2)
    if norma_fatores:
        from nucleo.memoria_calculo.criterios import tabela_fatores
        tabela_fatores(doc, norma_fatores, metodo)
    doc.par(f"Método {metodo}. Razão = maior valor da equação de interação entre as estações da barra e as "
            "combinações de verificação; a barra atende com razão ≤ 1,00.")
    from nucleo.sap.props_sap import resumo_aviso_sap     # mesa inclinada/cartola/telha (24/dez)
    if resumo_aviso_sap(aisc):
        doc.par(resumo_aviso_sap(aisc), italico=True)
    from nucleo.sap.props_sap import nota_u               # U fora da biblioteca: pelas dimensões (erros-10)
    if nota_u(getattr(proj, "sap", None)):
        doc.par(nota_u(proj.sap), italico=True)
    from nucleo.sap.props_sap import nota_dobras          # U enrijecido como U simples (erros-11)
    if nota_dobras(getattr(proj, "sap", None)):
        doc.par(nota_dobras(proj.sap), italico=True)
    lim_r = float(dados.get("razao_rotulo") or LIMITE_PADRAO)
    rot = rotuladas(aisc, lim_r)
    doc.figura(figuras.get("razao"), f"Razão de utilização — rótulo \"barra: razão\" nas barras com razão > "
                                     f"{br(lim_r, 2)}" if rot and rot[0][1] > lim_r else
               "Razão de utilização — rótulo \"barra: razão\" nas 5 maiores")
    doc.figura(figuras.get("razao_zoom"), "Razão de utilização — vista ampliada da região das barras rotuladas")
    if OP.on(dados, "tab_rotuladas"):
        lin = [[f, aisc[f]["secao"], br(aisc[f]["L"], 0), br(r, 3), aisc[f]["eq"], aisc[f]["combo"],
                br(aisc[f]["estacao"], 0), "OK" if r <= 1 else "NA"] for f, r in rot]
        doc.tabela("Barras rotuladas na figura (OK = atende, NA = não atende)",
                   ["Barra", "Seção", "L (mm)", "Razão", "Eq.", "Comb.", "x (mm)", "Sit."], lin)
    if OP.on(dados, "tab_perfil"):
        tabela_por_perfil(doc, aisc)
    from nucleo.passo_a_passo import barra_completa, barras_do_passo, titulo_barra
    modo = OP.valor(dados, "passo")
    if modo == "nenhum":
        return
    sel = OP.filtrar_razao(aisc, dados.get("passo_min"))
    minimo = f" (razão ≥ {br(float(dados['passo_min']), 2)})" if dados.get("passo_min") else ""
    doc.titulo(num.sub(("Verificação desenvolvida de cada elemento" if modo == "todos" else
                        "Verificação desenvolvida da barra mais solicitada de cada seção (pior caso)") + minimo), 2)
    for f, r_ in barras_do_passo(sel, modo):
        doc.titulo(titulo_barra(f, r_), 3)
        try:                                      # ficha como a do SAP + flambagem + interação, passo a passo
            barra_completa(doc, proj, f, r_)
        except Exception as e:  # noqa: BLE001 — detalhe é complemento; a tabela já tem o resultado
            doc.par(f"(detalhe não disponível: {e})", italico=True)


def por_norma(normas_res: dict) -> tuple[list[list], str]:
    """Várias normas no relatório: linha do resumo de cada norma (maior razão) e o texto da norma que governa."""
    lin, maior = [], {}
    for n, r in normas_res.items():
        if not r.get("barras"):
            continue
        f, x = max(r["barras"].items(), key=lambda kv: kv[1]["razao"])
        maior[n] = x["razao"]
        lin.append([f"Barras — {n}", br(x["razao"], 3), str(f), x["combo"],
                    "ATENDE" if all(b["razao"] <= 1 for b in r["barras"].values()) else "NÃO ATENDE"])
    if len(maior) < 2:
        return lin, ""
    gov = max(maior, key=maior.get)
    return lin, (f"Normas verificadas: {', '.join(maior)}. Governa a {gov} (maior razão, "
                 f"{br(maior[gov], 3)}).")


def _cel(v):
    if isinstance(v, bool) or v is None:
        return "–" if v is None else str(v)
    if isinstance(v, float):
        return "∞" if math.isinf(v) else br(v, 3 if abs(v) < 10 else 1)
    return str(v)


def _tabela(doc, titulo: str, tab: tuple, col_razao: str | None, pior: bool, rotulo: str) -> list | None:
    """Tabela (nome, colunas, linhas) de um módulo de verificação; pior = só a linha de maior razão. Devolve a linha
    do resumo da conclusão [verificação, razão, item, texto, situação] (ou None sem razão)."""
    _, cols, lin = tab
    if not lin:
        return None
    k = cols.index(col_razao) if col_razao in cols else None
    if k is not None:
        lin = sorted(lin, key=lambda x: -(x[k] if isinstance(x[k], (int, float)) else -1))
        if pior:
            lin = lin[:1]
    from nucleo.memoria_calculo.tabela_compacta import compactar
    blocos, legenda = compactar(list(cols), [[_cel(v) for v in x] for x in lin])   # legível em A4 (21/dez)
    for i, (c, ls) in enumerate(blocos):
        doc.tabela(titulo + (f" ({i + 1}/{len(blocos)})" if len(blocos) > 1 else ""), c, ls, fonte=7,
                   dividir=False)
    for t in legenda:
        doc.par(t)
    if k is None or not isinstance(lin[0][k], (int, float)):
        return None
    rz = float(lin[0][k])
    return [rotulo, br(rz, 3), str(lin[0][0]), "maior razão", "ATENDE" if rz <= 1 else "NÃO ATENDE"]


def complementares(doc, num, proj, rods: dict, dados: dict, figuras: dict | None = None) -> list[list]:
    """Seção VERIFICAÇÕES COMPLEMENTARES com o que o modelo tiver e o usuário escolher; [] se nada entrou.
    Chumbadores: depois do quadro, a figura única, o chumbador adotado e as contas do apoio que governa."""
    pior = OP.valor(dados, "nivel") == "pior"
    partes = []
    if OP.verif(dados, "chumbadores") and getattr(proj.sap, "chumbadores", None):
        from nucleo import chumbadores as CH, chumbadores_combos as CC
        rods_ch = CC.rodadas(proj, list(rods.values()))       # todas as combinações de projeto, sem figuras a mais
        try:
            tab = CH.tabela(proj, rods_ch)
        except (ValueError, KeyError):
            tab = None
        if tab and tab[2]:
            res_ch = CH.resultados(proj, rods_ch)
            nota = CH.nota_relatorio(res_ch)                                    # normas usadas, ressalto
            from nucleo.memoria_calculo import secao_chumbador as SC
            partes.append(("Chumbadores", "Chumbadores por apoio (kN)", tab, "Razão", nota,
                           lambda: SC.escrever(doc, proj, res_ch, figuras or {})))
    if OP.verif(dados, "sapatas") and getattr(proj.sap, "sapatas", None):          # fundações (22/dez)
        from nucleo.memoria_calculo import secao_sapata as SS
        partes += SS.partes(doc, proj, list(rods.values()))
    if OP.verif(dados, "fadiga") and dados.get("fadiga_res"):
        from nucleo import fadiga as F
        partes.append(("Fadiga", "Fadiga por barra", F.tabela(dados["fadiga_res"], proj.sap.nome_barra),
                       "U = Δσ/F_SR", "", None))
    if OP.verif(dados, "abracadeiras") and dados.get("abrac_res"):
        from nucleo import abracadeiras as AB
        partes.append(("Abraçadeiras", "Abraçadeiras por nó", AB.tabela(dados["abrac_res"], proj.sap.nome_junta),
                       "Razão", "", None))
    if OP.verif(dados, "icamento") and dados.get("icamento_res"):
        res_ic = dados["icamento_res"]
        if "verificacoes" in res_ic:                 # pacote DNV-ST-N001 + AISC 360-16 (icamento_criterios)
            from nucleo.memoria_calculo import secao_icamento as SI
            partes.append(("Içamento", "", None, None, "",
                           lambda: resumo.extend(SI.escrever(doc, None, proj, res_ic, pior))))
        else:
            from nucleo import icamento as IC
            partes.append(("Içamento", "Içamento — lingas e pontos de içamento", IC.tabela(res_ic, proj.sap), None,
                           "", None))
    if not partes:
        return []
    doc.titulo(num.sec("VERIFICAÇÕES COMPLEMENTARES"))
    resumo = []
    for nome, titulo, tab, col, nota, detalhe in partes:
        doc.titulo(num.sub(nome), 2)
        r = _tabela(doc, titulo, tab, col, pior, nome) if tab else None
        if nota:
            doc.par(nota, italico=True)
        if detalhe is not None:
            detalhe()
        if r:
            resumo.append(r)
    return resumo
