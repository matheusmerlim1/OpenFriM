"""Escolha do resultado mostrado (deslocamentos, esforços, tensões, razão), rodada/passo/modo da combinação e a aba
Resultados do painel Modelo — parte da Janela, base do AnaliseMixin (saiu de analise.py, rodada 18)."""
from __future__ import annotations
import numpy as np
from nucleo.projeto import ANALISES
from interface.janela.constantes import TENSAO_VISTA, VISTAS


class EscolhaResultadoMixin:
    """Resultado mostrado e rodada da combinação escolhida. (parte de Janela)."""

    def categoria(self, vista: str) -> str:
        if vista.startswith("Esforço"):
            return "esforco"
        if vista in TENSAO_VISTA:
            return "tensao"
        return self.CATEGORIA.get(vista, "")

    def mostrar_resultado(self, vista: str) -> None:
        """Botões da aba 6 / pasta Resultados: troca o que a vista mostra (sem análise: avisa)."""
        if not self.proj:
            return
        precisa = vista not in ("Modelo (seções)", "Razão (norma)")
        if precisa and self.rodada() is None:
            self.log("Sem resultado para esta combinação — rode a análise (aba 6, Analisar / F5).")
            self.barra_estado("Rode a análise (F5) para ver deslocamentos, esforços e tensões", cor="#c62828")
        self.cb_vista.setCurrentText(vista)
        self._resultado_mudou()
        if vista == "Razão (norma)" and not getattr(self, "aisc", None):
            self.verificar_automatico()

    def _resultado_mudou(self):
        v = self.cb_vista.currentText()
        cat = self.categoria(v)
        for k, a in getattr(self, "ac_res", {}).items():
            a.setChecked(k == cat)
        self._arvore_resultados()

    def _arvore_resultados(self):
        if not self.proj or not hasattr(self, "arvore"):
            return
        combos = self.combos_rodados() if hasattr(self, "cb_analise") else []
        if not combos:
            self.arvore.resultados(None, [])
            return
        rod = self.rodada()
        tit = (f"Resultados — {self.cb_combo.currentText()}"
               + (f" ({ANALISES[rod.analise]})" if rod else " (sem análise)"))
        grupos = [("", [("Deslocamentos (deformada)", "Deformada")]),
                  ("Esforços", [(v.replace("Esforço ", ""), v) for v in VISTAS if v.startswith("Esforço")]),
                  ("Tensões", [(v.replace("Tensão de ", "").replace("Tensão ", "").capitalize(), v)
                               for v in TENSAO_VISTA])]
        if getattr(self, "aisc", None):
            grupos.append(("", [("Razão (norma)", "Razão (norma)")]))
        self.arvore.resultados(tit, grupos, self.cb_vista.currentText())

    def _ir_para_resultados(self):
        """Depois de rodar: aba 7 Resultados à vista e a dica de onde trocar o resultado."""
        if getattr(self, "cm", None) is not None and "7 Resultados" in self.cm.paginas:
            self.cm.mostrar("7 Resultados")
        self._resultado_mudou()
        self._atualizar_painel_resultados()
        self.mostrar_aba("Resultados")
        self.log("Resultados: troque entre Deslocamentos, Esforços (P, V, T, M) e Tensões na aba 7 Resultados "
                 "(ou na pasta Resultados da árvore).")

    def abrir_filtro(self):
        d = self._docks.get("Exibição")
        if d is not None:
            d.show()
            d.raise_()
        self.filtro.setChecked(True)

    def rodada(self):
        if not self.proj:
            return None
        return self.proj.rodadas.get((self.cb_combo.currentText(), self.cb_analise.currentData()))

    def _rodada_mudou(self):
        self._arvore_resultados()
        rod = self.rodada()
        self.cb_modo.blockSignals(True)
        self.cb_modo.clear()
        for k, (lam, _) in enumerate(rod.modos if rod else []):
            self.cb_modo.addItem(f"{k + 1}: λ = {lam:.2f}")
        self.cb_modo.blockSignals(False)
        self.sl_passo.blockSignals(True)
        n = len(rod.passos) if rod else 1
        self.sl_passo.setRange(0, n - 1)
        self.sl_passo.setValue(passo_inicial(rod))
        self.sl_passo.blockSignals(False)
        self._atualizar_painel_resultados()
        self.desenhar_so_vista()                          # tempo-57: troca de combinação não mexe no modelo

    def _atualizar_painel_resultados(self):
        """Aba Resultados do painel Modelo: nós (deslocamento, reação) e barras (cargas, esforços, razão)."""
        if not hasattr(self, "res_painel"):
            return
        rod = self.rodada() if self.proj else None
        if rod is None:
            self.res_painel.limpar("Sem resultado para esta combinação — rode a análise (F5) para ver os dados "
                                   "dos nós e das barras.")
            return
        try:
            self.res_painel.atualizar(self.proj, rod, self.sl_passo.value(), getattr(self, "aisc", None),
                                      f"<b>{rod.combo}</b> — {ANALISES[rod.analise]}", self.grafico)
        except Exception as e:                                   # painel auxiliar nunca derruba a vista
            self.res_painel.limpar(f"Não foi possível montar a tabela: {e}")
        if getattr(self, "barra_sel", None) is not None:
            self.res_painel.selecionar_barra(self.barra_sel)

    def _no_escolhido(self, j: int):
        if not self.proj or j not in self.proj.sap.juntas:
            return
        x, y, z = self.grafico.converter(self.proj.sap.juntas[j], "comprimento")
        un = self.grafico.unidade("comprimento")
        self.statusBar().showMessage(f"Nó {self.proj.sap.nome_junta(j)}: X = {x:.6g}, Y = {y:.6g}, Z = {z:.6g} {un}"
                                     .replace(".", ","), 8000)


def passo_inicial(rod) -> int:
    """Passo em que a rodada abre: o último ou, na inelástica de 2ª ordem, o da carga limite (não o colapso final).
    Também o das figuras do relatório de outra combinação (r37: usavam o passo da barra da tela)."""
    n = len(rod.passos) if rod else 1
    if rod and rod.analise == "inel2":
        lim = rod.fator_limite()
        return int(np.argmin([abs(r.fator_carga - lim) for r in rod.passos]))
    return n - 1
