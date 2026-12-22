"""Features de soldagem na árvore (FeatureManager do SOLIDWORKS): Tratamento de canto (um item por canto), Aparar/Estender
de perfil (um item por feature), áreas soltas
e os recursos de cada chapa (Corte, Furo, Chanfro). Itens, menu do botão direito e o que
o duplo clique / Editar / Excluir fazem — usado por estudo_pm/arvore.py e janela/cargas.py."""
from __future__ import annotations

from interface.estudo_pm import arvore_sapatas as AS
from nucleo import cantos as K

DUPLO = ("cantos", "canto", "recurso_chapa", "acessorio", "area", "grupo_areas", "aparo", "linga", "grupo_lingas",
         "laje", "sapata", "grupo_sapatas")
EXCLUIVEIS = ("canto", "recurso_chapa", "aparo")
NOMES_RECURSO = {"cortes": "Corte", "furos_assist": "Furo", "chanfros": "Chanfro", "furos_esboco": "Furo"}
ICONE_EXTRA = {"linha": "trelica", "envolve": "andaime", "tubos": "incluir_tubo"}   # treliça da linha; envolvente =
# forma do Andaime; Tubos-N = feature do Incluir tubo


def nome_icone(tipo: str) -> str:
    """Ícone da feature do pau de carga/andaime na árvore = o do botão que a cria (ribbon_soldagem: o tipo "pegaviga"
    tem o ícone "pega_viga" — a árvore usava o tipo como nome e o Pega viga ficava sem ícone, 18/dez)."""
    from interface.janela.ribbon_soldagem import GUARDA_CORPO, PAU_DE_CARGA, PEGA_VIGA, PLATAFORMA
    botoes = {modo: ic for modo, ic, *_ in PAU_DE_CARGA + PLATAFORMA + PEGA_VIGA + GUARDA_CORPO}
    return ICONE_EXTRA.get(tipo) or botoes.get(tipo, tipo)


def itens(arv, m, e):
    """Põe na árvore os cantos e os acessórios (os recursos das chapas ficam sob cada chapa: itens_chapa)."""
    from interface.icones import icone
    cs = [c for c in K.lista(e) if c["no"] in m.juntas]
    if cs:
        pai = arv._item(arv, f"Tratamento de canto — {len(cs)} canto(s)", ("cantos",))
        pai.setIcon(0, icone("canto", 16))
        pai.setToolTip(0, "Duplo clique: bolinhas em todos os cantos (clique numa para editar).")
        for c in cs:
            it = arv._item(pai, K.texto(m, c), ("canto", c["no"]))
            it.setIcon(0, icone("canto", 14))
            it.setToolTip(0, "Duplo clique: editar este canto (popup na bolinha). Del: excluir.")
    from nucleo import aparar_perfil as AP
    for a in AP.lista(e):
        if a.get("_previa"):
            continue
        it = arv._item(arv, AP.texto(a), ("aparo", a["nome"]))
        it.setIcon(0, icone("aparar_perfil", 16))
        it.setToolTip(0, "Aparar/Estender de perfil — duplo clique: editar (limite, tipo, extensão). Del: excluir "
                         "(os perfis voltam ao comprimento de antes).")
    soltas = sorted(k for k, a in m.areas.items() if not a.get("chapa") and not a.get("reforco"))
    if soltas:                                          # áreas desenhadas com o botão Áreas (as das chapas ficam nelas)
        pai = arv._item(arv, f"Áreas (cascas) — {len(soltas)}", ("grupo_areas",))
        pai.setIcon(0, icone("area", 16))
        for k in soltas:
            a = m.areas[k]
            it = arv._item(pai, f"Área {k} — {a.get('secao', '?')}, {len(a.get('nos', []))} nós", ("area", k))
            it.setToolTip(0, "Duplo clique: tabela de áreas (seção, cargas).")
    AS.itens(arv, m)                                    # Sapatas — N (22/dez)


def itens_chapa(arv, pai, c):
    """Corte / Furo / Chanfro da chapa como filhos do item dela."""
    from interface.icones import icone
    for chave, nome in NOMES_RECURSO.items():
        for k, x in enumerate(c.get(chave) or []):
            txt = (f"{x['nome']} — Ø{x['d']:g} mm, {x['tipo']} · {x['esboco']}" if chave == "furos_esboco" else
                   f"{nome}{k + 1} — {x}" if chave == "cortes" else
                   f"{nome}{k + 1} — Ø{x[3]:g} mm" if chave == "furos_assist" else f"{nome}{k + 1} — {x[3]:g} mm")
            it = arv._item(pai, txt, ("recurso_chapa", c["nome"], chave, k))
            it.setIcon(0, icone({"cortes": "corte", "furos_assist": "furo", "chanfros": "chanfro",
                                 "furos_esboco": "furo"}[chave], 14))
            it.setToolTip(0, "Duplo clique: editar a chapa. Del: excluir este recurso.")


