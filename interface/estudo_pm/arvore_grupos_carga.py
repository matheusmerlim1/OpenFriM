"""Árvore do estudo: cargas e fixações POR GRUPO (pedido de 23/dez: "cada dead desse é único, ou seja todas as cargas
eu aplico ele. e aí segue a mesma regra de mostrar o grupo e o ponto ou linha").

Sob cada padrão (DEAD, DEAD2, SC…) os grupos do painel de cargas (nucleo/carga_grupos): "Grupo1 — Força 10 kN
(Gravidade (−Z)) — 4 nó(s)", e dentro de cada um as cargas (nó/barra) com as chaves de sempre (("nodal", p, k)…).
Padrão com muitas cargas: uma pasta "Cargas por grupo" criada só ao abrir (como a de antes, arvore_adiada).
"Acessórios de fixação": um grupo por configuração ("Grupo1 — Engaste — nós 1, 3, 5, 7"), com os nós dentro.
Duplo clique no grupo reabre o painel nele; botão direito › Editar / Excluir; o quadrado do padrão abre a cor."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt

from nucleo import carga_grupos as G

KINDS = ("nodal", "dist", "pontual")
DUPLO = ("grupo_carga", "grupo_fixacao")


def itens_do_grupo(m, ch) -> set:
    """Chaves ("nodal"/"dist"/"pontual", p, k) das cargas do grupo ("grupo_carga", p, nome) — realce na vista."""
    if not ch or ch[0] != "grupo_carga" or m is None or ch[1] not in m.padroes:
        return set()
    g = next((g for g in G.grupos_padrao(m, ch[1]) if g["nome"] == ch[2]), None)
    return {(kd, ch[1], k) for kd, k in g["itens"]} if g else set()


def _texto_item(arv, m, p, kd, k) -> str:
    from interface.estudo_pm.textos import texto_dist, texto_nodal, texto_ponto
    pad = m.padroes[p]
    if kd == "nodal":
        return texto_nodal(*pad.nos[k])
    return texto_dist(m, pad.barras[k]) if kd == "dist" else texto_ponto(m, pad.pontos[k])


def _total(m, p, itens) -> str:
    """Resultante do grupo, como as pastas de antes: ΣFx/ΣFy/ΣFz nos nós; "total X kN" nas barras."""
    from nucleo.memoria_calculo.calculos import fmt, texto_resultante
    pad = m.padroes[p]
    F, tot = [0.0, 0.0, 0.0], 0.0
    for kd, k in itens:
        if kd == "nodal":
            F = [a + float(b) / 1e3 for a, b in zip(F, pad.nos[k][1][:3])]
        elif kd == "dist":
            tot += sum((b_ - a_) * (qa + qb) / 2 for a_, b_, qa, qb in pad.barras[k].trechos) / 1e3
        else:
            tot += pad.pontos[k].P / 1e3
    return texto_resultante(F) if any(kd == "nodal" for kd, _ in itens) else f"total {fmt(tot)} kN"


def _grupos(arv, pai, m, p):
    from interface.icones import icone
    for g in G.grupos_padrao(m, p):
        alvo = "nó(s)" if g["tipo"] in ("no", "momento") else "barra(s)"
        try:
            desc = G.descricao_carga(m, g["tipo"], g["par"])
        except (ValueError, KeyError, IndexError):
            desc = "—"
        it = arv._item(pai, f"{g['nome']} — {desc} — {len(g['membros'])} {alvo} ({_total(m, p, g['itens'])})",
                       ("grupo_carga", p, g["nome"]))
        it.setIcon(0, icone("forca" if g["tipo"] in ("no", "momento") else "distribuida", 16))
        it.setToolTip(0, "Duplo clique: abre o painel de cargas neste grupo. Botão direito: Editar / Excluir.")
        for kd, k in g["itens"]:
            arv._item(it, _texto_item(arv, m, p, kd, k), (kd, p, k))


def encher_padrao(arv, ip, m, p, pad):
    """Grupos de carga sob o item do padrão (pasta adiada no padrão com muitas cargas)."""
    n = len(pad.nos) + len(pad.barras) + len(pad.pontos)
    if not n:
        return
    if n <= arv.LIMITE_ITENS:
        _grupos(arv, ip, m, p)
        return
    pasta = arv._item(ip, f"Cargas por grupo — {n} carga(s)", ("grupos_padrao", p))
    arv._adiar(pasta, n, lambda g, p=p: _grupos(arv, g, m, p))


def encher_fixacoes(arv, fix, m):
    """Fixações agrupadas pela configuração (nucleo/carga_grupos.grupos_fixacao)."""
    from interface.icones import icone
    for g in G.grupos_fixacao(m):
        ids = ", ".join(map(str, g["membros"][:12])) + ("…" if len(g["membros"]) > 12 else "")
        it = arv._item(fix, f"{g['nome']} — {G.descricao_fixacao(g['par'])} — nó(s) {ids}",
                       ("grupo_fixacao", g["nome"]))
        it.setIcon(0, icone("fixacao", 16))
        it.setToolTip(0, "Duplo clique: abre a Fixação neste grupo. Botão direito: Editar / Excluir.")
        for j in g["membros"]:
            ch = getattr(m, "chumbadores", {}).get(j)
            cht = f" + chumbador {ch['linhas'] * ch['colunas']}×{ch['d']}" if ch else ""
            x, y, z = (float(v) for v in m.juntas[j])
            arv._item(it, f"Nó {j} — ({x:.0f}; {y:.0f}; {z:.0f}){cht}", ("fixacao", j))


def menu(arv, mn, ch) -> bool:
    """Editar / Excluir dos grupos; "Cor do padrão…" no padrão. True = menu pronto (sem os itens gerais)."""
    if ch[0] == "padrao":
        mn.addAction("Cor do padrão…", lambda: arv.acao.emit("cor_padrao", ch[1]))
        return False
    if ch[0] not in DUPLO:
        return False
    mn.addAction("Editar…", lambda: arv.editar.emit(ch))
    mn.addAction("Excluir grupo (Del)", lambda: arv.excluir.emit(ch))
    return True


def editar(j, ch) -> bool:
    """Duplo clique / Editar num grupo: o painel de cargas (ou Fixação) abre nele."""
    if not ch or ch[0] not in DUPLO:
        return False
    j.abrir_carga_clique("apoio" if ch[0] == "grupo_fixacao" else "no", editando=tuple(ch))
    return True


def excluir(j, ch) -> bool:
    """Excluir grupo: as cargas (ou fixações) dele saem do modelo (Ctrl+Z desfaz)."""
    if not ch or ch[0] not in DUPLO:
        return False
    from nucleo.carga_grupos_aplicar import aplicar_grupos
    m = j.proj.sap
    if ch[0] == "grupo_carga":
        gs = [{"nome": g["nome"], "tipo": g["tipo"], "par": dict(g["par"], padrao=ch[1]), "sel": g["membros"],
               "orig": {"padrao": ch[1], "itens": g["itens"]}, "excluido": g["nome"] == ch[2]}
              for g in G.grupos_padrao(m, ch[1])]
        abertos, fix = [ch[1]], False
    else:
        gs = [{"nome": g["nome"], "tipo": "apoio", "par": g["par"], "sel": g["membros"],
               "orig": {"nos": g["membros"]}, "excluido": g["nome"] == ch[1]} for g in G.grupos_fixacao(m)]
        abertos, fix = [], True
    j.marco()
    for msg in aplicar_grupos(m, gs, abertos, fix):
        j.log(msg)
    j.log(f"{ch[-1]} excluído (Ctrl+Z desfaz).")
    j.destaque = None
    j.editor.recarregar()
    j._modelo_mudou()
    return True


class _FiltroCor(QObject):
    """Clique no quadrado colorido do padrão: abre o seletor de cor (a janela troca a cor do padrão)."""

    def __init__(self, arv):
        super().__init__(arv)
        self.arv = arv

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton:
            p = padrao_no_quadrado(self.arv, ev.position().toPoint())
            if p is not None:
                self.arv.acao.emit("cor_padrao", p)
                return True
        return False


def instalar_cor(arv) -> None:
    arv.viewport().installEventFilter(_FiltroCor(arv))


def retangulo_quadrado(arv, it):
    """Retângulo (no viewport) do ícone colorido do item do padrão."""
    from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
    opt = QStyleOptionViewItem()
    arv.initViewItemOption(opt)
    opt.rect = arv.visualItemRect(it)
    opt.features |= QStyleOptionViewItem.HasDecoration | QStyleOptionViewItem.HasCheckIndicator
    opt.icon = it.icon(0)
    opt.decorationSize = arv.iconSize() if arv.iconSize().isValid() else opt.decorationSize
    return arv.style().subElementRect(QStyle.SE_ItemViewItemDecoration, opt, arv)


def padrao_no_quadrado(arv, pos):
    """Nome do padrão se pos (viewport) está sobre o quadrado colorido dele; senão None."""
    it = arv.itemAt(pos)
    ch = it.data(0, Qt.UserRole) if it is not None else None
    if not ch or ch[0] != "padrao":
        return None
    return ch[1] if retangulo_quadrado(arv, it).adjusted(-2, -2, 2, 2).contains(pos) else None
