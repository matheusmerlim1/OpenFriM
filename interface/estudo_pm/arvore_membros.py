"""Membros estruturais na árvore (FeatureManager): os membros feitos com GRUPOS (22/dez, painel Membro
estrutural) aparecem com os grupos como filhos — "W150X29.8 — Grupo1 (2 barras, 0°)" —; as demais barras continuam
agrupadas por (perfil, ponto de inserção, ângulo), como antes. As chaves dos itens são as de sempre (("membro",
perfil, ponto, ângulo)): clicar realça, duplo clique edita (reabre todos os grupos do membro), Del exclui."""
from __future__ import annotations

from interface.icones import icone
from nucleo import arvore_modelo as A
from nucleo.esboco_modelo import membro_grupos as MG

DICA = "Clique: realça as barras. Duplo clique: editar (perfil, ponto de inserção, rotação)."


def texto_grupo(m, nome: str, barras) -> str:
    ch = A.chave_membro(m, barras[0])
    return f"{ch[0]} — {nome} ({len(barras)} barra{'s' if len(barras) != 1 else ''}, {ch[2]:g}°)"


def encher(arv, pecas, m):
    """Itens dos membros dentro de "Membros estruturais"."""
    gm = A.grupos_membros(m)
    try:
        com_grupos = MG.arvore(m)
    except Exception:  # noqa: BLE001 — a árvore nunca cai por causa dos grupos
        com_grupos = []
    nos_grupos = set().union(*(x["barras"] for x in com_grupos)) if com_grupos else set()
    from nucleo.lingas import lingas
    nos_grupos |= set(lingas(m))                       # lingas: grupo "Lingas" próprio (interface/lingas_ui)
    for x in com_grupos:
        ch0 = A.chave_membro(m, x["grupos"][0][2][0])
        im = arv._item(pecas, A.texto_membro(m, ch0, sorted(x["barras"])), ("membro",) + ch0)
        im.setIcon(0, icone("membro", 14))
        im.setToolTip(0, f"{x['nome']}: {len(x['grupos'])} grupo(s). " + DICA)
        for nome, _cfg, fs in x["grupos"]:
            ig = arv._item(im, texto_grupo(m, nome, fs), ("membro",) + A.chave_membro(m, fs[0]))
            ig.setIcon(0, icone("membro", 14))
            ig.setToolTip(0, DICA)
        im.setExpanded(True)
    for ch, fs in gm.items():
        resto = [f for f in fs if f not in nos_grupos]
        if not resto:
            continue
        im = arv._item(pecas, A.texto_membro(m, ch, resto), ("membro",) + ch)
        im.setIcon(0, icone("membro", 14))
        im.setToolTip(0, DICA)
    from interface.lingas_ui import itens_arvore
    itens_arvore(arv, m)
