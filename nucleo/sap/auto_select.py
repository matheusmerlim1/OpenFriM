"""Lista de seleção automática de perfis do SAP2000 (Auto Select: FRAME SECTION PROPERTIES 01 com Shape = "Auto
Select" e a lista na 04 - AUTO SELECT; FRAME SECTION ASSIGNMENTS AutoSelect = lista, AnalSect = seção da análise),
erros-38. Antes um .$2k de terceiros com lista abria sem aviso e a análise caía (KeyError 'Area' na montagem: a
"seção" da lista não tem propriedades).
- leitura (ler): m.listas_auto = {lista: [seções]} (a lista sai de m.secoes); barra["auto"] = lista. A análise usa
  a AnalSect gravada (a seção inicial: a escolhida ou a mediana da lista, como o SAP2000 a gravou);
- verificação: nucleo/normas/auto_select (a mais leve da lista que passa, como o Steel Frame Design);
- gravação (linhas_s2k): a linha da 01, a tabela 04 e a coluna AutoSelect."""
from __future__ import annotations

TABELA = "FRAME SECTION PROPERTIES 04 - AUTO SELECT"
FORMA = "Auto Select"


def ler(m, T: dict, rf, aviso) -> None:
    """m.listas_auto e barra["auto"] pelas tabelas do SAP2000."""
    nomes = [nm for nm, s in m.secoes.items() if str(s.get("Shape")) == FORMA]
    listas: dict = {nm: [] for nm in nomes}
    for r in T.get(TABELA, []) or []:
        lista, sec = str(r.get("ListName", "")), str(r.get("SectionName", ""))
        if lista in listas and sec in m.secoes and "Area" in m.secoes[sec]:
            listas[lista].append(sec)
    for nm in nomes:
        m.secoes.pop(nm, None)
    for r in T.get("FRAME SECTION ASSIGNMENTS", []) or []:
        lista = str(r.get("AutoSelect", "N.A."))
        try:
            f = rf(r["Frame"])
        except (KeyError, ValueError, TypeError):
            continue
        if f in m.barras and lista in listas:
            if listas[lista]:
                m.barras[f]["auto"] = lista
            else:
                aviso(f"lista de seleção automática {lista} sem seções: barra {r['Frame']} com a seção {r['AnalSect']}")
    if any(listas.values()):                      # só com lista (o modelo sem lista fica como antes)
        m.listas_auto = {k: v for k, v in listas.items() if v}


def linhas_s2k(m) -> tuple[list[dict], list[dict]]:
    """(linhas da 01 das listas, linhas da 04)."""
    listas = getattr(m, "listas_auto", None) or {}
    return ([{"SectionName": nm, "Shape": FORMA, "AutoType": "Steel"} for nm in listas],
            [{"ListName": nm, "SectionName": s} for nm, ss in listas.items() for s in ss])
