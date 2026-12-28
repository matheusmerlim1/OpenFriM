"""Desenho da vista 3D: modelo, deformada, esforços, tensões, razão e modos. Os resultados (_desenhar) ficam em
interface/janela/desenho_resultado (rodada 54 de organização)."""
from __future__ import annotations
from nucleo import registro_erros as R
from nucleo.sem_gc import sem_gc_em
from interface.janela import olho_vista as OV
from interface.janela.desenho_resultado import DesenhoResultadoMixin


class DesenhoMixin(DesenhoResultadoMixin):
    """Desenho da vista 3D: modelo, deformada, esforços, tensões, razão e modos. (parte de Janela)."""

    @sem_gc_em                                            # coletor parado no desenho (nucleo.sem_gc)
    def desenhar(self, resetar_camera: bool = False, pl=None):
        """Desenha a vista (ou o plotter pl das figuras). Na vista da tela, um Render só no fim (r35: cada
        add_mesh/add_actor do pyvistaqt desenhava a janela — ~23 Render de ~9 ms num desenho do andaime com as
        abraçadeiras na plataforma nativa; a imagem final é a mesma)."""
        if not self.proj:
            return
        from interface.janela.versao_modelo import desenho
        desenho(self)                                     # fora de uma troca só de vista: a versão do modelo avança
        pl = pl if pl is not None else self.vista
        if pl is not self.vista or getattr(pl, "_suppress_rendering", True):
            return self._desenhar_vista(resetar_camera, pl)
        pl.suppress_rendering = True
        try:
            self._desenhar_vista(resetar_camera, pl)
        finally:
            pl.suppress_rendering = False
        pl.render()

    def _desenhar_vista(self, resetar_camera: bool, pl):
        cam = self.vista.camera_position
        if pl is self.vista:
            self._soltar_legenda()
            self._sinc_botoes_perfis()                    # botão perfis ↔ linhas de cima: o que está na tela
        pl.clear()
        if pl is self.vista:                              # rótulos arrastáveis: só os do desenho atual (22/dez: os do
            self._rotulos_vista = []                      # resultado anterior roubavam o clique na fixação/carga)
        self._limpar_camada_sobre(pl)
        rod = self.rodada()
        passo = getattr(self, "_passo_fig", None) if pl is not self.vista else None   # figura de outra combinação
        passo = (self.sl_passo.value() if passo is None else passo) if rod else -1
        self._txt_deformacao = ""
        lim = self.esb.limite_tempo() if getattr(self, "esb", None) is not None else None
        real = self.proj                                  # o Projeto e o modelo NUNCA são trocados (olho_vista)
        sap = real.sap
        if lim is not None:                               # editando esboço: só o que veio antes dele
            from nucleo.linha_tempo import ate
            sap, rod = ate(sap, lim), None
        if OV.olho_vale(self, pl):
            sap = self.modelo_visivel(sap)                # olho da árvore: o oculto não é desenhado/clicável
        self.proj = OV.vista_de(self, real, sap)          # só este desenho vê o modelo filtrado
        try:
            cab = self._desenhar(pl, self.cb_vista.currentText(), self.cb_combo.currentText(), rod, passo)
        except Exception as e:  # noqa: BLE001 — modelo incompleto durante a edição: mostra só o que der
            R.anotar("desenho da vista", self.cb_vista.currentText())
            cab = f"(vista indisponível: {e})"
            pts, elem, _, _ = self._geo_sap()
            if len(elem):
                pl.add_mesh(self._linhas(pts, elem), color="gray", line_width=3)
        finally:
            self.proj = real
        try:
            self.desenhar_abracadeiras(pl, bool(getattr(self, "abrac_res", None)) and rod is not None)   # EN 12811-1
            cab = self.desenhar_abrac_edit(pl, cab)       # modo Verificar abraçadeiras: bolinhas + contagem
            self._realces(pl)
        except Exception:  # noqa: BLE001 — realce é só visual
            R.anotar("realce da seleção")
        try:
            self.esb.desenhar(pl)
            self.esconder_ocultos(pl)                     # chapas, lajes e acessórios com o olho fechado
        except Exception as e:  # noqa: BLE001 — esboço é só visual
            R.anotar("desenho do esboço")
            self.log(f"(esboço não desenhado: {e})")
        limpa = pl is not self.vista and getattr(self, "_limpa_fig", False)   # imagem do PowerPoint: só o modelo
        figura = pl is not self.vista and getattr(self, "_tema_render", None) is not None   # figura do relatório:
        sem_hud = limpa or figura                         # sem ✓ ✗, barra de vista nem dica (21/dez)
        if getattr(self, "canto", None) is not None and not sem_hud:
            self.canto.desenhar(pl)                       # ✓ ✗ do SOLIDWORKS, na própria vista (sem caixa)
        if getattr(self, "hud", None) is not None and not sem_hud:
            self.hud.desenhar(pl)
        if self.esb.ativo or self.esb.escolhendo or self.esb.membro:
            cab = ""                                      # no esboço o SW não escreve nada no alto da vista
        cab = self.titulo_vista(cab, pl)                  # título editado pelo usuário (duplo clique, 16/dez)
        if pl is self.vista:
            self._cab_atual = cab
        else:
            self._cab_fig = cab                           # imagem gerada: o texto vai para o slide, à parte
        if pl is not self.vista and getattr(self, "_titulo_fig", None) is not None:  # imagem gerada: título do usuário
            cab = self._titulo_fig
        self._cabecalho(pl, cab)
        if not limpa:
            pl.add_axes(color=self._cores()["texto"])
        if not limpa:
            pl.add_text(self.nome_vista(), font_size=max(8, self._fonte() - 3), color=self._cores()["texto"],
                        position=(6, 4), name="nome_vista")      # como o "*Isometric" do SOLIDWORKS, embaixo à esquerda
        if resetar_camera or self._sem_camera:
            self.camera(self._camera, pl)
            self._sem_camera = False
        elif pl is self.vista or not getattr(self, "_camera_depois", False):   # r42: imagem_analise põe a câmera
            pl.camera_position = cam                                            # de cada ângulo logo depois
        if pl is self.vista and self.vista2 is not None:   # a 2ª vista acompanha (modelo, resultados, tema)
            try:
                self.vista2.desenhar()
            except Exception as e:  # noqa: BLE001 — a 2ª vista é só visual
                R.anotar("2ª vista")
                self.log(f"(2ª vista não desenhada: {e})")

    def dividir_tela(self, modo: str = "h") -> None:
        """Uma vista ou duas (interface.vista_dupla.dividir_tela)."""
        from interface.vista_dupla import dividir_tela
        dividir_tela(self, modo)
