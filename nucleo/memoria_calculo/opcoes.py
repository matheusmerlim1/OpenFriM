"""Opções do relatório personalizável (21/dez, pedido do usuário: "uma aba para o usuário personalizar o relatório"):
seções da memória (Word) que entram, índices, verificações, nível de detalhe, figuras, tabelas e formatação (ABNT ou
personalizada). O padrão de cada opção é o da memória aprovada — sem mexer em nada, o documento sai igual."""
from __future__ import annotations

# seções da memória que podem sair (na ordem do documento). As de resultado (deslocamentos, esforços, tensões,
# reações, verificação, diagnóstico, imagens) continuam no "Conteúdo" (relatorio_analise.CONTEUDOS), que vale também
# para o SMath e o PowerPoint; estas são as partes só do Word. Valor = (rótulo, conteúdo de que depende).
INDICES = {"sumario": "Sumário", "lista_figuras": "Lista de figuras", "lista_tabelas": "Lista de tabelas"}
SECOES = {
    "capa": ("Capa (folha de dados e índice de revisões)", None),
    "introducao": ("Introdução", None),
    "referencias": ("Referências (documentos e normas)", None),
    "conclusao": ("Conclusão no início (atende, fatores e resumo)", None),
    "metodologia": ("Metodologia (tabela de critérios)", None),
    "equacoes": ("Equações da norma usadas na verificação", None),
    "criterios": ("Critérios de projeto (fatores e combinações)", None),
    "materiais": ("Materiais", "modelo"),
    "secoes": ("Seções (tabela de propriedades)", "modelo"),
    "secoes_props": ("Propriedades de cada seção (figura e valores)", "modelo"),
    "contorno": ("Condições de contorno (apoios, links, rótulas)", "modelo"),
    "modelo_estrutural": ("Modelo estrutural (vistas 3D)", "modelo"),
    "cargas": ("Carregamentos", "modelo"),
    "combinacoes": ("Combinações de carregamento", None),
    "env_reacoes": ("Envoltória das reações", "reacoes"),
    "tab_rotuladas": ("Tabela das barras rotuladas na figura", "verificacao"),
    "tab_perfil": ("Tabela por perfil (razões e comprimentos)", "verificacao"),
    "apendice_a": ("Apêndice A — identificação dos elementos", "modelo"),
}
# verificações que entram (as que o modelo tiver): desligar = a verificação some do Word, do SMath e do PowerPoint
VERIFICACOES = {"barras": "Barras pela norma", "flechas": "Flechas (ELS)", "chumbadores": "Chumbadores",
                "sapatas": "Fundações — sapatas",
                "fadiga": "Fadiga", "abracadeiras": "Abraçadeiras", "icamento": "Içamento"}
NIVEIS = {"todos": "Completo — todos os casos (combinações) nas tabelas",
          "pior": "Só o pior caso — a combinação que governa cada item"}
DETALHE_SECOES = {"detalhado": "Detalhado — figura, fórmulas e contas (A, centroide, Steiner, S, Z, r, J)",
                  "resumido": "Resumido — figura do perfil e os valores finais, sem as contas"}

TAMANHOS_FIG = {15.5: "Grande — 15,5 cm (≈ 2 por página)", 11.0: "Média — 11 cm (≈ 3 por página)",
                8.0: "Pequena — 8 cm (≈ 4 por página)"}
PAPEIS = {"A4": (21.0, 29.7), "A3": (29.7, 42.0), "Carta": (21.59, 27.94)}
ORIENTACOES = {"retrato": "Retrato", "paisagem": "Paisagem"}
FONTES = ("Arial", "Calibri", "Times New Roman", "Cambria", "Segoe UI", "Verdana")
ALINHAMENTOS = {"justificado": "Justificado", "esquerda": "À esquerda", "centro": "Centralizado",
                "direita": "À direita"}
