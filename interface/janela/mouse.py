"""Mouse e teclado na vista: cliques, arraste de rótulos, seleção e passo a passo."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QTableWidgetItem
from nucleo.projeto import ANALISES
from interface.janela.detalhes_verif import tem_detalhes
from interface.janela.rodada_barra import rodada_da_barra
from interface.janela.soltar_estilo import ouvir_soltar


COLUNAS_ESTACAO = ["Estação (mm)", "P (kN)", "V2 (kN)", "V3 (kN)", "T (kN·m)", "M2 (kN·m)", "M3 (kN·m)"]


class MouseMixin:
    """Mouse e teclado na vista: cliques, arraste de rótulos, seleção e passo a passo. (parte de Janela)."""

    def ponto_da_tela(self, x, y, tol_px=12.0):
        """Clique (pixels da vista, origem embaixo à esquerda) → (nó existente, xyz) ou (None, ponto no plano)."""
        ren = self.vista.renderer
        m = self.proj.sap
        melhor, dmin = None, tol_px
        for j, p in m.juntas.items():
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            dx, dy, _ = ren.GetDisplayPoint()
            d = float(np.hypot(dx - x, dy - y))
            if d < dmin:
                melhor, dmin = j, d
        if melhor is not None:
            return melhor, m.juntas[melhor]
        raio = []
        for z in (0.0, 1.0):
            ren.SetDisplayPoint(x, y, z)
            ren.DisplayToWorld()
            w = ren.GetWorldPoint()
            raio.append(np.array(w[:3]) / w[3])
        a, b = raio
        zp = self.sp_plano.value()
        if abs(b[2] - a[2]) < 1e-9:                         # olhando paralelo ao plano: não dá para achar o ponto
            return None, None
        s = (zp - a[2]) / (b[2] - a[2])
        p = a + s * (b - a)
        g = self.sp_grade.value()
        p[:2] = np.round(p[:2] / g) * g
        p[2] = zp
        return None, p

    def clique_desenho(self, x, y):
        """Um clique no modo desenho: o 1º marca o início; cada clique seguinte cria uma barra até o ponto clicado."""
        from nucleo.modelador import adicionar_barra, adicionar_no, catalogo, secao_catalogo
        j, p = self.ponto_da_tela(x, y)
        if p is None:
            return None
        m = self.proj.sap
        if j is None:
            j = adicionar_no(m, *p)
        nova = None
        if self._ponto_ini is not None and self._ponto_ini != j:
            sec = self.editor.cb_secao_nova.currentText().strip()
            if sec not in m.secoes:
                if sec not in catalogo():
                    QMessageBox.warning(self, "Perfil", f"Escolha um perfil válido na aba Barras ({sec}).")
                    return None
                m.secoes[sec] = secao_catalogo(sec, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
            nova = adicionar_barra(m, self._ponto_ini, j, sec)
            self.log(f"Barra {nova}: nós {self._ponto_ini} > {j} ({sec})")
        self._ponto_ini = j
        self.editor.recarregar()
        self._modelo_mudou()
        return nova

    def _clique_tela(self, obj, ev):
        if self.proj and self.clique_titulo(obj):               # título da vista: duplo clique edita (16/dez)
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and not self._selecionando() and self._arrastaveis():
            k = self._rotulo_sob(*obj.GetEventPosition())
            if k is not None:                                    # pegou um valor: arrasta (não gira nem seleciona)
                self._arrasto_rot = k
                if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                    obj.GetCommand(self._tag_clique).SetAbortFlag(1)
                return
        if self.proj and self.hud.clicar(*obj.GetEventPosition()):
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and self.canto.modo is not None and self.canto.clicar(*obj.GetEventPosition()):
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and self.esb.criando_plano:                 # PropertyManager Plano: o clique é referência
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            self.esb.clique_plano_pm(*obj.GetEventPosition())
            return
        if self.proj and (self.esb.ativo or self.esb.membro or self.esb.escolhendo):
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)   # no esboço o botão esquerdo não gira a vista
            x, y = obj.GetEventPosition()
            if getattr(obj, "GetRepeatCount", lambda: 0)() and self.esb.duplo_clique(x, y):
                return
            self.esb.clique(x, y)
            return
        if self.proj and self.esb.ferr_solda:                    # ferramentas de soldagem: o clique escolhe
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            self.esb.clique_solda(*obj.GetEventPosition())
            return
        if self.proj and self.esb.escolhendo_canto:              # Tratamento de canto: o clique na bolinha abre o popup
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            self.esb.clique_canto(*obj.GetEventPosition())
            return
        if self.proj and self.esb.chapa_pm:                      # Chapa / Área: barra ou região clicada entra/sai
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            self.esb.clique_chapa(*obj.GetEventPosition())
            return
        if self.proj and getattr(self, "abrac_edit", False) and \
                self.clique_abrac_edit(*obj.GetEventPosition()):       # Verificar abraçadeiras: remove / adiciona
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and getattr(self, "abrac_modo", None) == "ponto" and \
                self.clique_abracadeira(*obj.GetEventPosition()):      # abraçadeiras: o clique escolhe a conexão
            if self._tag_clique is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            return
        if self.proj and self.ic_ativo():                          # Içamento: clique no nó põe/tira o olhal (18/dez)
            self.ic_apertou(*obj.GetEventPosition())
            ouvir_soltar(self, obj, self.ic_soltou)                # o estilo pega o foco: soltar vem por ele (22/dez)
            return
        if self.proj and self.cc_ativo():                          # painel de cargas: clique/Ctrl + arrastar (17/dez)
            if self.cc_apertou(*obj.GetEventPosition(), bool(obj.GetControlKey())) and self._tag_clique is not None:
                obj.GetCommand(self._tag_clique).SetAbortFlag(1)
            else:
                ouvir_soltar(self, obj, self.cc_soltou)
            return
        if self.pm_ativo and self.proj:
            x, y = obj.GetEventPosition()
            self.pm.alternar(self.entidade_pm(x, y))
            return
        if self.desenhando and self.proj:
            x, y = obj.GetEventPosition()
            self.clique_desenho(x, y)

    def _selecionando(self) -> bool:
        """Painel que escolhe nós/barras na vista aberto: o clique seleciona, não arrasta rótulo de valor."""
        return bool(self.pm_ativo or self.cc_ativo() or self.ic_ativo())

    def _soltou(self, obj, ev):
        if self.proj and self.ic_ativo():
            self.ic_soltou(*obj.GetEventPosition())
        if self.proj and self.cc_ativo():
            self.cc_soltou(*obj.GetEventPosition())
        if getattr(self, "_arrasto_rot", None) is not None:
            k, self._arrasto_rot = self._arrasto_rot, None
            self.arrastar_rotulo(k, *obj.GetEventPosition(), soltar=True)
            obj.GetCommand(self._tag_soltar).SetAbortFlag(1)
            return
        if self.proj and self.esb.ativo and self.esb.arrasto is not None:
            obj.GetCommand(self._tag_soltar).SetAbortFlag(1)
            self.esb.soltar(*obj.GetEventPosition())

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.KeyPress and getattr(self, "esb", None) is not None and \
                (self.esb.ativo or self.esb.membro or self.pm_ativo or self.cc_ativo() or self.ic_ativo() or
                 self.esb.escolhendo or
                 self.esb.chapa_pm or
                 self.esb.canto_pm or self.esb.escolhendo_canto or self.esb.ferr_solda) and \
                ev.key() in (Qt.Key_Escape, Qt.Key_Delete, Qt.Key_Return, Qt.Key_Enter):
            self.keyPressEvent(ev)                      # a vista 3D (VTK) engolia essas teclas
            return True
        if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape and getattr(self, "abrac_edit", False):
            self.keyPressEvent(ev)                      # Esc sai do Verificar abraçadeiras
            return True
        if ev.type() in (QEvent.KeyPress, QEvent.ShortcutOverride) and ev.key() == Qt.Key_Tab and                 getattr(self, "esb", None) is not None and self.esb.ativo and self.esb.modo3d:
            if ev.type() == QEvent.KeyPress:            # Tab do esboço 3D (o Qt usaria para trocar o foco)
                self.esb.tab_3d()
            ev.accept()
            return True
        if obj is self.vista.interactor and getattr(self, "nav", None) is not None and self.proj and \
                self.nav.filtro(obj, ev):
            return True
        return super().eventFilter(obj, ev)

    def _mouse_moveu(self, obj, ev):
        if getattr(self, "_arrasto_rot", None) is not None:
            import time
            agora = time.monotonic()
            if agora - getattr(self, "_t_arrasto", 0) > 0.06:      # ~15 quadros/s enquanto arrasta
                self._t_arrasto = agora
                self.arrastar_rotulo(self._arrasto_rot, *obj.GetEventPosition())
            return
        if self.proj and getattr(self, "_marcas_abrac", None):
            try:
                self.passar_abracadeira(*obj.GetEventPosition())     # dica com o detalhe do pior caso (16/dez)
            except Exception:  # noqa: BLE001 — dica é só visual
                pass
        if self.proj:
            try:
                if self.hud.passar(*obj.GetEventPosition()):
                    return
            except Exception:  # noqa: BLE001 — realce é só visual
                pass
        if self.proj and self.canto.modo is not None:
            try:
                if self.canto.passar(*obj.GetEventPosition()):
                    return
            except Exception:  # noqa: BLE001 — realce é só visual
                pass
        if self.proj and self.cc_ativo():
            self.cc_moveu(*obj.GetEventPosition())
        if self.proj and self.pm_ativo and self.pm.modo == "link":   # realça o nó sob o cursor (fixação: carga_clique)
            try:
                e = self.entidade_pm(*obj.GetEventPosition())
            except Exception:  # noqa: BLE001 — realce é só visual
                e = None
            if e != self._pm_sob:
                self._pm_sob = e
                self.desenhar()
            return
        if self.proj and (self.esb.criando_plano or self.esb.ativo or self.esb.escolhendo):
            try:                                     # Plano aberto: pré-realce do nó/ponto/linha (23/dez)
                (self.esb.passar_plano_pm if self.esb.criando_plano else self.esb.mover)(*obj.GetEventPosition())
            except Exception:  # noqa: BLE001 — prévia é só visual
                pass

    def _fim_sequencia(self, obj=None, ev=None):
        if self.esb.ativo and self.esb.ini is not None:
            if self._tag_direito is not None and hasattr(obj, "GetCommand"):
                obj.GetCommand(self._tag_direito).SetAbortFlag(1)
            self.esb.fim_cadeia()
            return
        if self.desenhando:
            self._ponto_ini = None
            self.log("Sequência de barras terminada (clique para começar outra; D sai do modo).")

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape and self._abrac_visivel():              # Verificar abraçadeiras
            if getattr(self, "_abrac_pend", None) is not None:
                self._abrac_pend = None                    # 1º Esc desfaz a escolha do 1º tubo
                return self.desenhar()
            return self.verificar_abracadeiras(False)
        if self.esb.ferr_solda and ev.key() == Qt.Key_Delete:      # andaime/treliça aberto: tira os tubos marcados
            self.esb.apagar_tubos_marcados()
            return
        if self.esb.ferr_solda and ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            esc = ev.key() == Qt.Key_Escape or self.esb.ferr_solda == "aparar"
            self.esb.cancelar_pm("solda") if esc else self.esb.aplicar_solda()
            return
        if (self.esb.canto_pm or self.esb.escolhendo_canto) and ev.key() in (Qt.Key_Escape, Qt.Key_Return,
                                                                               Qt.Key_Enter):
            self.esb.fechar_canto() if ev.key() == Qt.Key_Escape or not self.esb.canto_pm else self.esb.aplicar_canto()
            return
        if self.esb.chapa_pm and ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.esb.cancelar_pm("chapa") if ev.key() == Qt.Key_Escape else self.esb.aplicar_chapa()
            return
        if self.esb.criando_plano and ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.esb.cancelar_pm("plano") if ev.key() == Qt.Key_Escape else self.esb.aplicar_plano_pm()
            return
        dest = getattr(self, "destaque", None)
        if ev.key() == Qt.Key_Delete and not self.esb.ativo and isinstance(dest, tuple) and dest[:1] == ("plano",):
            self.esb.excluir_plano(dest[1])                   # Del com o plano marcado na árvore
            return
        if not self.esb.ativo and not self.esb.membro and isinstance(dest, tuple) and dest[:1] == ("barra",) and \
                ev.key() in (Qt.Key_Delete, Qt.Key_Escape):        # um perfil só, clicado na vista
            if ev.key() == Qt.Key_Delete:
                return self.excluir_barras_vista([dest[1]])
            self.destaque = self.barra_sel = None
            self.arvore.marcar_barra(None)
            return self.desenhar()
        if not self.esb.ativo and not self.esb.membro and isinstance(dest, tuple) and dest[:1] in (("membro",), ("membros",)):
            if ev.key() == Qt.Key_Delete:                       # Del: exclui o perfil marcado (árvore ou vista)
                return self._arvore_excluir(dest)
            if ev.key() == Qt.Key_Escape:                       # Esc: tira a marcação
                self.destaque = self.barra_sel = None
                self.arvore.marcar_barra(None)
                return self.desenhar()
        if self.esb.escolhendo and ev.key() == Qt.Key_Escape:
            self.esb.cancelar_escolha()
            return
        if self.esb.membro:
            if ev.key() == Qt.Key_Escape:
                self.esb.cancelar_pm("membro")
                return
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.esb.aplicar_membro()
                return
        if self.esb.ativo:
            if ev.key() == Qt.Key_Escape:
                if self.esb.arrasto is not None:
                    self.esb.arrasto = None
                elif self.esb.sair_convertendo():           # Converter: sai do modo de escolha / limpa a seleção
                    pass
                elif self.esb.ferramenta == "cota":        # Cota inteligente fica ativa até o Esc (SOLIDWORKS)
                    self.esb.usar("selecionar")
                elif self.esb.ini is not None or self.esb.pts or self.esb._cota_pend:
                    self.esb.fim_cadeia()
                elif self.esb.sel or self.esb.sel_ext:
                    self.esb.limpar_selecao()          # Esc tira a seleção (como no SOLIDWORKS)
                elif self.esb.ferramenta != "selecionar":
                    self.esb.usar("selecionar")
                return
            if ev.key() == Qt.Key_Delete:
                self.esb.apagar_selecionadas()
                return
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.esb.inserir_digitado()
                return
        if ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter) and self.ic_ativo():   # Içamento (18/dez)
            return self.ic_fechar() if ev.key() == Qt.Key_Escape else self.ic_confirmar(
                gerar=not ev.modifiers() & Qt.ControlModifier)
        if ev.key() == Qt.Key_Escape and self.cc_ativo():
            self.cc_fechar()
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.cc_ativo():
            self.cc_aplicar(continuar=bool(ev.modifiers() & Qt.ControlModifier))   # Ctrl+Enter = Recarregar
            return
        if ev.key() == Qt.Key_Escape and self.pm_ativo:
            self.fechar_pm()
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.pm_ativo:
            ctrl = bool(ev.modifiers() & Qt.ControlModifier) and not self.pm.bt_aplicar.isHidden()
            self._pm_ok(continuar=ctrl)                         # Ctrl+Enter = ⟳ aplicar e continuar
            return
        if ev.key() == Qt.Key_Escape and self.desenhando:
            self._fim_sequencia()
            return
        super().keyPressEvent(ev)

    def _clicou(self, cel):
        if self.desenhando or self.pm_ativo or self.esb.ativo or self.esb.membro or self.esb.escolhendo or \
                self.esb.criando_plano:
            return
        if cel is None or "barra" not in cel.cell_data or not cel.n_cells:
            return
        self.selecionar(int(cel.cell_data["barra"][0]))

    def selecionar(self, frame: int):
        if not self.proj or frame not in self.proj.sap.barras:
            return
        self.barra_sel = frame
        self.editor.selecionar_barra(frame)
        if hasattr(self, "arvore") and not self.esb.ativo:     # o membro dela aparece na árvore, mas só ESTA barra
            self.arvore.marcar_barra(frame)                   # fica marcada na vista (Del tira só ela, 16/dez)
            self.destaque = ("barra", frame)
        if hasattr(self, "res_painel"):
            self.res_painel.selecionar_barra(frame)
        b = self.proj.sap.barras[frame]
        from nucleo.unidades import coluna
        g = self.grafico
        uL = g.unidade("comprimento")
        L = float(g.converter(np.linalg.norm(self.proj.sap.juntas[b["j"]] - self.proj.sap.juntas[b["i"]]), "comprimento"))
        txt = f"<b>Barra {frame}</b> — {b['secao']}, L = {L:.6g} {uL}".replace(".", ",") + f", nós {b['i']}→{b['j']}"
        if b.get("rel_i") or b.get("rel_j"):                # liberações e molas, na unidade escolhida
            from nucleo.molas_unidades import texto_barra
            txt += "<br>Liberações: " + texto_barra(b, g, lambda x: f"{x:.4g}".replace(".", ","))
        if frame in self.aisc:
            r = self.aisc[frame]
            cor = "#c62828" if r["razao"] > 1 else "#2e7d32"
            txt += (f"<br>{r.get('norma', 'AISC 360-16')} ({r['metodo']}): <b style='color:{cor}'>razão {r['razao']:.3f}</b> — "
                    f"{r['eq']}, {r['combo']}, x = "
                    + f"{float(g.converter(r['estacao'], 'comprimento')):.6g} {uL}".replace(".", ","))
        rod, passo = rodada_da_barra(self, frame)              # sem a combinação de cima: a que governa (23/dez)
        self.tb_est.setRowCount(0)
        if rod is not None:
            txt += f"<br>Esforços: {rod.combo} — {ANALISES[rod.analise]}"
            lin = self.proj.esforcos_barra(rod, frame, passo)
            self.tb_est.setRowCount(len(lin))
            cols = [coluna(c, g) for c in COLUNAS_ESTACAO]
            self.tb_est.setHorizontalHeaderLabels([c for c, _ in cols])
            for i, r in enumerate(lin):
                for j, k in enumerate(("Station", "P", "V2", "V3", "T", "M2", "M3")):
                    self.tb_est.setItem(i, j, QTableWidgetItem(f"{r[k] * cols[j][1]:.6g}".replace(".", ",")))
            from interface.tabela_colunas import ajustar
            ajustar(self.tb_est)
        self.lb_barra.setText(txt)
        self.bt_passo.setEnabled(frame in self.aisc)
        self.bt_detalhes.setEnabled(tem_detalhes(self, frame))
        self.desenhar()

    def passo_a_passo(self, frame: int | None = None):
        """Passo a passo da verificação da barra (a selecionada): ficha do SAP2000, flambagem e interação."""
        f = self.barra_sel if frame is None else frame
        if not self.proj or f not in getattr(self, "aisc", {}):
            QMessageBox.information(self, "Passo a passo", "Verifique pela norma primeiro (F6, aba 7 Resultados).")
            return None
        from interface.referencia_ui import JanelaBarra
        if getattr(self, "janela_barra", None) is None:
            self.janela_barra = JanelaBarra(self)
        self.janela_barra.mostrar(self.proj, f, self.aisc[f])
        self.janela_barra.show()
        self.janela_barra.raise_()
        return self.janela_barra
