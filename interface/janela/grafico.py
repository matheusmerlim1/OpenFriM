"""Opções do gráfico, propriedades do resultado, filtro e sólidos deformados."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QDialog
from interface.janela.constantes import TENSAO_VISTA, VISTAS


class GraficoMixin:
    """Opções do gráfico, propriedades do resultado, filtro e sólidos deformados. (parte de Janela)."""

    def abrir_referencia(self, topico: str = "Como o programa calcula"):
        """Janela Referência (aba 8) aberta no tópico; uma só janela, reaproveitada."""
        from interface.referencia_ui import JanelaReferencia
        if getattr(self, "janela_ref", None) is None:
            self.janela_ref = JanelaReferencia(self, lambda: (self.proj, self.aisc))
        self.janela_ref.mostrar(topico)
        self.janela_ref.show()
        self.janela_ref.raise_()
        return self.janela_ref

    def opcoes_grafico(self, opc=None):
        """Opções do gráfico (como o SOLIDWORKS Simulation): unidades, casas decimais, faixa e tamanho da legenda,
        escala da deformada. opc: já escolhidas (testes, sem diálogo). Gravadas nas configurações."""
        if opc is None:
            from interface.grafico_ui import DialogoGrafico
            fx = self._faixa_atual if self.mostrando_resultado() else None
            d = DialogoGrafico(self, self.grafico, fx[:2] if fx else None, fx[2] if fx else "")
            if d.exec() != QDialog.Accepted:
                return None
            opc = d.opc
        opc.validar()
        self.grafico = opc
        self.cfg.setValue("grafico/opcoes", opc.para_texto())
        self._sincronizar_unidades()
        self._atualizar_painel_resultados()                  # tabelas nas unidades novas
        if getattr(self, "editor", None) is not None:
            self.editor.unidades_mudaram()                   # rigidez das molas (aba Barras) na unidade nova
        if getattr(self, "barra_sel", None) is not None and self.proj and self.barra_sel in self.proj.sap.barras:
            self.selecionar(self.barra_sel)
        self.sp_escala.blockSignals(True)
        self.sp_escala.setValue(opc.escala)
        self.sp_escala.setEnabled(not opc.escala_auto)
        self.sp_escala.blockSignals(False)
        self.desenhar()
        return opc

    # ---- unidades dos resultados: caixa no canto inferior direito (como a do SAP2000) ----------------------------
    PERSONALIZADO = "Personalizado…"

    def _caixa_unidades(self):
        from PySide6.QtWidgets import QComboBox, QLabel
        from nucleo.grafico import SISTEMAS
        self.cb_unidades = QComboBox()
        self.cb_unidades.addItems(list(SISTEMAS) + [self.PERSONALIZADO])
        self.cb_unidades.setToolTip("Unidades dos resultados: vista (valores e legenda), tabelas de nós e barras, "
                                    "barra selecionada e Tabelas de resultados. O modelo continua gravado em N e mm. "
                                    "Personalizado…: cada grandeza no diálogo Opções do gráfico.")
        lb = QLabel("Unidades:")
        lb.setContentsMargins(10, 0, 0, 0)
        self.statusBar().addPermanentWidget(lb)
        self.statusBar().addPermanentWidget(self.cb_unidades)
        self._sincronizar_unidades()
        self.cb_unidades.activated.connect(lambda _: self.escolher_unidades(self.cb_unidades.currentText()))

    def _sincronizar_unidades(self):
        cb = getattr(self, "cb_unidades", None)
        if cb is None:
            return
        cb.blockSignals(True)
        cb.setCurrentText(self.grafico.sistema() or self.PERSONALIZADO)
        cb.blockSignals(False)

    def escolher_unidades(self, nome: str):
        """Sistema pronto da caixa de unidades (ou o diálogo, em Personalizado…)."""
        from nucleo.grafico import SISTEMAS
        if nome in SISTEMAS:
            r = self.opcoes_grafico(self.grafico.com_sistema(nome))
            self.log(f"Unidades dos resultados: {nome}")
            return r
        r = self.opcoes_grafico()
        self._sincronizar_unidades()
        return r

    def vistas_resultado(self) -> list[str]:
        """Resultados com gráfico de cores (os da pasta Resultados da árvore)."""
        out = ["Deformada"] + [v for v in VISTAS if v.startswith("Esforço")] + list(TENSAO_VISTA)
        return out + (["Razão (norma)"] if getattr(self, "aisc", None) else [])

    def abrir_propriedades(self, vista: str | None = None):
        """Clique num resultado (árvore): painel de propriedades no lugar da árvore, como o SOLIDWORKS Simulation."""
        if not self.proj:
            return
        vista = vista or self.cb_vista.currentText()
        self.pg.abrir(self.grafico, vista, self.vistas_resultado())
        self.pilha.setCurrentIndex(self._i_pg)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()

    def _sincronizar_escala(self):
        self.sp_escala.blockSignals(True)
        self.sp_escala.setValue(self.grafico.escala)
        self.sp_escala.setEnabled(not self.grafico.escala_auto)
        self.sp_escala.blockSignals(False)

    def _grafico_previa(self, opc):
        self.grafico = opc
        self._sincronizar_escala()
        self.desenhar()

    def _grafico_ok(self, opc):
        self.pilha.setCurrentIndex(0)
        self.opcoes_grafico(opc)

    def _grafico_cancelar(self, original):
        self.grafico = original
        self._sincronizar_escala()
        self.pilha.setCurrentIndex(0)
        self.desenhar()

    def _escala_mudou(self):
        from dataclasses import replace
        if self.sp_escala.value() != self.grafico.escala:
            self.grafico = replace(self.grafico, escala=self.sp_escala.value())
            self.cfg.setValue("grafico/opcoes", self.grafico.para_texto())
        self.desenhar()

    def _mascara_filtro(self, escalares, g):
        """Elementos coloridos pelo filtro do resultado (None = sem filtro). Região pela geometria indeformada."""
        self._filtro_msk = None
        f = getattr(self, "filtro", None)
        pf = f.parametros() if f is not None else None
        if pf is None or escalares is None:
            return None
        from interface.filtro_resultado import mascara
        meios = np.asarray(g["pontos"], float)[g["elementos"]].mean(axis=1)
        return mascara(escalares, g["barra"], meios, **pf)

    @staticmethod
    def _rotulos_no_filtro(pts, g, rot_p, msk) -> list[int]:
        """Índices dos rótulos de valor que ficam (o do elemento mais perto tem de estar no filtro)."""
        if not rot_p:
            return []
        meios = np.asarray(pts, float)[g["elementos"]].mean(axis=1)
        if not len(meios) or not len(msk):                # r49: modelo em CASCAS sem elemento de barra — o rótulo
            return list(range(len(rot_p)))                # não é de barra (argmin de sequência vazia derrubava a vista)
        out = []
        for k, q in enumerate(rot_p):
            e = int(np.argmin(np.linalg.norm(meios - np.asarray(q, float), axis=1)))
            if msk[e]:
                out.append(k)
        return out

    def solidos_deformados(self, combo, pts_def, escalares=None) -> pv.PolyData | None:
        """Perfis 3D de todas as barras levados pela deformada da malha de cálculo (cada ponto do sólido anda como o
        eixo da barra naquela estação) e, com escalares por elemento, "resultado" em cada ponto (o do elemento em que
        ele cai) — para ver deformada, esforço e tensão no perfil, não só na linha."""
        from interface.janela import solidos_base as SB
        m = self.proj.sap
        if len(m.barras) > 3000:
            return None
        mapa = self.proj.mapa(combo)
        if sum(len(i["elementos"]) for i in mapa["barras"].values()) > 8000:
            return None                                       # malha enorme: fica nas linhas
        b = SB.base(self, combo)                              # trechos indeformados: uma vez por malha (22/dez)
        if b is None:
            return None
        D = np.asarray(pts_def, float) - self.proj.geometria(combo)["pontos"]
        return SB.com_origem(self, b, D, escalares)

    @staticmethod
    def _linhas(pts, elem) -> pv.PolyData:
        linhas = np.hstack([np.full((len(elem), 1), 2), elem]).ravel()
        return pv.PolyData(np.asarray(pts, float), lines=linhas)
