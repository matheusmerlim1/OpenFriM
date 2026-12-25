"""Layout: maximizar a vista, esconder painéis, cabeçalho e procurar atualização."""
from __future__ import annotations
from PySide6.QtWidgets import QWidget
from nucleo.projeto import Projeto



def tamanho_tela(pl) -> tuple[int, int]:
    """(largura, altura) em pixels da vista. O renderer volta (0, 0) antes da 1ª pintura; aí vale a janela de render
    (o QtInteractor não tem .window_size — usar essa propriedade derrubava o desenho; achado pelo registro de erros)."""
    w, h = pl.renderer.GetSize()
    if h:
        return int(w), int(h)
    w, h = pl.ren_win.GetSize()
    return max(int(w), 1), max(int(h), 1)

RESERVA_CANTO = 120        # px à direita ocupados pelo ✓ ✗ (interface.esboco.canto: 2 × 34 + espaço + margem)


def quebrar_texto(texto: str, largura_px: int, tamanho: int) -> str:
    """Quebra em linhas que cabem em largura_px com a fonte de `tamanho` px (o texto do alto da vista era
    cortado/coberto pelo ✓ ✗ — 16/dez). Linhas já existentes são mantidas."""
    from PySide6.QtGui import QFont, QFontMetrics
    f = QFont("Arial")
    f.setPixelSize(max(int(tamanho), 6))
    fm = QFontMetrics(f)
    larg = max(int(largura_px), 60)
    saida = []
    for linha in texto.split("\n"):
        atual = ""
        for pal in linha.split(" "):
            prova = f"{atual} {pal}" if atual else pal
            if atual and fm.horizontalAdvance(prova) > larg:
                saida.append(atual)
                atual = pal
            else:
                atual = prova
        saida.append(atual)
    return "\n".join(saida)


