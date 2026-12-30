"""PropertyManager de cargas, vento, combinações e ações da árvore do estudo."""
from __future__ import annotations
import json
from PySide6.QtWidgets import QDialog, QMessageBox
from interface.estudo import excluir as excluir_item


class CargasMixin:
    """PropertyManager de cargas, vento, combinações e ações da árvore do estudo. (parte de Janela)."""

    # ---- estudo (estilo SOLIDWORKS Simulation) --------------------------------------------------------------
    def abrir_pm(self, modo: str, padrao: str | None = None, editando=None):
        """PropertyManager de link, área, vento e material (força, distribuída e fixação: abrir_carga_clique)."""
        if not self.proj:
            self.novo()
        if self.desenhando:
            self.alternar_desenho(False)
        if self.esb.ativo:
            self.esb.sair(True)
        if self.esb.membro:
            self.esb.fechar_membro(redesenhar=False)
        self.cc_fechar(redesenhar=False)                   # painel de cargas aberto: fecha
        self.voltar_ao_modelo()
        m = self.proj.sap
        if modo == "area" and padrao is None and not editando:
            atual = self.cb_combo.currentText()
            padrao = atual if atual in m.padroes else next(iter(m.padroes), "DEAD")
        self.pm.abrir(modo, m, padrao, editando)
        self.pilha.setCurrentIndex(1)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        self.pm_ativo = True
        if modo == "area":
            self._pm_padrao(self.pm.cb_padrao.currentText())
        self.desenhar()

    def abrir_vento(self, preencher=None, escolhidas: list[int] | None = None):
        """Vento NBR 6123 (aba 3): escolhe velocidade, fatores, direção, plano e perfis; cria o padrão
        VENTO_NBR6123_<direção> com as forças de arrasto nas barras. preencher(diálogo) → bool: testes (sem exec)."""
        from interface.vento_ui import DialogoVento
        if not self.proj:
            self.novo()
        m = self.proj.sap
        if not m.barras:
            QMessageBox.information(self, "Vento", "Desenhe as barras antes de aplicar o vento.")
            return None
        d = DialogoVento(self, m, self._dados_vento(), escolhidas)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        if d.pedir_selecao:                              # escolher as barras na vista; ✓ volta ao diálogo
            self.cfg.setValue("vento/param", json.dumps(d.dados(), ensure_ascii=False))
            self.abrir_pm("vento")
            self.pm.definir_selecao(list(d.escolhidas))
            return None
        self.marco()
        res = d.aplicar()
        self.cfg.setValue("vento/param", json.dumps(d.dados(), ensure_ascii=False))
        p = d.padrao()
        tot = sum(sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) for c in m.padroes[p].barras) / 1e3
        self.log(f"{p}: vento em {len(res)} barra(s) — q no topo {max((r.q for r in res), default=0):.0f} N/m², "
                 f"resultante {tot:.2f} kN ({d.descricao()})")
        self.editor.recarregar()
        self._modelo_mudou()
        self.cb_combo.setCurrentText(p)
        self.cb_vista.setCurrentText("Cargas")
        self.desenhar()
        return res

    def _dados_vento(self) -> dict:
        try:
            return json.loads(self.cfg.value("vento/param", "") or "{}")
        except (TypeError, ValueError):
            return {}

    def _pm_padrao(self, p):
        """Padrão escolhido no PropertyManager → a vista mostra as cargas que já existem nele."""
        if self.pm_ativo and self.proj and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")

    def fechar_pm(self, redesenhar=True):
        self.pm_ativo = False
        self._pm_sob = None
        if hasattr(self, "pilha"):
            self.pilha.setCurrentIndex(0)
        if redesenhar:
            self.desenhar()

    def _pm_ok(self, continuar: bool = False):
        """✓ aplica e fecha; continuar (⟳) aplica e deixa o painel aberto, sem seleção, para a próxima carga."""
        if self.pm.modo == "vento":                       # barras do vento escolhidas: volta ao diálogo do vento
            sel = [e for e in self.pm.sel if not isinstance(e, tuple)]
            self.fechar_pm(redesenhar=False)
            self.abrir_vento(escolhidas=sel)
            return True
        self.marco()                                      # Ctrl+Z / ↶ desfaz a carga, o apoio, a área…
        try:
            msg = self.pm.aplicar()
        except ValueError as e:
            if self.esb.historico:
                self.esb.historico.pop()
            self._atualizar_desfazer()
            QMessageBox.warning(self, self.pm.lb_titulo.text(), str(e))
            return False
        self.log(msg)
        self.destaque = None
        if continuar:
            self.pm.editando = None
            self.pm.lb_titulo.setText(self.pm.TITULOS[self.pm.modo])
            self.pm.definir_selecao([])
        else:
            self.fechar_pm(redesenhar=False)
        self.editor.recarregar()
        self._modelo_mudou()
        return True

    def _arvore_escolheu(self, ch):
        if not ch or not self.proj:
            return
        if self.esb.criando_plano:                         # PropertyManager Plano: plano/linha da árvore é referência
            if ch[0] == "plano" and ch[1] != "Esboço 3D":
                self.esb.referencia_plano_pm({"tipo": "plano", "nome": ch[1]})
            elif ch[0] == "linha" and len(ch) >= 3:
                self.esb.referencia_plano_pm({"tipo": "linha", "id": ch[2]})
            return
        if self.esb.escolhendo:                            # escolhendo o plano do esboço: clique no plano da árvore
            from nucleo.esboco_modelo import esbocos as ES
            if ch[0] in ("esboco", "linha", "arco") and ch[1] in ES.nomes(self.proj.sap.esboco or {}):
                f = self.esb.escolhendo
                self.esb.editar_esboco(ch[1], f)           # clicou num esboço que já existe: edita ele
            elif ch[0] in ("plano", "linha", "arco"):
                self.esb.escolher_plano(ch[1])
            return
        varios = self.arvore.membros_marcados() if ch[0] == "membro" else []
        self.destaque = ch if len(varios) < 2 else ("membros", tuple(varios))   # Shift/Ctrl: todos realçados
        tipo = ch[0]
        if tipo in ("padrao", "grupo_nodal", "grupo_dist", "peso_proprio", "nodal", "dist", "grupo_area",
                    "carga_area", "grupo_carga", "grupos_padrao", "pontual"):
            # carga de área: vista Cargas com as setas dela (23/dez); grupo de carga: o padrão dele
            self.cb_combo.setCurrentText(ch[1])
            self.cb_vista.setCurrentText("Cargas")
        elif tipo == "resultado":
            self.mostrar_resultado(ch[1])
            self.abrir_propriedades(ch[1])
            return
        elif tipo == "combo":
            self.cb_combo.setCurrentText(ch[1])
            self.cb_vista.setCurrentText("Cargas")
        elif tipo == "grupo_cargas":
            self.cb_vista.setCurrentText("Cargas (todas)")
        self.desenhar()

    def nova_combinacao(self, editando: str | None = None, preencher=None):
        """Nova combinação (ou editar a existente): diálogo com os padrões, o fator de cada um, o tipo e se entra na
        verificação. preencher(diálogo) → True/False: testes (sem exec)."""
        from interface.combinacao_ui import DialogoCombinacao
        if not self.proj:
            self.novo()
        m = self.proj.sap
        if editando is not None and editando not in m.combos:
            editando = None                                # escolhido é um padrão: cria nova
        if not m.padroes:
            QMessageBox.information(self, "Combinação", "Crie antes os padrões de carga (Cargas externas).")
            return None
        from nucleo.copia_rapida import copia
        antes = copia(vars(m))                             # r49: o OK do diálogo grava; o desfazer volta a este
        d = DialogoCombinacao(self, m, editando)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok or d.nome is None:
            return None
        self.marco_com(antes)
        self.log(f"Combinação {d.nome} = {self._formula(d.nome)}" + (" (editada)" if editando else ""))
        self.editor.recarregar()
        self._modelo_mudou()
        self.cb_combo.setCurrentText(d.nome)
        self.desenhar()
        return d.nome

    def gerar_combinacoes_norma(self) -> list[str]:
        """Combinações da norma do modelo (como o botão da aba Norma) e já escolhe a 1ª na caixa."""
        if not self.proj:
            return []
        if not self.proj.sap.padroes:
            QMessageBox.information(self, "Combinações", "Crie antes os padrões de carga (Cargas externas).")
            return []
        nomes = self.editor._gerar_combos()
        if nomes:
            self._lista_combos()
            self.cb_combo.setCurrentText(nomes[0])
            self.log(f"{len(nomes)} combinação(ões) da norma criadas: {', '.join(nomes[:8])}" +
                     ("…" if len(nomes) > 8 else ""))
            self.desenhar()
        return nomes

    def sugestao_combinacoes(self, preencher=None) -> list[str]:
        """Sugestão: mostra as combinações que a norma geraria com os padrões do modelo e cria as marcadas.
        preencher(diálogo) → True/False: testes (sem exec)."""
        from interface.sugestao_combos_ui import DialogoSugestao
        if not self.proj:
            return []
        if not self.proj.sap.padroes:
            QMessageBox.information(self, "Combinações", "Crie antes os padrões de carga (Cargas externas).")
            return []
        d = DialogoSugestao(self, self.proj.sap)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return []
        self.marco()                                       # r49: entra no desfazer
        nomes = d.criar(self.proj)
        self.editor.recarregar()
        self._modelo_mudou()
        self._lista_combos()
        if nomes:
            self.cb_combo.setCurrentText(nomes[0])
        self.log(f"{len(nomes)} combinação(ões) sugerida(s) pela {d.norma()} criadas: {', '.join(nomes[:8])}" +
                 ("…" if len(nomes) > 8 else ""))
        self.desenhar()
        return nomes

    def _formula(self, nome):
        from nucleo.modelador import formula_combinacao
        return formula_combinacao(self.proj.sap.combos[nome]["casos"])

    def _arvore_editar(self, ch):
        """Duplo clique na árvore (como no FeatureManager): abre o comando que edita o item."""
        from interface.corrigir_erro import corrigir
        if corrigir(self, ch):                              # item com erro de referência: corrigir (22/dez)
            return
        from interface.estudo_pm import arvore_features as AF
        if AF.editar(self, ch):
            return
        from interface.estudo_pm import arvore_grupos_carga as AG   # grupo de carga / de fixação (23/dez)
        if AG.editar(self, ch):
            return
        if ch[0] in ("carga_area", "grupo_area", "area", "grupo_areas"):   # áreas e cargas de área: painel Áreas
            item = (("area", ch[1]) if ch[0] == "area" else ("carga_area", ch[1], ch[2]) if ch[0] == "carga_area"
                    else None)
            self.editor.editar("Áreas", item)
            return
        if ch[0] in ("combo", "grupo_combos"):
            self.nova_combinacao(ch[1] if ch[0] == "combo" else None)
            return
        if ch[0] in ("esboco", "plano", "linha", "arco"):
            from nucleo.esboco_modelo import esbocos as ES
            if ch[1] in ES.nomes(self.proj.sap.esboco or {}):
                self.esb.editar_esboco(ch[1])              # esboço que já existe: edita ele
            else:
                self.esb.entrar(plano=ch[1], ferramenta="selecionar")   # plano: esboço NOVO nele
            if ch[0] == "linha":
                k = next((i for i, ln in enumerate(self.esb.linhas) if ln["id"] == ch[2]), None)
                if k is not None:
                    self.esb.selecionar([k])
            elif ch[0] == "arco":
                self.esb.selecionar([], [f"A{ch[2]}"])
            return
        if ch[0] == "membro":
            self.esb.editar_membro(ch[1], ch[2], ch[3])
            return
        if ch[0] == "padrao":                              # duplo clique no padrão: painel de cargas nele (16/dez)
            self.abrir_carga_clique("no", ch[1])
            return
        if ch[0] == "grupo_nodal":                         # "Forças nos nós — N": tabela de todas
            from interface.janela.editar_cargas_nos import editar
            editar(self, ch[1])
            return
        if ch[0] == "chapa":
            self.esb.abrir_chapa(editar=ch[1])
            return
        if ch[0] == "acessorio":                           # Reforço/Tampa/Solda: PropertyManager com a prévia
            self.esb.editar_acessorio(ch[1])
            return
        if ch[0] == "trelica":                             # Treliça/Torre/Andaime/Contraventamento: PropertyManager
            from nucleo import trelica3d as T3
            from nucleo.esboco import esboco_do_modelo
            t = next((t for t in T3.lista(esboco_do_modelo(self.proj.sap)) if t["nome"] == ch[1]), None)
            if t is not None:
                self.esb._editar_feature(t)
            return
        if ch[0] in ("grupo_pecas", "secao"):
            self.esb.abrir_membro()
            return
        if ch[0] == "material":                            # painel Materiais à esquerda (22/dez)
            self.editor.editar("Materiais", ("material", ch[1]))
            return
        if ch[0] == "peso_proprio":
            self._arvore_acao("peso_proprio", ch[1])
            return
        from nucleo.carga_clique_editar import editavel
        if editavel(ch):                                   # força, distribuída, pontual, fixação: painel de cargas
            self.abrir_carga_clique(editando=ch)
            return
        self.abrir_pm(ch[0], editando=ch)

    def _arvore_excluir(self, ch):
        from interface.estudo_pm import arvore_grupos_carga as AG   # grupo de carga / de fixação (23/dez)
        if AG.excluir(self, ch):
            return
        if ch[0] == "linga":                              # linga (elemento próprio): interface/lingas_ui
            from interface.lingas_ui import excluir
            return excluir(self, ch)
        from interface.confirmar_exclusao import excluir_com_dependencias
        if excluir_com_dependencias(self, ch):            # com dependentes: "Confirmar exclusão" (como o SW)
            return
        from interface.pt import perguntar
        from interface.estudo_pm import arvore_features as AF
        if AF.excluir(self, ch):
            return
        if ch[0] == "plano":
            return self.esb.excluir_plano(ch[1])
        if ch[0] == "esboco":
            return self.esb.excluir_esboco(ch[1])
        if ch[0] in ("membro", "membros"):                 # Excluir perfil: barras saem, linhas ficam no esboço
            from nucleo.arvore_modelo import excluir_membro
            self.marco()
            chs = [ch] if ch[0] == "membro" else list(ch[1])
            rs = [excluir_membro(self.proj.sap, c[1:]) for c in chs]
            nb, nl = sum(len(r["barras"]) for r in rs), sum(r["linhas"] for r in rs)
            self.log(f"{'Perfil ' + ch[1] if len(chs) == 1 else f'{len(chs)} perfis'} excluído(s): {nb} barra(s); "
                     f"{nl} linha(s) ficam no esboço, sem perfil (Ctrl+Z desfaz).")
            self.destaque = self.barra_sel = None
            self.arvore.carregar(self.proj.sap)
            self.editor.recarregar()
            self._modelo_mudou()
            return
        if ch[0] == "acessorio":
            self.esb.excluir_acessorio(ch[1])
            self.arvore.carregar(self.proj.sap)
            self._modelo_mudou()
            return
        if ch[0] in ("chapa", "trelica"):
            from nucleo import trelica3d as T3
            from nucleo.chapas import remover
            self.marco()
            (remover if ch[0] == "chapa" else T3.apagar)(self.proj.sap, ch[1])
            self.log(f"{ch[1]} excluída." if ch[0] == "chapa" else f"{ch[1]} excluída (com as barras).")
            self.arvore.carregar(self.proj.sap)
            self.editor.recarregar()
            self._modelo_mudou()
            return
        if ch[0] == "padrao" and perguntar(self, "Excluir padrão", f"Excluir o padrão {ch[1]} e todas as "
                                                      "cargas dele?") != QMessageBox.Yes:
            return
        self.marco()
        self.log(excluir_item(self.proj.sap, ch))
        self.destaque = None
        self.editor.recarregar()
        self._modelo_mudou()
