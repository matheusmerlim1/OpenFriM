"""Um perfil só (pedido de 16/dez): o clique na vista marca SÓ a barra clicada; Del a remove; botão direito sobre ela
abre o menu "Remover perfil". O membro inteiro continua na árvore (clique no item da árvore marca o membro todo)."""
from __future__ import annotations

from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QMenu


class BarraUnicaMixin:
    """Seleção, remoção e menu de uma barra só na vista 3D."""

    def excluir_barras_vista(self, barras) -> dict:
        """Remove só estas barras (Ctrl+Z desfaz) e atualiza árvore, tabelas e vista."""
        from nucleo.arvore_modelo import excluir_barras
        if not self.proj:
            return {"barras": [], "linhas": 0}
        self.marco()
        r = excluir_barras(self.proj.sap, list(barras))
        if r["barras"]:
            self.log(f"Perfil removido: barra(s) {', '.join(map(str, r['barras']))} (Ctrl+Z desfaz).")
        self.destaque = self.barra_sel = None
        self.arvore.carregar(self.proj.sap)
        self.editor.recarregar()
        self._modelo_mudou()
        return r

    def barra_na_tela(self, x: int, y: int) -> int | None:
        """Barra sob o ponto (x, y) da vista (coordenadas do VTK), ou None."""
        from vtkmodules.vtkRenderingCore import vtkCellPicker   # não 'import vtk': carrega os ~150 módulos do VTK
        pk = vtkCellPicker()
        pk.SetTolerance(0.004)
        if not pk.Pick(x, y, 0, self.vista.renderer) or pk.GetCellId() < 0:
            return None
        ds = pk.GetDataSet()
        arr = ds.GetCellData().GetArray("barra") if ds is not None else None
        if arr is None:
            return None
        f = int(arr.GetValue(pk.GetCellId()))
        return f if self.proj and f in self.proj.sap.barras and f not in self.barras_ocultas() else None

    def _modo_livre(self) -> bool:
        e = self.esb
        return bool(self.proj) and not (self.desenhando or self.pm_ativo or e.ativo or e.membro or e.escolhendo
                                        or e.criando_plano or e.ferr_solda)

    def _direito_apertou(self, obj, ev=None):
        self._pos_direito = obj.GetEventPosition()

    def _direito_soltou(self, obj, ev=None):
        """Botão direito sem arrastar, sobre uma barra: marca só ela e abre o menu."""
        p0, p1 = getattr(self, "_pos_direito", None), obj.GetEventPosition()
        if p0 is None or abs(p0[0] - p1[0]) + abs(p0[1] - p1[1]) > 4:
            return
        if self.proj and self.direito_no_titulo(*p1):           # título da vista: menu dele (16/dez)
            return
        if not self._modo_livre():
            return
        f = self.barra_na_tela(*p1)
        if f is not None:
            self.selecionar(f)
            self.desenhar()
            self.menu_barra(f).popup(QCursor.pos())

    def menu_barra(self, f: int) -> QMenu:
        """Menu do botão direito sobre um perfil."""
        m = QMenu(self)
        b = self.proj.sap.barras[f]
        m.addAction(f"Remover perfil (barra {f}, {b['secao']})", lambda: self.excluir_barras_vista([f]))
        m.addAction("Selecionar o membro inteiro", lambda: self._marcar_membro(f))
        from interface.estudo_pm.pm_girar import abrir_girar
        m.addAction("Girar perfil…", lambda: abrir_girar(self, [f]))   # ângulo do eixo local (19/dez)
        from interface.esboco.acoes_combinar import barras_ligadas
        from nucleo.trelica3d import da_barra
        if da_barra(self.proj.sap, f) is None:                  # barras soltas ligadas a ela → Combinar em treliça
            m.addAction("Combinar em treliça…", lambda: self.esb.iniciar_combinar(barras_ligadas(self.proj.sap, f)))
        from interface.janela.detalhes_verif import acao_menu
        acao_menu(self, m, f)                                   # "Detalhes da verificação…" (17/dez), se verificada
        return m

    def _marcar_membro(self, f: int):
        ch = self.arvore.marcar_barra(f)
        if ch:
            self.destaque, self.barra_sel = ch, None
            self.desenhar()