def menu(arv, mn, ch) -> bool:
    """Entradas do botão direito; True se o item é daqui (esboço/perfil: só põe Ocultar/Mostrar e devolve False)."""
    from interface.estudo_pm.arvore_dependencias import menu_excluir
    from interface import lingas_ui as LU
    if AS.menu(arv, mn, ch):                             # sapata: Editar / Excluir (22/dez)
        return True
    if LU.menu(arv, mn, ch):                             # linga (elemento próprio, 22/dez); membro: Converter em linga
        return True
    menu_excluir(arv, mn, ch)                            # material, área, linha/arco: Excluir (22/dez)
    from interface.estudo_pm.arvore_concreto import menu as menu_concreto
    if menu_concreto(arv, mn, ch):                       # laje de concreto (22/dez)
        return True
    if ch[0] in ("esboco", "membro"):
        oculto = tuple(ch) in getattr(arv, "ocultos_vista", set())
        mn.addAction("Mostrar" if oculto else "Ocultar", lambda: arv.acao.emit("ocultar", ch))
        return False
    if ch[0] == "cantos":
        mn.addAction("Editar tratamento de canto…", lambda: arv.editar.emit(ch))
    elif ch[0] == "canto":
        mn.addAction("Editar tratamento de canto…", lambda: arv.editar.emit(ch))
        mn.addAction("Excluir (Del)", lambda: arv.excluir.emit(ch))
    elif ch[0] == "aparo":
        mn.addAction("Editar Aparar/Estender…", lambda: arv.editar.emit(ch))
        mn.addAction("Excluir (Del)", lambda: arv.excluir.emit(ch))
    elif ch[0] == "recurso_chapa":
        mn.addAction(f"Editar {ch[1]}…", lambda: arv.editar.emit(ch))
        mn.addAction("Excluir (Del)", lambda: arv.excluir.emit(ch))
    else:
        return False
    return True


# ---- ações (janela) -----------------------------------------------------------------------------------------------
def editar(j, ch) -> bool:
    """Duplo clique / Editar: reabre o comando com os valores do item. False se o item não é daqui."""
    from interface.estudo_pm.arvore_concreto import editar as editar_concreto
    if editar_concreto(j, ch) or AS.editar(j, ch):      # concreto (seção, laje, material) ou sapata (22/dez)
        return True
    if ch[0] == "cantos":
        j.esb.escolher_canto()
    elif ch[0] == "canto":
        j.esb.escolher_canto(ch[1])
    elif ch[0] == "aparo":
        j.esb.editar_aparo(ch[1])
    elif ch[0] == "recurso_chapa" and ch[2] == "furos_esboco":     # Furo (Hole Wizard): esboço + painel
        j.esb.editar_furo(ch[1], ch[3])
    elif ch[0] == "recurso_chapa":
        j.esb.abrir_chapa(editar=ch[1])
    elif ch[0] in ("linga", "grupo_lingas"):
        from interface.lingas_ui import converter
        converter(j, ch)
    else:
        return False
    return True


def excluir(j, ch) -> bool:
    """Del / Excluir: tira o canto, o acessório ou o recurso da chapa (com desfazer). False se não é daqui."""
    from nucleo import chapas as CH
    from nucleo.esboco import esboco_do_modelo
    if AS.excluir(j, ch):
        return True
    if ch[0] not in EXCLUIVEIS:
        return False
    m = j.proj.sap
    e = esboco_do_modelo(m)
    if ch[0] == "aparo":
        j.esb.excluir_aparo(ch[1])                       # com desfazer; as pontas voltam ao comprimento
    elif ch[0] == "canto":
        j.marco()
        K.remover(m, e, ch[1])
        j.log(f"Tratamento de canto do nó {ch[1]} excluído.")
    else:
        j.marco()
        c = next(x for x in CH.lista(e) if x["nome"] == ch[1])
        c[ch[2]] = [x for k, x in enumerate(c.get(ch[2]) or []) if k != ch[3]]
        CH.reconstruir(m, c["nome"])
        j.log(f"{NOMES_RECURSO[ch[2]]} excluído de {ch[1]}.")
    j.arvore.carregar(m)
    j.editor.recarregar()
    j._modelo_mudou()
    return True
