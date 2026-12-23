"""Árvore do modelo × dependências (como o FeatureManager do SOLIDWORKS): o que o Del exclui (um item ou vários
marcados), "Excluir" no botão direito dos itens que não tinham, e o erro de referência — ícone com "!" vermelho no
item e nos pais até a raiz, dica com a mensagem "onde" (nucleo.dependencias.erros) e aviso no registro quando
aparece um erro novo. Duplo clique no item com erro abre a correção (interface/corrigir_erro.py)."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap

PAPEL_ERRO = Qt.UserRole + 7                       # mensagens de erro do item (lista de str)
NOVOS = ("material", "area", "linha", "arco", "secao", "sapata")   # passaram a ter Excluir (22/dez)
EXCLUIVEIS = ("esboco", "chapa", "trelica", "membro", "acessorio", "pontual", "carga_area", "canto", "recurso_chapa",
              "aparo", "fixacao", "link", "nodal", "dist", "peso_proprio", "padrao", "combo", "grupo_carga",
              "grupo_fixacao") + NOVOS
DUPLO = ("fixacao", "link", "nodal", "dist", "pontual", "peso_proprio", "plano", "esboco", "chapa", "trelica", "linha",
         "arco", "membro", "grupo_nodal", "padrao", "material", "grupo_pecas", "secao", "carga_area", "grupo_area",
         "area", "grupo_areas", "grupo_carga", "grupo_fixacao")
PASTA = {"nodal": "grupo_nodal", "dist": "grupo_dist", "pontual": "grupo_pontual", "carga_area": "grupo_area"}
MAX_LOG = 6


def excluivel(ch) -> bool:
    if not ch:
        return False
    if ch[0] == "plano":
        from nucleo.esboco_modelo.plano_ref import BASES
        return ch[1] not in BASES and ch[1] != "Esboço 3D"
    return ch[0] in EXCLUIVEIS


def abre_no_duplo(arv, ch) -> bool:
    """O duplo clique abre o editor (ou a correção, se o item tem erro)?"""
    from interface.estudo_pm.arvore_features import DUPLO as DF
    return bool(ch) and (ch[0] in DUPLO + DF or tuple(ch) in getattr(arv, "chaves_erro", set()))


def chave_del(arv, ch):
    """Chave para o sinal excluir no Del: vários perfis → ("membros", …); vários itens → ("varios", …); um → ele."""
    from PySide6.QtCore import Qt as _Qt
    if ch and ch[0] == "linga":                    # linga: exclusão própria (interface/lingas_ui)
        return ch
    sel = [it.data(0, _Qt.UserRole) for it in arv.selectedItems()]
    sel = [tuple(c) for c in sel if excluivel(c)]
    if len(sel) > 1:
        if all(c[0] == "membro" for c in sel):
            return ("membros", tuple(arv.membros_marcados()))
        return ("varios", tuple(sel))
    return ch if excluivel(ch) else None


def menu_excluir(arv, mn, ch) -> None:
    """Excluir no botão direito dos tipos que não tinham (material, área, linha e arco do esboço)."""
    if ch and ch[0] in NOVOS:
        mn.addAction("Excluir (Del)", lambda: arv.excluir.emit(ch))


def com_erro(ic: QIcon | None) -> QIcon:
    """O ícone com o "!" vermelho no canto (erro de referência, como o do SOLIDWORKS)."""
    px = ic.pixmap(16, 16) if ic is not None and not ic.isNull() else QPixmap()
    if px.isNull():
        px = QPixmap(16, 16)
        px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#d32f2f"))
    w, h = px.width(), px.height()
    r = QRect(w - w * 9 // 16, h - h * 9 // 16, w * 9 // 16, h * 9 // 16)
    p.drawEllipse(r)
    p.setPen(QColor("#ffffff"))
    f = QFont()
    f.setBold(True)
    f.setPixelSize(max(6, r.height() - 1))
    p.setFont(f)
    p.drawText(r, Qt.AlignCenter, "!")
    p.end()
    return QIcon(px)


def chaves_arvore(m, item, idx) -> list[tuple]:
    """Itens da árvore onde aparece o erro do item (seção → membros dela; carga na pasta ainda fechada → a pasta)."""
    if item[0] == "secao":
        return [k for k in idx if k[0] == "membro" and k[1] == item[1]]
    if item[0] in ("aresta", "convertida"):                  # linha de referência: o "!" na linha do esboço
        return [("linha", item[1], item[2])]
    if item[0] == "chapa_carga":
        return [("chapa", item[1])]
    if item not in idx and item[0] in PASTA:
        return [(PASTA[item[0]], item[1]), ("grupos_padrao", item[1])]   # pasta fechada (grupos, 23/dez)
    return [item]


def _janela(arv):
    w = arv
    while w is not None:
        if hasattr(w, "log") and hasattr(w, "proj"):
            return w
        w = w.parent()
    return None


def marcar_erros(arv, m) -> list[dict]:
    """Depois de carregar a árvore: ícone e dica de erro nos itens com referência quebrada e nos pais."""
    from nucleo import dependencias as D
    try:
        errs = D.erros(m)
    except Exception:  # noqa: BLE001 — a árvore nunca deixa de abrir por causa da conferência
        from nucleo import registro_erros as R
        R.anotar("árvore: erros de referência")
        errs = []
    arv.erros_modelo, arv.chaves_erro = errs, set()
    if errs:
        idx = {}
        for it in arv._todos():
            ch = it.data(0, Qt.UserRole)
            if ch is not None:
                idx.setdefault(tuple(ch), it)
        por: dict = {}
        for x in errs:
            for k in chaves_arvore(m, x["item"], idx):
                por.setdefault(k, []).append(x["msg"])
        marcados = set()
        for k, msgs in por.items():
            it = idx.get(k)
            if it is None:
                continue
            arv.chaves_erro.add(k)
            it.setData(0, PAPEL_ERRO, msgs)
            it.setIcon(0, com_erro(it.icon(0)))
            it.setForeground(0, QColor("#d32f2f"))
            it.setToolTip(0, "\n".join("⚠ " + x for x in msgs) + "\nDuplo clique: corrigir. Del: excluir.")
            marcados.add(id(it))
            p = it.parent()
            while p is not None:
                if id(p) not in marcados:
                    marcados.add(id(p))
                    p.setIcon(0, com_erro(p.icon(0)))
                    p.setData(0, PAPEL_ERRO, ["há erro de referência aqui dentro"])
                    p.setToolTip(0, f"⚠ Há erro de referência aqui dentro: {msgs[0]}")
                p = p.parent()
    _avisar(arv, errs)
    return errs


def _avisar(arv, errs):
    vistos = getattr(arv, "_erros_avisados", set())
    agora = {(x["item"], x["msg"]) for x in errs}
    novos = [x for x in errs if (x["item"], x["msg"]) not in vistos]
    arv._erros_avisados = agora
    j = _janela(arv) if novos else None
    if j is None:
        return
    j.log(f"⚠ {len(novos)} erro(s) de referência no modelo (ícone vermelho na árvore; duplo clique no item para "
          "corrigir; a análise roda com o que é válido):")
    for x in novos[:MAX_LOG]:
        j.log(f"   {x['msg']}")
    if len(novos) > MAX_LOG:
        j.log(f"   … e mais {len(novos) - MAX_LOG}.")
