"""Árvore do modelo × concreto (22/dez): pasta "Concreto" com as seções de concreto (pilar/viga, com a armadura em
texto: "Pilar 300 × 500 — 8Ø16 · Ø6,3 c/15") e as lajes. Clique numa seção realça as barras dela (chave ("secao",
nome), a mesma do resto da árvore); duplo clique reabre o diálogo Pilar/Viga de concreto; Excluir passa pelo sistema
de dependências (barras que usam a seção). Laje: duplo clique edita (espessura, armadura); Excluir tira a chapa.
Material concreto: duplo clique abre o diálogo Material concreto."""
from __future__ import annotations


def encher(arv, m) -> None:
    from interface.icones import icone
    from nucleo.concreto import lajes as LJ, secoes as SC
    secs, lajes = SC.lista(m), LJ.lista(m)
    if not secs and not lajes:
        return
    pasta = arv._item(arv, f"Concreto — {len(secs)} seção(ões), {len(lajes)} laje(s)", ("grupo_concreto",))
    pasta.setIcon(0, icone("pilar_concreto", 16))
    for nome in secs:
        s = m.secoes[nome]
        n = sum(1 for b in m.barras.values() if b["secao"] == nome)
        it = arv._item(pasta, f"{nome}  — {SC.resumo(s)} · {n} barra(s)", ("secao", nome))
        it.setIcon(0, icone("pilar_concreto" if s["Concreto"].get("elemento") == "pilar" else "viga_concreto", 16))
        it.setToolTip(0, "Clique: realça as barras. Duplo clique: editar seção e armadura. Del: excluir.")
    for c in lajes:
        it = arv._item(pasta, f"{c['nome']}  — laje h = {c['espessura']:g} mm, {c['material']} · "
                              f"{LJ.legenda(c['laje'])}", ("laje", c["nome"]))
        it.setIcon(0, icone("laje_concreto", 16))
        it.setToolTip(0, "Duplo clique: editar a laje (espessura, concreto, armadura).")


def _secao_concreto(j, ch) -> bool:
    from nucleo.concreto.secoes import e_concreto
    return bool(ch) and ch[0] == "secao" and e_concreto(j.proj.sap.secoes.get(ch[1]))


def editar(j, ch) -> bool:
    """Duplo clique / Editar nos itens de concreto. False se o item não é de concreto."""
    from interface.janela import concreto_acoes as A
    from nucleo.concreto.materiais import e_concreto
    if not getattr(j, "proj", None) or not ch:
        return False
    if _secao_concreto(j, ch):
        A.secao(j, nome=ch[1])
    elif ch[0] == "laje":
        A.laje(j, chapa=ch[1])
    elif ch[0] == "material" and e_concreto(j.proj.sap.materiais.get(ch[1])):
        A.material(j, nome=ch[1])
    else:
        return False
    return True


def menu(arv, mn, ch) -> bool:
    """Botão direito nos itens de concreto (True = tratado aqui)."""
    if not ch:
        return False
    if ch[0] == "laje":
        mn.addAction("Editar laje…", lambda: arv.editar.emit(ch))
        mn.addAction("Excluir laje", lambda: arv.excluir.emit(("chapa", ch[1])))
        return True
    if ch[0] == "secao" and getattr(arv, "m", None) is not None and ch[1] in arv.m.secoes \
            and arv.m.secoes[ch[1]].get("Concreto"):
        mn.addAction("Editar seção de concreto…", lambda: arv.editar.emit(ch))
    return False
