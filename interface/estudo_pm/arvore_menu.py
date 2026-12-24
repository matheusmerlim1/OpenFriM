"""Menu do botão direito da árvore do estudo (interface/estudo_pm/arvore.ArvoreEstudo): o que cada item oferece
(editar, excluir, novo, cargas, combinações…) — separado da montagem da árvore (r22)."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu
from interface.estudo_pm import arvore_olho as OL


class MenuArvoreMixin:
    """Menu do botão direito. (parte de ArvoreEstudo)."""

    def _menu(self, pos):
        mn = self.montar_menu(pos)
        if not mn.isEmpty():
            mn.exec(self.viewport().mapToGlobal(pos))

    def montar_menu(self, pos, it=None) -> QMenu:
        """Menu do botão direito no item sob pos (ou no item dado), sem abrir — testável."""
        it = it if it is not None else self.itemAt(pos)
        ch = it.data(0, Qt.UserRole) if it else ("grupo_cargas",)
        mn = QMenu(self)
        OL.menu(self, mn, ch)                                      # Mostrar / Ocultar (olho)
        p = ch[1] if len(ch) > 1 and ch[0] not in ("fixacao", "link", "secao", "combo") else None
        if ch[0] == "plano":                                       # o Esboço 3D é um só: abre ele
            mn.addAction("Editar esboço" if ch[1] == "Esboço 3D" else "Novo esboço neste plano",
                         lambda: self.editar.emit(("plano", ch[1])))
        if ch[0] in ("esboco", "linha", "arco"):
            mn.addAction("Editar esboço", lambda: self.editar.emit(("esboco", ch[1])))
        if ch[0] == "esboco":
            mn.addAction("Excluir esboço (Del)", lambda: self.excluir.emit(ch))
            mn.addAction("Chapa com este esboço…", lambda: self.acao.emit("chapa", ch))
            mn.addAction("Referências…", lambda: self.acao.emit("referencias", ch))   # SW List External Refs
        if ch[0] == "chapa":
            mn.addAction("Editar chapa…", lambda: self.editar.emit(ch))
            mn.addAction("Excluir chapa (Del)", lambda: self.excluir.emit(ch))
        from interface.estudo_pm import arvore_features as AF, arvore_renomear as AR
        AR.menu(self, mn, ch)
        if AF.menu(self, mn, ch):
            return mn
        from interface.estudo_pm.arvore_grupos_carga import menu as menu_grupos   # grupos de carga (23/dez)
        if menu_grupos(self, mn, ch):
            return mn
        if ch[0] in ("trelica", "acessorio"):
            mn.addAction(f"Editar {ch[1]}…", lambda: self.editar.emit(ch))
            mn.addAction(f"Excluir {ch[1]} (Del)", lambda: self.excluir.emit(ch))
        if ch[0] == "plano" and ch[1] != "Esboço 3D":
            from nucleo.esboco_modelo.plano_ref import BASES
            mn.addAction("Plano a partir deste…", lambda: self.acao.emit("plano_ref", ch))
            if ch[1] not in BASES:                                 # XY/XZ/YZ da origem não saem (como no SW)
                mn.addAction("Excluir plano (Del)", lambda: self.excluir.emit(ch))
        varios = self.membros_marcados() if ch[0] == "membro" else []
        if len(varios) > 1:                                        # Shift/Ctrl: material ou exclusão de todos
            todos = ("membros", tuple(varios))
            mn.addAction(f"Editar material dos {len(varios)} perfis…", lambda: self.acao.emit("material", todos))
            mn.addAction(f"Combinar os {len(varios)} perfis em treliça…", lambda: self.acao.emit("combinar", todos))
            mn.addAction(f"Excluir os {len(varios)} perfis (Del)", lambda: self.excluir.emit(todos))
            return mn
        if ch[0] == "membro":
            mn.addAction("Editar membro estrutural…", lambda: self.editar.emit(ch))
            mn.addAction("Excluir perfil (Del)", lambda: self.excluir.emit(ch))
        if ch[0] in ("membro", "grupo_pecas"):                   # como o "Editar material" do SW
            mn.addAction("Editar material…", lambda: self.acao.emit("material", ch))
            mn.addAction("Editar perfil…", lambda: self.acao.emit("editar_perfil", ch))
        if ch[0] in ("grupo_pecas", "plano"):
            mn.addAction("Novo membro estrutural…", lambda: self.acao.emit("membro", None))
        if ch[0] in ("grupo_fix", "fixacao"):
            mn.addAction("Nova fixação…", lambda: self.acao.emit("fixacao", None))
        if ch[0] in ("grupo_fix", "grupo_links", "link", "grupo_pecas"):
            mn.addAction("Novo link (prender nós sem barra)…", lambda: self.acao.emit("link", None))
        if ch[0] in ("grupo_cargas", "padrao", "grupo_nodal", "grupo_dist", "nodal", "dist", "peso_proprio"):
            mn.addAction("Força / momento nos nós…", lambda: self.acao.emit("nodal", p))
            mn.addAction("Momento no nó…", lambda: self.acao.emit("momento", p))
            mn.addAction("Carga distribuída nas barras…", lambda: self.acao.emit("dist", p))
            mn.addAction("Carga concentrada na barra…", lambda: self.acao.emit("ponto", p))
            mn.addAction("Novo padrão de carga…", lambda: self.acao.emit("novo_padrao", None))
        if ch[0] in ("padrao", "grupo_nodal"):              # editar a carga aplicada (pedido de 15/dez)
            mn.addAction("Editar cargas nos nós…", lambda: self.acao.emit("editar_nodais", p))
        if ch[0] == "padrao":
            mn.addAction("Gravidade (peso próprio)…", lambda: self.acao.emit("peso_proprio", p))
            mn.addAction("Mostrar só este padrão", lambda: self.acao.emit("so_este", p))
        if ch[0] in ("fixacao", "link", "nodal", "dist", "peso_proprio", "carga_area", "pontual"):
            mn.addSeparator()
            mn.addAction("Editar…", lambda: self.editar.emit(ch))
            mn.addAction("Excluir", lambda: self.excluir.emit(ch))
        if ch[0] == "padrao":
            mn.addSeparator()
            mn.addAction("Excluir padrão (e suas cargas)", lambda: self.excluir.emit(ch))
        if ch[0] in ("grupo_combos", "combo"):
            mn.addAction("Nova combinação…", lambda: self.acao.emit("nova_combo", None))
        if ch[0] == "combo":
            mn.addAction("Editar combinação…", lambda: self.acao.emit("nova_combo", ch[1]))
            mn.addSeparator()
            mn.addAction("Excluir combinação", lambda: self.excluir.emit(ch))
        return mn
