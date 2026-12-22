"""Sapatas na árvore do modelo (22/dez): grupo "Sapatas — N" com um item por sapata ("sapata", junta) — texto da
sapata, duplo clique / Editar reabre o painel com o nó e os dados, Del / Excluir tira a sapata (o apoio fica).
A sapata depende do apoio do nó (nucleo/dependencias: excluir a fixação leva a sapata junto)."""
from __future__ import annotations

TIPOS = ("sapata", "grupo_sapatas")


def itens(arv, m) -> int:
    """Põe o grupo na árvore; devolve o nº de sapatas."""
    from interface.icones import icone
    from nucleo import sapatas as SP
    from nucleo import sapatas_dados as D
    sps = SP.sapatas(m)
    if not sps:
        return 0
    pai = arv._item(arv, f"Sapatas — {len(sps)}", ("grupo_sapatas",))
    pai.setIcon(0, icone("sapata", 16))
    pai.setToolTip(0, "Sapatas isoladas sob os apoios — duplo clique: painel Sapata (clique em mais nós).")
    for j, s in sps.items():
        try:
            txt = D.texto(D.normalizar(s))
        except ValueError as e:
            txt = f"dados inválidos: {e}"
        it = arv._item(pai, f"Nó {m.nome_junta(j)} — {txt}", ("sapata", j))
        it.setIcon(0, icone("sapata", 14))
        it.setToolTip(0, "Duplo clique: editar esta sapata. Del: excluir (o apoio continua).")
    return len(sps)


def menu(arv, mn, ch) -> bool:
    if ch[0] == "grupo_sapatas":
        mn.addAction("Nova sapata…", lambda: arv.editar.emit(ch))
    elif ch[0] == "sapata":
        mn.addAction("Editar sapata…", lambda: arv.editar.emit(ch))
        mn.addAction("Excluir (Del)", lambda: arv.excluir.emit(ch))
    else:
        return False
    return True


def editar(j, ch) -> bool:
    if ch[0] not in TIPOS:
        return False
    from interface.janela import sapata_painel as SPP
    SPP.abrir(j, ch[1] if ch[0] == "sapata" else None)
    return True


def excluir(j, ch) -> bool:
    if ch[0] != "sapata":
        return False
    from nucleo import sapatas as SP
    m = j.proj.sap
    j.marco()
    SP.definir(m, ch[1], None)
    j.log(f"Sapata do nó {m.nome_junta(ch[1])} excluída (o apoio continua; Ctrl+Z desfaz).")
    j.arvore.carregar(m)
    j.editor.recarregar()
    j._modelo_mudou()
    return True