class LayoutMixin:
    """Layout: maximizar a vista, esconder painéis, cabeçalho e procurar atualização. (parte de Janela)."""

    # ---- seleção -----------------------------------------------------------------------------------------------
    # ---- painéis e desenho por clique -------------------------------------------------------------------------
    def maximizar_vista(self, sim=None):
        """Recolhe / mostra os painéis (Exibição, Modelo, Barra selecionada, Mensagens)."""
        sim = (not getattr(self, "_maximizada", False)) if sim is None else bool(sim)
        self._maximizada = sim
        if sim:
            self._docks_visiveis = [d for d in self._docks.values() if d.isVisible()]
            for d in self._docks.values():
                d.hide()
        else:
            for d in getattr(self, "_docks_visiveis", None) or self._docks.values():
                d.show()
        for a in (self.ac_max, self.ac_max_tb):
            a.blockSignals(True)
            a.setChecked(sim)
            a.blockSignals(False)

    def mostrando_resultado(self) -> bool:
        """A vista mostra um resultado (deformada, esforço, flambagem, razão da norma) e não o modelo."""
        if not self.proj:
            return False
        vista = self.cb_vista.currentText()
        if vista in ("Modelo (seções)", "Cargas", "Cargas (todas)"):
            return False
        if vista == "Razão (norma)":
            return bool(self.aisc)
        return self.rodada() is not None

    def voltar_ao_modelo(self):
        """Editar o modelo (esboço, membro, fixações/cargas) com um resultado na tela: volta à vista do modelo, como o
        SOLIDWORKS, senão o que se edita fica escondido sob a deformada."""
        if self.mostrando_resultado():
            self.cb_vista.setCurrentText("Modelo (seções)")

    def modo_tela_cheia_esboco(self, sim: bool):
        """Esboço / membro: só o painel do comando à esquerda e a vista (Mensagens viram a barra de status)."""
        d = self._docks["Mensagens"]
        if sim:
            self.voltar_ao_modelo()
            self._msg_visivel = not d.isHidden()
            d.hide()
        elif getattr(self, "_msg_visivel", True):
            d.show()

    def _cabecalho(self, pl, cab: str):
        """Texto do alto à esquerda, logo abaixo da barra de vista (que ocupa o alto, no centro)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        from interface import barra_vista as B
        if not cab:
            pl.remove_actor("cabecalho")
            return
        w, h = tamanho_tela(pl)
        tx = vtkTextActor()
        tam = int(max(8, self._fonte() - 4) * 1.6)
        from nucleo.idioma import texto as _idioma            # título no idioma escolhido (22/dez; pt: igual)
        tx.SetInput(quebrar_texto(_idioma(cab), w - 12 - RESERVA_CANTO, tam))   # não passa por baixo do ✓ ✗
        tp = tx.GetTextProperty()
        tp.SetFontSize(tam)
        tp.SetColor(*self._cores()["texto_rgb"])
        tp.SetVerticalJustificationToTop()
        c = tx.GetPositionCoordinate()
        c.SetCoordinateSystemToNormalizedViewport()       # sem coordenada de referência (essa derrubava o VTK)
        c.SetValue(6 / max(w, 1), 1.0 - (B.TOPO + B.TAM + 6) / max(h, 1))
        pl.add_actor(tx, name="cabecalho", reset_camera=False, pickable=False)

    # ---- atualização -------------------------------------------------------------------------------------------
    def procurar_atualizacao(self, manual: bool = False, procurar=None):
        """Pergunta ao GitHub se há versão nova; se houver, mostra o diálogo com o log das alterações."""
        from interface.atualizacao_ui import Procurador
        self._atualizacao_manual = manual
        self._procurador = Procurador()                     # sem pai: a thread pode emitir depois da janela sumir
        self._procurador.achou.connect(self._atualizacao_achou)   # método da janela: desligado quando ela é apagada
        if manual:
            self.log("Procurando atualizações no GitHub…")
        self._procurador.iniciar(procurar)

    def _atualizacao_achou(self, res):
        """Resposta do GitHub (linha da tela). Janela já fechada: não abre caixa nenhuma sobre ela."""
        if getattr(self, "_fechada", False):
            return
        from interface import atualizacao_ui
        atualizacao_ui.mostrar_resultado(self, res, self.cfg, manual=getattr(self, "_atualizacao_manual", False))

    def _abrir_pagina(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from nucleo.atualizacao import PAGINA
        QDesktopServices.openUrl(QUrl(PAGINA))

    def _alca_painel(self, lado: str = "esquerda"):
        """Faixa fina entre um painel e a vista com a alça do SOLIDWORKS (clique esconde/mostra o painel)."""
        from PySide6.QtWidgets import QToolButton, QVBoxLayout
        dir_ = lado == "direita"
        w = QWidget()
        w.setObjectName("alca_painel_direita" if dir_ else "alca_painel")
        w.setFixedWidth(10)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.addStretch(1)
        b = QToolButton(w)
        b.setObjectName("bt_alca_direita" if dir_ else "bt_alca")
        b.setFixedSize(10, 34)
        b.setText("▸" if dir_ else "◂")
        borda = ("border-right:none;border-radius:4px 0 0 4px" if dir_ else "border-left:none;border-radius:0 4px 4px 0")
        b.setToolTip("Esconder / mostrar o painel da direita (Modelo, Barra selecionada)" if dir_ else
                     "Esconder / mostrar o painel da esquerda (árvore do modelo)")
        b.setStyleSheet(f"QToolButton{{border:1px solid #8a8a8a;{borda};"
                        "font-size:9px;padding:0;background:#e9e9e9;color:#333}QToolButton:hover{background:#cfe3f7}")
        if dir_:
            b.clicked.connect(lambda: self.esconder_direita(not self.direita_escondida()))
            self.bt_alca_direita = b
        else:
            b.clicked.connect(lambda: self.esconder_esquerda(not self.esquerda_escondida()))
            self.bt_alca = b
        v.addWidget(b)
        v.addStretch(1)
        return w

    def direita_escondida(self) -> bool:
        return all(self._docks[n].isHidden() for n in ("Modelo", "Barra selecionada"))

    def esquerda_escondida(self) -> bool:
        return all(self._docks[n].isHidden() for n in ("Exibição", "Estudo"))

    def esconder_esquerda(self, sim: bool):
        """Esconde (sim) ou mostra o painel da esquerda (Árvore do modelo, Exibição), como a alça do SOLIDWORKS."""
        d_exib, d_est = self._docks["Exibição"], self._docks["Estudo"]
        for d in (d_exib, d_est):
            d.setHidden(sim)
        if not sim:
            d_est.raise_()
        self.bt_alca.setText("▸" if sim else "◂")

    def esconder_direita(self, sim: bool, quais=None):
        """Esconde (sim) ou mostra o painel da direita (Modelo, Barra selecionada). Devolve os que estavam visíveis."""
        docs = [self._docks[n] for n in ("Modelo", "Barra selecionada")]
        vis = [d for d in docs if not d.isHidden()]
        if sim:
            for d in docs:
                d.hide()
        else:
            for d in (quais or docs):
                d.show()
            if docs[0].isVisible():
                docs[0].raise_()
            if hasattr(self, "_tamanhos_docks"):
                self._tamanhos_docks()
                from interface.temporizador import depois
                depois(0, self, lambda: self._tamanhos_docks())   # de novo depois que o layout refaz os painéis
                # (lambda: com contexto + método ligado o PySide 6.12 nunca solta o método — prendia a janela fechada)
        if hasattr(self, "bt_alca_direita"):
            self.bt_alca_direita.setText("◂" if sim else "▸")
        if hasattr(self, "ac_direita"):
            self.ac_direita.blockSignals(True)
            self.ac_direita.setChecked(not sim)
            self.ac_direita.blockSignals(False)
        return vis

    def alternar_desenho(self, sim=None):
        if not self.proj:
            self._carregar(Projeto.novo())
        self.desenhando = (not self.desenhando) if sim is None else bool(sim)
        self.ac_desenhar.setChecked(self.desenhando)
        self._ponto_ini = None
        if self.desenhando:
            sec = self.editor.cb_secao_nova.currentText()
            self.log(f"Desenhar barra: clique no início e no fim (perfil {sec}; troque na edição de Barras › Seção). "
                     f"Perto de um nó o clique gruda nele; fora, cai no plano Z = {self.sp_plano.value():.0f} mm, "
                     f"grade de {self.sp_grade.value():.0f} mm. Botão direito ou Esc termina a sequência; D sai do "
                     "modo.")
        self.desenhar()
