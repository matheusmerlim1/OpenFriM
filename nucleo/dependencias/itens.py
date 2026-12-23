"""Nome e tipo de cada item do modelo (para o diálogo "Confirmar exclusão" e as mensagens de erro) e as barras de um
item (membro estrutural, treliça, barras de linhas)."""
from __future__ import annotations

TIPOS = {"plano": "Plano", "esboco": "Esboço", "chapa": "Chapa", "recurso_chapa": "Recurso da chapa",
         "trelica": "Feature", "acessorio": "Acessório", "canto": "Tratamento de canto", "aparo": "Aparar/Estender",
         "membro": "Membro estrutural", "barras": "Membro estrutural", "membros": "Membros estruturais",
         "material": "Material", "secao": "Seção", "fixacao": "Fixação", "link": "Link", "padrao": "Padrão de carga",
         "nodal": "Carga nodal", "dist": "Carga distribuída", "pontual": "Carga pontual", "carga_area": "Carga de área",
         "peso_proprio": "Gravidade", "combo": "Combinação", "area": "Área", "linha": "Linha do esboço",
         "arco": "Arco do esboço", "aresta": "Aresta de perfil (referência)", "chapa_carga": "Carga de área da chapa",
         "entidades_plano": "Esboço solto no plano", "convertida": "Linha convertida (referência)",
         "sapata": "Sapata"}
NOMES_RECURSO = {"cortes": "Corte", "furos_assist": "Furo", "chanfros": "Chanfro", "furos_esboco": "Furo"}


def tipo(item) -> str:
    return TIPOS.get(item[0], item[0])


def esboco(m) -> dict:
    from nucleo.esboco import esboco_do_modelo
    return esboco_do_modelo(m)


def chapa(m, nome) -> dict | None:
    return next((c for c in esboco(m).get("chapas", []) if c["nome"] == nome), None)


def nome(m, item) -> str:
    """Nome curto do item, como na árvore (Esboço1, Chapa1, Nó 2, W200X26.6 — 3 barra(s)…)."""
    t = item[0]
    if t == "recurso_chapa":
        c = chapa(m, item[1]) or {}
        lst = c.get(item[2]) or []
        x = lst[item[3]] if item[3] < len(lst) else None
        if item[2] == "furos_esboco" and x:
            return f"{x['nome']} ({item[1]})"
        return f"{NOMES_RECURSO.get(item[2], item[2])}{item[3] + 1} ({item[1]})"
    if t == "canto":
        rot = getattr(m, "rotulos", {}).get("juntas", {}).get(item[1], item[1])
        return f"Nó {rot}"
    if t == "membro":
        return str(item[1])
    if t == "membros":
        return f"{len(item[1])} perfis"
    if t == "barras":
        secs = sorted({m.barras[f].get("secao", "") for f in item[1] if f in m.barras})
        return f"{', '.join(secs) or 'barras'} — {len(item[1])} barra(s)"
    if t in ("fixacao", "sapata"):
        return f"nó {item[1]}"
    if t == "link":
        return m.nome_link(item[1]) if hasattr(m, "nome_link") else str(item[1])
    if t in ("nodal", "dist", "pontual", "carga_area"):
        return f"{item[1]} nº {item[2] + 1}" + _alvo_carga(m, item)
    if t == "peso_proprio":
        return f"peso próprio de {item[1]}"
    if t == "area":
        return f"Área {item[1]}"
    if t in ("linha", "arco", "aresta", "convertida"):
        return f"{'A' if t == 'arco' else 'L'}{item[2]} ({item[1]})"
    if t == "chapa_carga":
        return f"carga de área de {item[1]}"
    if t == "entidades_plano":
        return f"linhas soltas no {item[1]}"
    return str(item[1]) if len(item) > 1 else t


def _alvo_carga(m, item) -> str:
    p = m.padroes.get(item[1])
    try:
        if item[0] == "nodal":
            return f", nó {p.nos[item[2]][0]}"
        if item[0] in ("dist", "pontual"):
            return f", barra {getattr(p, 'barras' if item[0] == 'dist' else 'pontos')[item[2]].barra}"
        return f", área {p.areas[item[2]].area}"
    except (AttributeError, IndexError):
        return ""


def rotulo(m, item) -> str:
    """"Esboço1 (Esboço)" — nome + tipo, como a lista "And all dependent items" do SOLIDWORKS."""
    return f"{nome(m, item)} ({tipo(item)})"


def barras_do_item(m, item) -> list[int]:
    """Barras que saem com o item (membro, vários membros, barras, treliça)."""
    t = item[0]
    if t == "membro":
        from nucleo.arvore_modelo import grupos_membros
        return list(grupos_membros(m).get(tuple(item[1:]), []))
    if t == "membros":
        from nucleo.arvore_modelo import grupos_membros
        g = grupos_membros(m)
        return [f for ch in item[1] for f in g.get(tuple(ch[1:]), [])]
    if t == "barras":
        return [f for f in item[1] if f in m.barras]
    if t == "trelica":
        t3 = next((x for x in esboco(m).get("trelicas", []) if x["nome"] == item[1]), None)
        return [f for f in (t3 or {}).get("barras", []) if f in m.barras]
    if t == "secao":
        return [f for f, b in m.barras.items() if b.get("secao") == item[1]]
    return []
