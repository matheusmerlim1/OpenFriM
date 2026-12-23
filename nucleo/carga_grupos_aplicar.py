"""Gravar os grupos do painel de cargas / Fixação (nucleo/carga_grupos): ✓ aplica TODOS os grupos mudados de uma vez.

Cada grupo do painel: {"nome", "tipo" (no, momento, dist, ponto, apoio, sapata), "par" (formato de
nucleo/carga_clique), "sel" (nós/barras), "orig" (o que ele tinha no modelo ao abrir: {"padrao", "itens":
[(kind, k)]} nas cargas, {"nos": [...]} na fixação), "sujo" (mudou no painel), "excluido"}. Grupo sem mudança fica
como está (nem sai, nem é regravado). Os mudados: as cargas/fixações antigas saem, as novas entram (pelas funções de
nucleo/carga_clique), e os nomes/membros ficam guardados. Erro em qualquer um: o modelo volta como estava."""
from __future__ import annotations

from nucleo import carga_grupos as G
from nucleo.sap.modelo_sap import CargaBarra


def _retirar_cargas(m, alvo: dict) -> None:
    """Tira as cargas {padrão: {(kind, k)}} (índices de quando o painel abriu). Distribuída com vários trechos: os
    outros trechos ficam como cargas separadas."""
    for p, chaves in alvo.items():
        pad = m.padroes.get(p)
        if pad is None:
            continue
        for kind, lista in (("nodal", pad.nos), ("dist", pad.barras), ("pontual", pad.pontos)):
            ks = sorted({k for kd, k in chaves if kd == kind and k < len(lista)}, reverse=True)
            for k in ks:
                velha = lista.pop(k)
                if kind == "dist":
                    for tr in velha.trechos[1:]:
                        pad.barras.append(CargaBarra(velha.barra, velha.direcao, [tr]))


def _nome_unico(usados: set, nome: str) -> str:
    if nome not in usados:
        usados.add(nome)
        return nome
    k = 2
    while f"{nome} ({k})" in usados:
        k += 1
    usados.add(f"{nome} ({k})")
    return f"{nome} ({k})"


def aplicar_grupos(m, grupos: list[dict], padroes_abertos=(), fixacao_aberta: bool = False) -> list[str]:
    """Grava os grupos mudados; devolve as mensagens do log. padroes_abertos = padrões cujos grupos estavam TODOS no
    painel (a lista guardada deles é refeita); fixacao_aberta = idem para as fixações. ValueError: nada muda."""
    from nucleo import carga_clique as CC
    from nucleo.copia_rapida import copia
    from nucleo.edicao.links_cargas import definir_apoio
    nomes = ("padroes", "restricoes", "atrito", "chumbadores", "grupos_fixacao")
    antes = {k: copia(getattr(m, k, {} if k != "grupos_fixacao" else [])) for k in nomes}
    mudados = [g for g in grupos if g.get("sujo") or g.get("excluido")]
    try:
        tirar: dict = {}
        livres = set()
        for g in mudados:
            o = g.get("orig") or {}
            if o.get("itens"):
                tirar.setdefault(o["padrao"], set()).update(map(tuple, o["itens"]))
            livres |= set(o.get("nos", ()))
        _retirar_cargas(m, tirar)
        livres -= {j for g in grupos if g.get("tipo") == "apoio" and not g.get("excluido") for j in g.get("sel", ())}
        for j in sorted(livres):
            if j in m.juntas:
                definir_apoio(m, j, (False,) * 6)
        msgs = [f"Fixação retirada de {len(livres)} nó(s): {', '.join(map(str, sorted(livres)))}"] if livres else []
        for g in mudados:
            if g.get("excluido") or not g.get("sel"):
                if g.get("tipo") != "apoio" and (g.get("orig") or {}).get("itens"):
                    msgs.append(f"{g['nome']}: cargas retiradas")
                continue
            msgs.append(f"{g['nome']}: " + CC._aplicar(m, g["tipo"], g["sel"], g["par"]))
        _guardar(m, grupos, set(padroes_abertos), fixacao_aberta)
    except ValueError:
        for k, v in antes.items():                      # o mesmo objeto (a interface guarda referências)
            atual = getattr(m, k, None)
            if isinstance(atual, dict):
                atual.clear()
                atual.update(v)
            elif isinstance(atual, list):
                atual[:] = v
            else:
                setattr(m, k, v)
        raise
    return msgs


def _guardar(m, grupos: list[dict], abertos: set, fix: bool) -> None:
    """Nomes, configuração e membros dos grupos: nos padrões abertos e nas fixações, a lista é a do painel; nos
    outros padrões (grupo que mudou de padrão), o grupo entra no fim."""
    vivos = [g for g in grupos if not g.get("excluido") and g.get("sel") and g.get("tipo") != "sapata"]
    if fix:
        usados: set = set()
        m.grupos_fixacao = [dict(G.registro(g), nome=_nome_unico(usados, g["nome"])) for g in vivos
                            if g["tipo"] == "apoio"]
    por_padrao: dict = {}
    for g in vivos:
        if g["tipo"] != "apoio":
            p = str(g["par"].get("padrao", "")).strip().replace(" ", "_")
            if p in m.padroes:
                por_padrao.setdefault(p, []).append(g)
    for p in abertos | set(por_padrao):
        pad = m.padroes.get(p)
        if pad is None:
            continue
        lista = [] if p in abertos else [r for r in (getattr(pad, "grupos", None) or [])
                                         if r.get("nome") not in {g["nome"] for g in por_padrao[p]}]
        usados = {r.get("nome") for r in lista}
        lista += [dict(G.registro(g), nome=_nome_unico(usados, g["nome"])) for g in por_padrao.get(p, [])]
        pad.grupos = lista
