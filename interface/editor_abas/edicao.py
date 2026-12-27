"""Edição do modelo pelo painel da ESQUERDA (22/dez, pedido do usuário: a coluna da direita — Nós, Barras, Seções,
Materiais, Cargas, Áreas, Combinações, Norma — é só de consulta; o que entra no modelo entra por um painel que
aparece à esquerda, como os PropertyManagers).

Um painel por aba (PainelFerramenta: ✓ aplica o item e fecha, Recarregar aplica e continua, ✗ fecha sem aplicar o
item). Em cima, o item escolhido — duplo clique numa linha da tabela da direita, botão Editar… ou, com o painel
aberto, a seleção na tabela — e os campos dele; embaixo, os comandos de incluir/remover que ficavam embaixo das
tabelas (agem na hora, como antes). Cargas nodais e distribuídas abrem o painel de cargas que já existia
(interface/janela/carga_clique.py, item da árvore ("nodal"/"dist", padrão, índice)). Campos e regras de cada item:
interface/editor_abas/edicao_itens.py e edicao_areas.py; a janela põe o painel na pilha da esquerda
(interface/janela/edicao_modelo.py)."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from interface.editor_abas.util import botao
from interface.tema import ajuda as ajuda_tema

ABAS_EDICAO = ("Nós", "Barras", "Seções", "Materiais", "Cargas", "Áreas", "Combinações", "Norma")
AVISO = "Só consulta — duplo clique numa linha (ou Editar…) abre a edição no painel da esquerda."


class EdicaoMixin:
    """Painéis de edição da esquerda (parte de EditorModelo)."""

    _edicao = None                      # [aba, item] aberto no painel (None = fechado)

    # ---- montagem ----------------------------------------------------------------------------------------------
    def _form(self, aba: str) -> QVBoxLayout:
        """Caixa dos comandos de incluir/remover da aba (vai para o painel da esquerda)."""
        formularios = self.__dict__.setdefault("forms", {})
        w = QWidget(self)                       # filho escondido (usar_extra mostra): sem pai ficava vivo depois da
        w.hide()                                # janela fechada (tempo r44)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        formularios[aba] = w
        return v

    def _consulta(self, v, aba: str, tabelas) -> None:
        """Rodapé da aba da direita (aviso + Editar…) e duplo clique / seleção das tabelas → painel da esquerda."""
        h = QHBoxLayout()
        lb = QLabel(AVISO)
        lb.setWordWrap(True)
        ajuda_tema(lb)
        h.addWidget(lb, 1)
        b = botao("Editar…", lambda: self.editar(aba, self.item_selecionado(aba)))
        b.setToolTip(f"Abre a edição de {aba} no painel da esquerda (com o item selecionado na tabela)")
        h.addWidget(b)
        v.addLayout(h)
        for t in tabelas:
            t.doubleClicked.connect(lambda ix, t=t: self._duplo_clique(aba, t, ix.row()))
            t.itemSelectionChanged.connect(lambda t=t: self._selecao_tabela(aba, t))
        self.__dict__.setdefault("_tabelas_aba", {}).setdefault(aba, []).extend(tabelas)

    def _painel(self, aba: str):
        ps = self.__dict__.setdefault("paineis", {})
        if aba not in ps:
            from interface.esboco.painel_ferramenta import PainelFerramenta
            from interface.esboco.paineis import acender_recarregar
            p = PainelFerramenta()
            p.grupo.setTitle("Propriedades do item")
            ajuda_tema(p.lb_ajuda)                # legível no tema claro e no escuro
            p.ok.connect(lambda: self.aplicar_edicao(True))
            p.recarregar.connect(lambda: self.aplicar_edicao(False))
            p.cancelar.connect(self.cancelar_edicao)
            p.mudou.connect(lambda p=p: acender_recarregar(p.bt_recarregar, True))
            from PySide6.QtWidgets import QComboBox
            from interface.esboco.paineis import estreitar
            for cb in self.forms[aba].findChildren(QComboBox):   # lista longa não alarga o painel (texto cortado)
                if cb.sizeAdjustPolicy() == QComboBox.AdjustToContentsOnFirstShow:
                    estreitar(cb)
            ps[aba] = p
        return ps[aba]

    # ---- item --------------------------------------------------------------------------------------------------
    def _item_das_linhas(self, aba: str, t, linhas: list[int]):
        """Chave do item das linhas da tabela t (None = nada)."""
        if not linhas:
            return None
        txt = lambda i: t.texto(i, 0)  # noqa: E731
        if aba == "Nós":
            return ("nos", [int(txt(i)) for i in linhas])
        if aba == "Barras":
            return ("barras", [int(txt(i)) for i in linhas])
        if aba == "Seções":
            return ("secao", txt(linhas[0]))
        if aba == "Materiais":
            return ("material", txt(linhas[0]))
        if aba == "Combinações":
            return ("combo", txt(linhas[0]))
        if aba == "Cargas":
            if t is self.t_pad:
                return ("padrao", txt(linhas[0]))
            chaves = self._cn_chaves if t is self.t_cn else self._cd_chaves
            return chaves[linhas[0]] if linhas[0] < len(chaves) else None
        if aba == "Áreas":
            a = self.aba_areas
            if t is a.t_sec:
                return ("secao_area", txt(linhas[0]))
            if t is a.t_areas:
                return ("area", int(txt(linhas[0])))
            nome, idx = a._cargas_idx[linhas[0]]
            return ("carga_area", nome, idx)
        return None

    def item_selecionado(self, aba: str):
        """Item da linha selecionada na tabela da aba (a 1ª tabela com seleção)."""
        for t in self.__dict__.get("_tabelas_aba", {}).get(aba, []):
            sel = t.linhas_selecionadas()
            if sel:
                return self._item_das_linhas(aba, t, sel)
        return None

    def _duplo_clique(self, aba: str, t, linha: int):
        sel = t.linhas_selecionadas()
        item = self._item_das_linhas(aba, t, sel if linha in sel else [linha])
        if item and item[0] in ("nodal", "dist"):
            return self._editar_carga(item)
        return self.editar(aba, item)

    def _selecao_tabela(self, aba: str, t):
        """Painel da aba aberto: a seleção na tabela da direita troca o item editado."""
        if not self._edicao or self._edicao[0] != aba or (self._janela_principal() is not None
                                                           and not self.paineis[aba].isVisible()):
            return
        item = self._item_das_linhas(aba, t, t.linhas_selecionadas())
        if item and item[0] not in ("nodal", "dist"):
            self._preencher_painel(aba, item)

    def _editar_carga(self, chave):
        """Carga nodal/distribuída: painel de cargas da janela já com ela (o mesmo do duplo clique na árvore)."""
        from nucleo.cargas_trechos import separar_trecho
        if chave[0] == "dist" and len(chave) > 3:                  # 2º trecho em diante: vira carga própria
            self._marco_desfazer()
            chave = separar_trecho(self.m, *chave[1:])
            self._editou(True)
        chave = tuple(chave[:3])
        jan = self._janela_principal()
        if jan is not None and hasattr(jan, "abrir_carga_clique"):
            return jan.abrir_carga_clique(editando=chave)
        return self.editar("Cargas", ("padrao", chave[1]))

    # ---- abrir / aplicar / fechar ---------------------------------------------------------------------------------
    def editar(self, aba: str, item=None):
        """Abre o painel de edição da aba à esquerda, com o item (None = só os comandos de incluir/remover)."""
        if self.m is None or aba not in ABAS_EDICAO:
            return None
        p = self._preencher_painel(aba, item)
        if aba == "Norma":
            import copy
            self._norma_antes = (copy.deepcopy(self.m.verificacao), copy.deepcopy(self.m.preferencias_aco))
            self._norma_combos = copy.deepcopy(self.m.combos)
        jan = self._janela_principal()
        if jan is not None and hasattr(jan, "abrir_edicao_modelo"):
            jan.abrir_edicao_modelo(self, aba)
        return p

    def _preencher_painel(self, aba: str, item):
        from interface.editor_abas import edicao_itens as EI
        from interface.esboco.paineis import acender_recarregar
        p = self._painel(aba)
        item = EI.existe(self.m, item)
        self._edicao = [aba, item]
        titulo, ajuda, campos, sel = EI.montar(self, aba, item)
        p.carregar(titulo, ajuda, campos, sel)
        p.usar_extra(self.forms[aba])
        EI.ajustar(self, item, p)
        self._valores_ini = p.valores()
        acender_recarregar(p.bt_recarregar, False)
        return p

    def edicao_alterada(self) -> bool:
        """Campos do item mudaram desde que o painel foi preenchido?"""
        return bool(self._edicao) and self.paineis[self._edicao[0]].valores() != self._valores_ini

    def aplicar_edicao(self, fechar: bool = True) -> bool:
        """✓ (fechar) / Recarregar: grava no modelo os campos do item que mudaram. Erro: avisa e o painel fica."""
        from interface.editor_abas import edicao_itens as EI
        if not self._edicao:
            return False
        aba, item = self._edicao
        v = self.paineis[aba].valores()
        mud = {k for k, x in v.items() if x != self._valores_ini.get(k)}
        if item is not None and mud:
            try:
                EI.validar(self, item, v, mud)
            except (ValueError, KeyError) as e:
                self._erro(e)
                return False
            self._marco_desfazer()
            EI.aplicar(self, item, v, mud)
            self._editou(True)
        if aba == "Norma":
            self._norma_desfazer()
        if fechar:
            self.fechar_edicao()
        else:
            self._preencher_painel(aba, item)
        return True

    def _norma_desfazer(self) -> None:
        """✓/Recarregar do painel Norma (os campos valem na hora): o estado de ANTES (norma, preferências do aço e
        combinações geradas) vira um ponto de desfazer — 25/dez: o ✓ da Norma não deixava voltar com Ctrl+Z."""
        import copy
        antes, combos = getattr(self, "_norma_antes", None), getattr(self, "_norma_combos", None)
        jan = self._janela_principal()
        esb = getattr(jan, "esb", None) if jan is not None else None
        if antes is None or combos is None or esb is None:
            return
        if (self.m.verificacao, self.m.preferencias_aco, self.m.combos) == (*antes, combos):
            return
        from nucleo.copia_rapida import copia
        estado = copia(vars(self.m))
        estado.update(verificacao=antes[0], preferencias_aco=antes[1], combos=combos)
        esb.historico.append(estado)
        del esb.historico[:-40]
        esb.refazer.clear()
        getattr(jan, "_atualizar_desfazer", lambda: None)()
        self._norma_antes = (copy.deepcopy(self.m.verificacao), copy.deepcopy(self.m.preferencias_aco))
        self._norma_combos = copy.deepcopy(self.m.combos)

    def cancelar_edicao(self):
        """✗: fecha sem aplicar o item. Norma: os campos (que valem na hora) voltam como estavam ao abrir."""
        if self._edicao and self._edicao[0] == "Norma" and getattr(self, "_norma_antes", None) is not None:
            ver, pref = self._norma_antes
            if (ver, pref) != (self.m.verificacao, self.m.preferencias_aco):
                self.m.verificacao, self.m.preferencias_aco = ver, pref
                self._carregar_norma()
                self._editou()
        self.fechar_edicao()

    def fechar_edicao(self):
        self._edicao = None
        self._norma_antes = None
        jan = self._janela_principal()
        if jan is not None and hasattr(jan, "fechar_edicao_modelo"):
            jan.fechar_edicao_modelo()

    def _atualizar_edicao(self):
        """Depois de recarregar as tabelas: painel aberto e sem alteração pendente → mostra o item como está agora
        (Ctrl+Z, edição pela vista…)."""
        if self._edicao and not self.edicao_alterada():
            self._preencher_painel(*self._edicao)
