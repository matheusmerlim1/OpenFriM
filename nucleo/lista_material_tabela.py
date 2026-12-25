"""Tabelas da Lista de material (nucleo/lista_material) no formato (nome, colunas, linhas) das Tabelas de resultados
(nucleo/tabelas_sap: exportar_excel/exportar_csv; interface: a janela da lista). Textos no idioma escolhido
(nucleo.idioma.t) e números no texto com o separador decimal do idioma; as colunas com "(mm)" seguem a unidade de
comprimento escolhida (nucleo.unidades.converter_tabela, na interface)."""
from __future__ import annotations

import re

from nucleo import idioma as I
from nucleo.lista_material import NOMES_FORMA, lista

NOME = "Lista de material"
NOME_CONSOLIDADA = "Lista consolidada"
NOME_COMPLETA = "Lista completa"
NOME_CORTE = "Lista de corte"
COLUNAS_CONSOLIDADA = ("Especificação", "Título", "Quantidade de peças", "Comprimento total (mm)",
                       "Comprimento total (m)", "Massa total (kg)", "Área total (m²)")
COLUNAS_COMPLETA = ("Item", "Peça no modelo", "Especificação", "Título", "Comprimento (mm)", "Massa (kg)",
                    "Área (m²)")
COLUNAS = ("Item", "Quantidade", "Especificação", "Título", "Comprimento unitário (mm)", "Comprimento total (mm)",
           "Massa unitária (kg)", "Massa total (kg)", "Área unitária (m²)", "Área total (m²)")
TOTAIS = ("Total", "Total de perfis", "Total geral")


def _n(v: float) -> str:
    """Número curto no texto ("101,6", "2"), com o separador do idioma."""
    return f"{float(v):.4g}".replace(".", I.decimal())


def especificacao(it: dict) -> str:
    """Perfil + material ("W150X22.5 — ASTM A36"); chapa: espessura + material; solda: perna."""
    tp = it["tipo"]
    if tp == "perfil":
        return f"{I.nome(it['perfil'])} — {it['material']}"
    if tp == "chapa":
        return f"{I.t('Chapa')} {_n(it['esp'])} mm — {it['material']}"
    if tp == "solda":
        return f"{I.t('perna')} {_n(it['perna'])} mm — {it['material']}"
    e = it.get("espec")
    if isinstance(e, tuple) and len(e) == 2:                                    # linga: (tipo, diâmetro)
        return f"{I.t(e[0])} Ø {_n(e[1])} mm"
    if isinstance(e, tuple) and len(e) == 4:                                    # sapata: A, B, h, fck
        return f"{_n(e[0])} × {_n(e[1])} × {_n(e[2])} mm, fck {_n(e[3])} MPa"
    if it.get("prefixo"):                                                     # chumbador: "1 × " só para traduzir
        return re.sub(r"^1\s*×\s*", "", I.texto(it["prefixo"] + str(e)))
    return I.texto(str(e or ""))


def titulo(it: dict) -> str:
    """Descrição legível: "Viga W150X22.5", "Tubo Ø 101,6 × 2", "Chapa 8 mm", "Cordão de solda 6 mm"."""
    nome = I.t(it["nome"])
    tp = it["tipo"]
    if tp == "perfil":
        if it["forma"] == "Pipe" and it["t3"] > 0 and it["tw"] > 0:
            return f"{nome} Ø {_n(it['t3'])} × {_n(it['tw'])}"
        if it["forma"] == "Circle" and it["t3"] > 0:
            return f"{nome} Ø {_n(it['t3'])}"
        return f"{nome} {I.nome(it['perfil'])}"
    if tp == "chapa":
        return f"{nome} {_n(it['esp'])} mm"
    if tp == "solda":
        return f"{nome} {_n(it['perna'])} mm"
    return nome


def _vazio(v):
    return "" if v is None else float(v)


def peca_no_modelo(it: dict) -> str:
    """Onde a peça está no modelo: "Barra 3", "Barras 2, 3" (trechos juntados), "Área 1" ou "Nó 5"."""
    fs = it.get("barras") or []
    if len(fs) == 1:
        return f"{I.t('Barra')} {fs[0]}"
    if fs:
        return f"{I.t('Barras')} {', '.join(map(str, fs))}"
    if it.get("area_id") is not None:
        return f"{I.t('Área')} {it['area_id']}"
    return f"{I.t('Nó')} {it['no']}" if it.get("no") is not None else ""


