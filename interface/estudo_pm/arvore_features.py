"""Features de soldagem na árvore (FeatureManager do SOLIDWORKS): Tratamento de canto (um item por canto), Tampa /
Reforço / Solda (acessórios) e os recursos de cada chapa (Corte, Furo, Chanfro). Itens, menu do botão direito e o que
o duplo clique / Editar / Excluir fazem — usado por estudo_pm/arvore.py e janela/cargas.py."""
from __future__ import annotations

from nucleo import acessorios as ACC
from nucleo import cantos as K

DUPLO = ("cantos", "canto", "acessorio", "recurso_chapa")
EXCLUIVEIS = ("canto", "acessorio", "recurso_chapa")
NOMES_RECURSO = {"cortes": "Corte", "furos_assist": "Furo", "chanfros": "Chanfro", "furos_esboco": "Furo"}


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
    soltas = sorted(k for k, a in m.areas.items() if not a.get("chapa") and not a.get("reforco"))
    if soltas:                                          # áreas desenhadas com o botão Áreas (as das chapas ficam nelas)
        pai = arv._item(arv, f"Áreas (cascas) — {len(soltas)}", ("grupo_areas",))
        pai.setIcon(0, icone("area", 16))
        for k in soltas:
            a = m.areas[k]
            it = arv._item(pai, f"Área {k} — {a.get('secao', '?')}, {len(a.get('nos', []))} nós", ("area", k))
            it.setToolTip(0, "Duplo clique: tabela de áreas (seção, cargas).")
    for a in ACC.lista(e):
        it = arv._item(arv, f"{a['nome']}  — {texto_acessorio(a)}", ("acessorio", a["nome"]))
        it.setIcon(0, icone(a["tipo"], 16))
        it.setToolTip(0, f"{ACC.TIPOS[a['tipo']]}. Duplo clique: editar. Del: excluir.")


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


def texto_acessorio(a: dict) -> str:
    if a["tipo"] == "tampa":
        return f"{a['espessura']:g} mm na barra {a['barras'][0]} (ponta {a['ponta'].upper()})"
    if a["tipo"] == "reforco":
        return f"{a['d1']:g} × {a['d2']:g} × {a['espessura']:g} mm no nó {a['no']}"
    return f"filete {a['perna']:g} mm no nó {a['no']}"


def menu(arv, mn, ch) -> bool:
    """Entradas do botão direito; True se o item é daqui (esboço/perfil: só põe Ocultar/Mostrar e devolve False)."""
    if ch[0] in ("esboco", "membro"):
        oculto = tuple(ch) in getattr(arv, "ocultos_vista", set())
        mn.addAction("Mostrar" if oculto else "Ocultar", lambda: arv.acao.emit("ocultar", ch))
        return False
    if ch[0] == "cantos":
        mn.addAction("Editar tratamento de canto…", lambda: arv.editar.emit(ch))
    elif ch[0] == "canto":
        mn.addAction("Editar tratamento de canto…", lambda: arv.editar.emit(ch))
        mn.addAction("Excluir (Del)", lambda: arv.excluir.emit(ch))
    elif ch[0] == "acessorio":
        mn.addAction(f"Editar {ch[1]}…", lambda: arv.editar.emit(ch))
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
    if ch[0] == "cantos":
        j.esb.escolher_canto()
    elif ch[0] == "canto":
        j.esb.escolher_canto(ch[1])
    elif ch[0] == "acessorio":
        editar_acessorio(j.esb, ch[1])
    elif ch[0] == "recurso_chapa" and ch[2] == "furos_esboco":     # Furo (Hole Wizard): esboço + painel
        j.esb.editar_furo(ch[1], ch[3])
    elif ch[0] == "recurso_chapa":
        j.esb.abrir_chapa(editar=ch[1])
    else:
        return False
    return True


def editar_acessorio(esb, nome: str) -> bool:
    """Abre a ferramenta (Tampa / Reforço / Solda) com a seleção e os valores do acessório; o ✓ regrava com o mesmo
    nome (fica no mesmo ponto da linha do tempo)."""
    a = next((x for x in ACC.lista(esb.m.esboco or {}) if x["nome"] == nome), None)
    if a is None:
        return False
    esb.iniciar_solda(a["tipo"])
    for k in list(esb.pfs.campos):
        if k in a:
            esb.pfs.definir(k, a[k])
    if a["tipo"] == "tampa":
        f = a["barras"][0]
        esb._fs = {"barra": f, "ponta": a["ponta"], "nome": nome}
        esb._fs_pts = [esb.m.juntas[esb.m.barras[f][a["ponta"]]]]
    else:
        esb._fs = {"no": a["no"], "barras": list(a["barras"]), "nome": nome}
        esb._fs_pts = [esb.m.juntas[a["no"]]]
    esb.pfs.definir_sel(f"Editando {nome} — {texto_acessorio(a)}")
    esb.pfs.lb_titulo.setText(f"{ACC.TIPOS[a['tipo']]} — editar {nome}")
    esb.j.desenhar()
    return True


def excluir(j, ch) -> bool:
    """Del / Excluir: tira o canto, o acessório ou o recurso da chapa (com desfazer). False se não é daqui."""
    from nucleo import chapas as CH
    from nucleo.esboco import esboco_do_modelo
    if ch[0] not in EXCLUIVEIS:
        return False
    m = j.proj.sap
    e = esboco_do_modelo(m)
    j.marco()
    if ch[0] == "canto":
        K.remover(m, e, ch[1])
        j.log(f"Tratamento de canto do nó {ch[1]} excluído.")
    elif ch[0] == "acessorio":
        ACC.remover(m, e, ch[1])
        j.log(f"{ch[1]} excluído.")
    else:
        c = next(x for x in CH.lista(e) if x["nome"] == ch[1])
        c[ch[2]] = [x for k, x in enumerate(c.get(ch[2]) or []) if k != ch[3]]
        CH.reconstruir(m, c["nome"])
        j.log(f"{NOMES_RECURSO[ch[2]]} excluído de {ch[1]}.")
    j.arvore.carregar(m)
    j.editor.recarregar()
    j._modelo_mudou()
    return True
