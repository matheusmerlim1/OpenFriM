"""Tabelas da Lista de material (nucleo/lista_material) no formato (nome, colunas, linhas) das Tabelas de resultados
(nucleo/tabelas_sap: exportar_excel/exportar_csv; interface: a janela da lista). Textos no idioma escolhido
(nucleo.idioma.t) e números no texto com o separador decimal do idioma; as colunas com "(mm)" seguem a unidade de
comprimento escolhida (nucleo.unidades.converter_tabela, na interface)."""
from __future__ import annotations

from nucleo import idioma as I
from nucleo.lista_material import lista

NOME = "Lista de material"
NOME_PERFIS = "Comprimento por perfil"
COLUNAS = ("Item", "Quantidade", "Especificação", "Título", "Comprimento unitário (mm)", "Comprimento total (mm)",
           "Massa unitária (kg)", "Massa total (kg)", "Área unitária (m²)", "Área total (m²)")
COLUNAS_PERFIS = ("Perfil", "Material", "Quantidade", "Comprimento total (mm)", "Massa total (kg)",
                  "Área total (m²)")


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


def tabelas(m, juntar: bool = True, res: dict | None = None) -> list[tuple]:
    """[(Lista de material), (Comprimento por perfil)] com a linha de total no fim de cada uma."""
    res = lista(m, juntar) if res is None else res
    cols = [I.t(c) for c in COLUNAS]
    lin = [[it["item"], it["qtd"], especificacao(it), titulo(it), _vazio(it["L"]), _vazio(it["comprimento_total"]),
            _vazio(it["massa"]), _vazio(it["massa_total"]), _vazio(it["area"]), _vazio(it["area_total"])]
           for it in res["itens"]]
    tot = res["totais"]
    if lin:
        lin.append(["", "", I.t("Total"), "", "", "", "", float(tot["massa"]), "", float(tot["area"])])
    colp = [I.t(c) for c in COLUNAS_PERFIS]
    linp = [[I.nome(p["perfil"]), p["material"], p["qtd"], float(p["L"]), float(p["massa"]), float(p["area"])]
            for p in res["por_perfil"]]
    if linp:
        linp.append([I.t("Total"), "", int(tot["qtd_perfis"]), float(tot["comprimento_perfis"]),
                     sum(p["massa"] for p in res["por_perfil"]), sum(p["area"] for p in res["por_perfil"])])
    return [(I.t(NOME), cols, lin), (I.t(NOME_PERFIS), colp, linp)]


def resumo(res: dict) -> str:
    """Uma linha para o rodapé da janela e o log: massa total, área de pintura e comprimento de perfis."""
    t = res["totais"]
    return I.t(f"Massa total {_n(t['massa'])} kg · área de pintura {_n(t['area'])} m² · "
               f"{t['qtd_perfis']} peça(s) de perfil, {_n(t['comprimento_perfis'] / 1000)} m")
