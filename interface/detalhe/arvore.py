"""Árvore do desenho à esquerda da folha (como o FeatureManager do desenho do SOLIDWORKS): Folhas → Vistas →
anotações (cotas, balões) e as notas da folha. Clique num nó: vai para a folha e seleciona o item nela; clique
direito: o mesmo menu da folha (interface/detalhe/menus). A seleção na folha marca o nó."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

PAPEL = Qt.UserRole + 1
MAX_FILHOS = 200            # anotações listadas por vista (galpão: centenas de cotas/balões)


class Arvore(QTreeWidget):
    def __init__(self, ed):
        super().__init__()
        self.ed = ed
        self.setHeaderHidden(True)
        self.setMinimumWidth(160)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.itemClicked.connect(self._clicou)
        self.customContextMenuRequested.connect(self._menu)
        self._por_gid: dict = {}
        self._mudando = False

    def _no(self, pai, texto: str, k: int, gid: str | None) -> QTreeWidgetItem:
        it = QTreeWidgetItem(pai, [texto])
        it.setData(0, PAPEL, (k, gid))
        if gid:
            self._por_gid[(k, gid)] = it
        return it

    def atualizar(self):
        des = self.ed.des
        self._mudando = True
        self.clear()
        self._por_gid = {}
        if des is None:
            self._mudando = False
            return
        for k, fo in enumerate(des.folhas):
            nf = self._no(self, f"{fo.nome} ({fo.formato.rstrip('R')}"
                                f"{', ' + I.t('retrato') if F.retrato(fo.formato) else ''})", k, None)
            if fo.blocos:
                self._no(nf, I.t("Lista de corte"), k, "tabela:0")
            for v in fo.vistas:
                nv = self._no(nf, f"{v.titulo} ({F.escala_texto(v.escala)})", k, "vista:" + v.id)
                cs = [c for c in v.cotas if not c.get("oculta")]
                bs = [b for b in v.baloes if not b.get("oculto")]
                for c in cs[:MAX_FILHOS]:
                    self._no(nv, f"{I.t('Cota')} {c['texto']}", k, "cota:" + c["id"])
                for b in bs[:MAX_FILHOS]:
                    n = "?" if b.get("numero") is None or b.get("orfao") else str(b["numero"])
                    self._no(nv, f"{I.t('Balão')} {n}", k, "balao:" + b["id"])
            for nt in fo.notas:
                self._no(nf, f"{I.t('Nota')}: {str(nt.get('texto', ''))[:30]}", k, "nota:" + str(nt.get("id")))
            nf.setExpanded(k == self.ed.k)
        self._mudando = False

    def _clicou(self, it, _col=0):
        k, gid = it.data(0, PAPEL)
        if k != self.ed.k:
            self.ed.mostrar_folha(k)
        alvo = self.ed.cena.itens.get(gid) if gid else None
        if alvo is not None:
            self._mudando = True
            self.ed.cena.clearSelection()
            alvo.setSelected(True)
            self.ed.vista.ensureVisible(alvo)
            self._mudando = False

    def marcar(self, sel):
        if self._mudando:
            return
        self._mudando = True
        self.clearSelection()
        for s in sel:
            it = self._por_gid.get((self.ed.k, s.g.id))
            if it is not None:
                it.setSelected(True)
                self.scrollToItem(it)
        self._mudando = False

    def _menu(self, p):
        it = self.itemAt(p)
        if it is None:
            return
        self._clicou(it)
        k, gid = it.data(0, PAPEL)
        from interface.detalhe import menus
        if gid is None:
            menus.menu_folha(self.ed, k, self.viewport().mapToGlobal(p))
        else:
            menus.menu_cena(self.ed, self.viewport().mapToGlobal(p), None)