def titulo_consolidado(g: dict) -> str:
    """Tipo do perfil ("Perfil I200", "Tubo Ø 101,6 × 2", "Perfil U U150"), "Chapa 8 mm", "Cordão de solda 6 mm"."""
    if g["tipo"] == "perfil":
        nome = NOMES_FORMA.get(g["forma"], "Perfil")
        return titulo(dict(g, nome=nome))
    if g["tipo"] == "chapa":
        return titulo(dict(g, nome="Chapa"))
    return titulo(dict(g, nome="Cordão de solda") if g["tipo"] == "solda" else g)


def _linha_total(rotulo, qtd, L, massa, area) -> list:
    """Linha de total da consolidada (comprimento em mm e m)."""
    return [I.t(rotulo), "", int(qtd), _vazio(L), _vazio(None if L is None else L / 1000), float(massa), float(area)]


def tabela_consolidada(res: dict) -> tuple:
    """Uma linha por perfil (seção + material), chapa (espessura + material), solda e tipo de acessório; "Total de
    perfis" depois dos perfis e "Total geral" no fim."""
    cols = [I.t(c) for c in COLUNAS_CONSOLIDADA]
    lin, tot = [], res["totais"]
    for k, g in enumerate(res["consolidada"]):
        lin.append([especificacao(g), titulo_consolidado(g), g["qtd"], _vazio(g["L"]),
                    _vazio(None if g["L"] is None else g["L"] / 1000), _vazio(g["massa"]), _vazio(g["area"])])
        prox = res["consolidada"][k + 1]["tipo"] if k + 1 < len(res["consolidada"]) else None
        if g["tipo"] == "perfil" and prox != "perfil":
            lin.append(_linha_total("Total de perfis", tot["qtd_perfis"], tot["comprimento_perfis"],
                                    tot["massa_perfis"], tot["area_perfis"]))
    if lin:
        lin.append(_linha_total("Total geral", tot["qtd"], None, tot["massa"], tot["area"]))
    return I.t(NOME_CONSOLIDADA), cols, lin


def tabela_completa(res: dict) -> tuple:
    """Uma linha por peça, sem agrupar, com onde ela está no modelo; "Total" no fim."""
    cols = [I.t(c) for c in COLUNAS_COMPLETA]
    lin = [[it["item"], peca_no_modelo(it), especificacao(it), titulo(it), _vazio(it["L"]), _vazio(it["massa"]),
            _vazio(it["area"])] for it in res["pecas"]]
    if lin:
        tot = res["totais"]
        lin.append(["", "", I.t("Total"), "", "", float(tot["massa"]), float(tot["area"])])
    return I.t(NOME_COMPLETA), cols, lin


def tabela_corte(res: dict) -> tuple:
    """Peças iguais agrupadas, com quantidade, unitários e totais (como a lista de corte do SOLIDWORKS)."""
    cols = [I.t(c) for c in COLUNAS]
    lin = [[it["item"], it["qtd"], especificacao(it), titulo(it), _vazio(it["L"]), _vazio(it["comprimento_total"]),
            _vazio(it["massa"]), _vazio(it["massa_total"]), _vazio(it["area"]), _vazio(it["area_total"])]
           for it in res["itens"]]
    if lin:
        tot = res["totais"]
        lin.append(["", "", I.t("Total"), "", "", "", "", float(tot["massa"]), "", float(tot["area"])])
    return I.t(NOME_CORTE), cols, lin


def tabelas(m, juntar: bool = True, res: dict | None = None) -> list[tuple]:
    """[consolidada, completa, de corte], cada uma (nome, colunas, linhas) com as linhas de total."""
    res = lista(m, juntar) if res is None else res
    return [tabela_consolidada(res), tabela_completa(res), tabela_corte(res)]


def e_total(linha) -> bool:
    """A linha é de total (negrito na janela, fica no fim ao ordenar)."""
    rot = {I.t(t) for t in TOTAIS}
    return any(isinstance(v, str) and v in rot for v in linha)


def resumo(res: dict) -> str:
    """Uma linha para o rodapé da janela e o log: massa total, área de pintura e comprimento de perfis."""
    t = res["totais"]
    return I.t(f"Massa total {_n(t['massa'])} kg · área de pintura {_n(t['area'])} m² · "
               f"{t['qtd_perfis']} peça(s) de perfil, {_n(t['comprimento_perfis'] / 1000)} m")