ESPACAMENTOS = {1.0: "Simples (1,0)", 1.15: "1,15", 1.5: "1,5", 2.0: "Duplo (2,0)"}
# formatação ABNT = a da memória aprovada (Arial 10, justificado, espaço simples, margens 2,5/2,0/2,0/2,0 cm)
ABNT = {"fonte": "Arial", "fonte_tam": 10.0, "alinhamento": "justificado", "espacamento": 1.0,
        "margens": [2.5, 2.0, 2.0, 2.0]}

# padrões (= memória aprovada). Só estas chaves entram nas predefinições salvas pelo usuário.
PADRAO = {"secoes_off": [], "lista_simbolos": False, "verificacoes_off": [], "nivel": "todos",
          "detalhe_secoes": "detalhado", "largura_fig": 15.5, "deformada_fig": False, "razao_rotulo": 0.80,
          "passo": "pior", "passo_min": 0.0, "dividir_tabelas": True, "max_linhas": 0, "papel": "A4",
          "orientacao": "retrato", "formatacao": "abnt", **ABNT, "logo": ""}
PADRAO["margens"] = list(ABNT["margens"])


def on(dados: dict | None, k: str) -> bool:
    """A seção (ou índice) k entra (padrão: todas)."""
    return k not in ((dados or {}).get("secoes_off") or ())


def verif(dados: dict | None, k: str) -> bool:
    """A verificação k entra (padrão: todas as que o modelo tiver)."""
    return k not in ((dados or {}).get("verificacoes_off") or ())


def valor(dados: dict | None, k: str):
    """Opção k dos dados (ou o padrão)."""
    v = (dados or {}).get(k)
    return PADRAO[k] if v is None else v


def formato(dados: dict | None) -> dict:
    """Formato do Word para documento._Doc. Formatação "abnt" ignora fonte/alinhamento/espaço/margens guardados."""
    out = {k: valor(dados, k) for k in ("papel", "orientacao", "logo", "dividir_tabelas", "max_linhas",
                                        "largura_fig", "formatacao", *ABNT)}
    if out["formatacao"] != "personalizado":
        out.update({k: (list(v) if isinstance(v, list) else v) for k, v in ABNT.items()})
    return out


def largura_util(papel: str = "A4", orientacao: str = "retrato", margens=None) -> float:
    """Largura útil (cm) da página: papel menos as margens esquerda e direita."""
    w, h = PAPEIS.get(papel, PAPEIS["A4"])
    esq, dir_ = (margens or ABNT["margens"])[:2]
    return round((h if orientacao == "paisagem" else w) - esq - dir_, 2)


def limitar(linhas: list, maximo: int) -> tuple[list, int]:
    """(linhas mostradas, quantas ficaram de fora); maximo 0 = todas."""
    if not maximo or len(linhas) <= maximo:
        return linhas, 0
    return linhas[:int(maximo)], len(linhas) - int(maximo)


def filtrar_razao(aisc: dict | None, minimo) -> dict | None:
    """Só as barras com razão ≥ minimo (0/None = todas) — passo a passo só das barras mais solicitadas."""
    if not aisc or not minimo:
        return aisc
    return {f: r for f, r in aisc.items() if r.get("razao", 0.0) >= float(minimo)}


def disponiveis(proj, aisc=None, extras: dict | None = None) -> list[str]:
    """Verificações que o modelo/resultado tem (para o diálogo mostrar só essas): barras e flechas sempre;
    chumbadores se algum apoio tem; fadiga/abraçadeiras/içamento se já calculados (extras = {chave: resultado})."""
    m = proj.sap
    out = ["barras", "flechas"]
    if getattr(m, "chumbadores", None):
        out.append("chumbadores")
    if getattr(m, "sapatas", None):
        out.append("sapatas")
    for k in ("fadiga", "abracadeiras", "icamento"):
        if (extras or {}).get(k):
            out.append(k)
    if "icamento" not in out:
        try:
            from nucleo.icamento_geo import gancho_do_esboco
            if gancho_do_esboco(m) is not None:
                out.append("icamento")
        except Exception:  # noqa: BLE001 — sem esboço de içamento
            pass
    return out
