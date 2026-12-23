"""Árvore do estudo (como a do SOLIDWORKS Simulation): fixações, links, cargas e combinações."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QMenu, QStyle, QTreeWidget, QTreeWidgetItem
from interface.estudo_pm import arvore_olho as OL
from interface.estudo_pm.arvore_adiada import ArvoreAdiadaMixin
from interface.estudo_pm.textos import cor_padrao, fmt, nome_apoio, texto_area, texto_dist, texto_link, dica_link, texto_nodal, texto_ponto, texto_resultante


# ---------------------------------------------------------------------------------------------------------------
class ArvoreEstudo(ArvoreAdiadaMixin, QTreeWidget):
    escolheu = Signal(object)          # chave do item clicado
    editar = Signal(object)            # duplo clique / menu Editar
    excluir = Signal(object)
    acao = Signal(str, object)         # ("fixacao" | "nodal" | "momento" | "dist" | "ponto" | "novo_padrao"…, chave)
    marcou = Signal()                  # padrões visíveis mudaram
    passou = Signal(object)            # chave do item sob o mouse (None ao sair) — realça o plano na vista
    renomear = Signal(object, str)     # (chave, nome novo): clique lento / F2 / menu Renomear (arvore_renomear)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        from PySide6.QtWidgets import QHeaderView
        self.header().setStretchLastSection(False)            # nome longo não vira "…": a coluna cresce e a
        self.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)   # árvore rola (16/dez)
        self.setSelectionMode(QTreeWidget.ExtendedSelection)   # Shift/Ctrl: vários perfis de uma vez (16/dez)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.itemClicked.connect(lambda it, c: OL.clicou(self, it, c) or self.escolheu.emit(it.data(0, Qt.UserRole)))
        self.itemDoubleClicked.connect(self._duplo)
        self.setMouseTracking(True)
        self.itemEntered.connect(self._entrou)
        self.itemChanged.connect(self._mudou)
        self.itemExpanded.connect(self._abriu)
        self._adiados = {}
        self._pad_oc = OL.PadroesOcultos(self)                 # padrões ocultos: no modelo (olho, 23/dez)
        OL.preparar(self)
        self._carregando = False
        self.m = None
        from interface.estudo_pm.arvore_renomear import Renomeador
        self.renomeador = Renomeador(self)

    @property
    def ocultos(self):
        return self._pad_oc

    @ocultos.setter
    def ocultos(self, nomes):
        self._pad_oc.trocar(nomes)

    def _entrou(self, it, _c=0):
        if not it.toolTip(0):                                  # dica = o nome inteiro
            it.setToolTip(0, it.text(0))
        self.passou.emit(it.data(0, Qt.UserRole))

    def keyPressEvent(self, ev):
        """Del no item marcado: exclui (plano criado, carga, fixação, link, padrão, combinação), como no SW. F2: nome."""
        if self.renomeador.tecla(ev):                          # F2: renomear (arvore_renomear)
            return
        it = self.currentItem()
        ch = it.data(0, Qt.UserRole) if it else None
        if ev.key() == Qt.Key_Delete:                          # um item, vários perfis ou vários itens marcados
            from interface.estudo_pm.arvore_dependencias import chave_del
            alvo = chave_del(self, ch)
            if alvo is not None:
                self.excluir.emit(alvo)
                return
        super().keyPressEvent(ev)

    def membros_marcados(self) -> list[tuple]:
        """Chaves dos Membros estruturais marcados (Shift/Ctrl + clique), na ordem da árvore."""
        sel = set(map(id, self.selectedItems()))
        return [it.data(0, Qt.UserRole) for it in self._todos()
                if id(it) in sel and (it.data(0, Qt.UserRole) or ("",))[0] == "membro"]

    def marcar_barra(self, f: int | None):
        """Clique numa barra/linha na vista: o Membro estrutural dela fica marcado aqui (sem reabrir nada). None tira."""
        if f is None or self.m is None or f not in self.m.barras:
            self.setCurrentItem(None)
            self.clearSelection()
            return None
        from nucleo.arvore_modelo import chave_membro
        ch = ("membro",) + chave_membro(self.m, f)
        it = next((i for i in self._todos() if i.data(0, Qt.UserRole) == ch), None)
        if it is not None:
            self.blockSignals(True)
            self.setCurrentItem(it)
            self.blockSignals(False)
            self.scrollToItem(it)
        return ch

    def leaveEvent(self, ev):
        self.passou.emit(None)
        super().leaveEvent(ev)

    def _item(self, pai, texto, chave, icone=None) -> QTreeWidgetItem:
        it = QTreeWidgetItem(pai, [texto])
        it.setData(0, Qt.UserRole, chave)
        if icone is not None:
            it.setIcon(0, self.style().standardIcon(icone))
        return it

    def resultados(self, titulo: str | None, grupos: list, atual: str = "") -> QTreeWidgetItem | None:
        """Pasta "Resultados" (como a do SOLIDWORKS Simulation): grupos = [(nome, [(texto, vista)])]; clique num item
        = mostrar aquele resultado. titulo None = sem análise (a pasta some)."""
        for k in range(self.topLevelItemCount()):
            if self.topLevelItem(k).data(0, Qt.UserRole) == ("grupo_resultados",):
                self.takeTopLevelItem(k)
                break
        if titulo is None:
            return None
        self._carregando = True
        from PySide6.QtGui import QFont
        from interface.icones import icone
        raiz = self._item(self, titulo, ("grupo_resultados",))
        raiz.setIcon(0, icone("res_tensao", 16))
        raiz.setToolTip(0, "Clique num resultado para mostrá-lo na vista (o mesmo que a aba 7 Resultados)")
        for nome, itens in grupos:
            pai = raiz
            if nome:
                pai = self._item(raiz, nome, ("grupo_res", nome))
            for texto, vista in itens:
                it = self._item(pai, texto, ("resultado", vista))
                if vista == atual:
                    f = QFont(it.font(0))
                    f.setBold(True)
                    it.setFont(0, f)
            pai.setExpanded(True)
        raiz.setExpanded(True)
        self._carregando = False
        return raiz

    def _filhos(self, pai, e, ents, chave):
        """Linhas e arcos de um plano/esboço (chave = nome do plano ou do esboço)."""
        from nucleo import arvore_modelo as A
        from interface.icones import icone
        for k in ents["linhas"][:300]:
            ln = e["linhas"][k]
            il = self._item(pai, A.texto_linha(ln), ("linha", chave, ln["id"]))
            il.setIcon(0, icone("linha_centro" if ln.get("centro") else "construcao" if ln.get("construcao")
                                else "linha", 14))
        for k in ents["arcos"]:
            o = e["arcos"][k]
            ia = self._item(pai, f"A{o['id']}  {'círculo' if o.get('circulo') else 'arco'}"
                                 f"{' — ' + o['perfil'] if o.get('perfil') else ''}", ("arco", chave, o["id"]))
            ia.setIcon(0, icone("circulo" if o.get("circulo") else "arco_3p", 14))
        if len(ents["linhas"]) > 300:
            self._item(pai, f"… mais {len(ents['linhas']) - 300} linha(s)", pai.data(0, Qt.UserRole))

    def carregar(self, m):
        self.m = m
        self._adiados = {}
        abertos = {it.data(0, Qt.UserRole) for it in self._todos() if it.isExpanded()}
        primeira = not self.topLevelItemCount()
        self._carregando = True
        self.clear()
        S = QStyle
        from nucleo import arvore_modelo as A
        from nucleo.esboco import ESBOCO_3D, esboco_do_modelo
        from interface.icones import icone
        from interface.estudo_pm import arvore_features as AF
        e = esboco_do_modelo(m)
        # FeatureManager do SOLIDWORKS: planos, depois a origem (clique = mostra as linhas; duplo = editar esboço);
        # esboço subdefinido com "(-)", superdefinido com "(+)"
        st = A.estado_seguro(m)
        for pl, ents in A.planos_com_esboco(m):
            n = sum(len(v) for v in ents.values())
            ip = self._item(self, A.prefixo_definicao(ents, st) + pl.nome +
                            (f"  — linhas soltas: {A.resumo(ents)}" if n else ""), ("plano", pl.nome))
            ip.setIcon(0, icone("plano", 16))
            ip.setToolTip(0, "Clique: mostra o plano. Duplo clique: esboço NOVO neste plano (como o SOLIDWORKS).")
            self._filhos(ip, e, ents, pl.nome)
        for nome, pl_nome, ents in A.esbocos(m):         # Esboço1, Esboço2… (vários no mesmo plano)
            ie = self._item(self, A.prefixo_definicao(ents, st) + f"{nome}  — {pl_nome} · {A.resumo(ents)}",
                            ("esboco", nome))
            ie.setIcon(0, icone("esboco", 16))
            ie.setToolTip(0, f"{nome} no {pl_nome}. Duplo clique: editar este esboço.")
            self._filhos(ie, e, ents, nome)
        for c in e.get("chapas", []):                   # Chapa1, Chapa2… (Ressalto extrudado)
            de = c["esboco"] or f"{len(c.get('barras') or [])} barra(s)"     # Chapa / Área de barras: sem esboço
            ic = self._item(self, f"{c['nome']}  — {c['espessura']:g} mm, {c['material']} · {de}", ("chapa", c["nome"]))
            ic.setIcon(0, icone("area", 16))
            ic.setToolTip(0, "Duplo clique: editar a chapa (espessura, direção, malha). Del: excluir.")
            AF.itens_chapa(self, ic, c)
        AF.itens(self, m, e)                            # Tratamento de canto, áreas soltas
        from nucleo import trelica3d as T3
        for t in T3.lista(e):                           # Treliça-1, Torre-1, Andaime-1… (features do pau de carga)
            it = self._item(self, f"{t['nome']}  — {len([f for f in t.get('barras', []) if f in m.barras])} barra(s)",
                            ("trelica", t["nome"]))
            it.setIcon(0, icone(AF.nome_icone(t["tipo"]), 16))
            it.setToolTip(0, "Duplo clique: editar (abre a configuração ao lado). Del: excluir com as barras.")
        for a in e.get("acessorios", []):               # Reforço1, Tampa1, Solda1 (Weldments)
            ia = self._item(self, f"{a['nome']}  — " + texto_acessorio(a), ("acessorio", a["nome"]))
            ia.setIcon(0, icone(a["tipo"], 16))
            ia.setToolTip(0, "Duplo clique ou botão direito › Editar: reabre com a prévia. Del: excluir.")
        it = self._item(self, "Origem", ("origem",))
        it.setIcon(0, icone("normal", 16))
        l3 = A.linhas_3d(m)
        if l3:
            i3 = self._item(self, f"{ESBOCO_3D} — {len(l3)} linha(s)", ("plano", ESBOCO_3D))
            i3.setIcon(0, icone("esboco", 16))
            i3.setToolTip(0, f"{ESBOCO_3D}: duplo clique ou botão direito › Editar esboço.")
            for k in l3[:300]:
                self._item(i3, A.texto_linha(e["linhas"][k]), ("linha", ESBOCO_3D, e["linhas"][k]["id"]))
        pecas = self._item(self, f"Membros estruturais — {len(m.barras)} barra(s)", ("grupo_pecas",))
        pecas.setIcon(0, icone("membro", 16))
        from interface.estudo_pm.arvore_membros import encher as encher_membros   # grupos como filhos (22/dez)
        encher_membros(self, pecas, m)
        mats = self._item(self, f"Materiais — {len(m.materiais)}", ("grupo_mat",), S.SP_DirIcon)
        for nm in m.materiais:
            self._item(mats, nm, ("material", nm))
        from interface.estudo_pm.arvore_concreto import encher as encher_concreto
        encher_concreto(self, m)                        # seções de concreto e lajes (22/dez)
        fix = self._item(self, f"Acessórios de fixação — {len(m.restricoes)}", ("grupo_fix",), S.SP_DirIcon)
        for j, r in sorted(m.restricoes.items()):
            if any(r):
                ch = getattr(m, "chumbadores", {}).get(j)              # chumbador em concreto (nucleo/chumbadores)
                cht = f" + chumbador {ch['linhas'] * ch['colunas']}×{ch['d']}" if ch else ""
                self._item(fix, f"{nome_apoio(r, getattr(m, 'atrito', {}).get(j))}{cht} — nó {j}", ("fixacao", j))
        if m.links:
            lks = self._item(self, f"Links — {len(m.links)}", ("grupo_links",))
            lks.setIcon(0, icone("link", 16))
            for k, lk in sorted(m.links.items()):
                lks_i = self._item(lks, texto_link(m, k), ("link", k))
                lks_i.setToolTip(0, dica_link(m, k))
        cargas = self._item(self, f"Cargas externas — {len(m.padroes)} padrão(ões)", ("grupo_cargas",), S.SP_DirIcon)
        for p, pad in m.padroes.items():
            npt = f", {len(pad.pontos)} pontual(is)" if pad.pontos else ""
            nar = f", {len(pad.areas)} de área" if getattr(pad, "areas", None) else ""
            from nucleo.memoria_calculo.calculos import resultantes_padrao   # não memoria_mc: puxa docx/pptx
            try:
                res = " — " + texto_resultante(resultantes_padrao(m, p))
            except Exception:  # noqa: BLE001 — só texto
                res = ""
            ip = self._item(cargas, f"{p}  ({len(pad.nos)} nodal(is), {len(pad.barras)} distribuída(s){npt}{nar})"
                            f"{res}", ("padrao", p))
            ip.setFlags(ip.flags() | Qt.ItemIsUserCheckable)
            ip.setCheckState(0, Qt.Unchecked if p in self.ocultos else Qt.Checked)
            from PySide6.QtGui import QColor, QIcon, QPixmap
            px = QPixmap(12, 12)
            px.fill(QColor(cor_padrao(m, p)))
            ip.setIcon(0, QIcon(px))
            if pad.peso_proprio:
                self._item(ip, f"Gravidade (peso próprio × {fmt(pad.peso_proprio)})", ("peso_proprio", p))
            if pad.nos:
                tot = np.sum([np.asarray(F[:3], float) for _, F in pad.nos], axis=0) / 1e3
                g = self._item(ip, f"Forças nos nós — {len(pad.nos)} ({texto_resultante(tot)})", ("grupo_nodal", p))
                self._adiar(g, len(pad.nos), lambda g, pad=pad, p=p: [
                    self._item(g, texto_nodal(j, F), ("nodal", p, k)) for k, (j, F) in enumerate(pad.nos)])
            if pad.barras:
                tot = sum((b_ - a_) * (qa_ + qb_) / 2 for c in pad.barras for a_, b_, qa_, qb_ in c.trechos) / 1e3
                g = self._item(ip, f"Distribuídas nas barras — {len(pad.barras)} (total {fmt(tot)} kN)",
                               ("grupo_dist", p))
                self._adiar(g, len(pad.barras), lambda g, pad=pad, p=p: [
                    self._item(g, texto_dist(m, c), ("dist", p, k)) for k, c in enumerate(pad.barras)])
            if pad.pontos:
                g = self._item(ip, f"Pontuais nas barras — {len(pad.pontos)}", ("grupo_pontual", p))
                self._adiar(g, len(pad.pontos), lambda g, pad=pad, p=p: [
                    self._item(g, texto_ponto(m, c), ("pontual", p, k)) for k, c in enumerate(pad.pontos)])
            if getattr(pad, "areas", None):
                g = self._item(ip, f"Cargas de área — {len(pad.areas)}", ("grupo_area", p))
                for k, c in enumerate(pad.areas):
                    self._item(g, texto_area(m, c), ("carga_area", p, k))
        comb = self._item(self, f"Combinações — {len(m.combos)}", ("grupo_combos",), S.SP_DirIcon)
        for c, d in m.combos.items():
            fat = " + ".join(f"{fmt(f)}·{p}" for p, f in d["casos"])
            self._item(comb, f"{c} = {fat}", ("combo", c))
        for it in self._todos():
            ch = it.data(0, Qt.UserRole)
            if ch in abertos or (primeira and ch[0] in ("grupo_pecas", "grupo_fix", "grupo_cargas", "grupo_combos")):
                it.setExpanded(True)
        from interface.estudo_pm.arvore_dependencias import marcar_erros
        marcar_erros(self, m)                                  # ícone "!" e dica "onde" nos itens com erro
        OL.pintar(self)                                        # olho de mostrar / ocultar
        self._carregando = False

    def _todos(self):
        pilha = [self.topLevelItem(k) for k in range(self.topLevelItemCount())]
        while pilha:
            it = pilha.pop()
            yield it
            pilha.extend(it.child(k) for k in range(it.childCount()))

    def item_de(self, chave):
        it = next((it for it in self._todos() if it.data(0, Qt.UserRole) == chave), None)
        if it is None and getattr(self, "_adiados", None):       # pode estar numa pasta ainda não aberta
            self.carregar_adiados()
            it = next((it for it in self._todos() if it.data(0, Qt.UserRole) == chave), None)
        return it

    def padroes_visiveis(self) -> list[str]:
        return [p for p in (self.m.padroes if self.m else []) if p not in self.ocultos]

    def _mudou(self, it, _col):
        if self._carregando:
            return
        ch = it.data(0, Qt.UserRole)
        if ch and ch[0] == "padrao":
            (self.ocultos.discard if it.checkState(0) == Qt.Checked else self.ocultos.add)(ch[1])
            self.marcou.emit()

    def _duplo(self, it, _c):
        from interface.estudo_pm.arvore_dependencias import abre_no_duplo
        ch = it.data(0, Qt.UserRole)
        if abre_no_duplo(self, ch):                            # item com erro de referência: abre a correção
            self.editar.emit(ch)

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
        if ch[0] == "chapa":
            mn.addAction("Editar chapa…", lambda: self.editar.emit(ch))
            mn.addAction("Excluir chapa (Del)", lambda: self.excluir.emit(ch))
        from interface.estudo_pm import arvore_features as AF, arvore_renomear as AR
        AR.menu(self, mn, ch)
        if AF.menu(self, mn, ch):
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


def texto_acessorio(a: dict) -> str:
    """Resumo do acessório na árvore."""
    if a["tipo"] == "reforco":
        return f"{a['d1']:g} × {a['d2']:g} × {a['espessura']:g} mm, nó {a['no']}"
    if a["tipo"] == "tampa":
        return f"{a['espessura']:g} mm, barra {a['barras'][0]}"
    return f"filete {a.get('perna', 0):g} mm, nó {a.get('no')}"
