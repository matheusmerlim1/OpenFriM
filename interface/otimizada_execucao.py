"""Análise otimizada › rodar, aplicar e relatório (rodada 52 de organização: tirado de interface/otimizada_ui.py, 365
linhas): a cópia do modelo na linha da tela (_foto), as variantes na linha de fundo (interface/otimizada_rodador) com
progresso, tempo restante e Cancelar, a tabela/gráfico ao terminar, Aplicar ao modelo e o relatório comparativo.
Mesmo texto de antes; DialogoOtimizada herda ExecucaoOtimizadaMixin e otimizada_ui reexporta _foto."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QFileDialog

from interface.otimizada_rodador import Rodador
from nucleo.otimizacao import faixas as F
from nucleo.otimizacao import relatorio as RL
from nucleo.otimizacao import variaveis as V


def _foto(proj):
    """Cópia do modelo tirada AQUI, na linha da tela: a janela não é modal e o usuário pode editar (ou desfazer) o
    modelo enquanto as variantes rodam — a linha de fundo copiava proj.sap a cada variante, no meio da edição
    (dicionário mudando durante o deepcopy; variantes de modelos diferentes na mesma tabela)."""
    from types import SimpleNamespace
    return SimpleNamespace(sap=V.copiar(proj.sap), arquivo=proj.arquivo, pasta_trabalho=proj.pasta_trabalho)


class ExecucaoOtimizadaMixin:
    """Rodar as variantes, mostrar, aplicar e gerar o relatório (parte de DialogoOtimizada)."""

    # ---- rodar ----------------------------------------------------------------------------------------------------
    def rodar(self, sincrono: bool = False):
        """Roda as variantes (linha de fundo; sincrono=True: na própria linha — testes)."""
        normas = self.normas()
        if not normas or self._th is not None:
            return None
        if self.cfg is not None:
            self.cfg.setValue("otimizada/normas", json.dumps(normas))
            self.cfg.setValue("otimizada/fator", self.sp_fator.value())
            self.cfg.setValue("otimizada/motor", self.cb_motor.currentData())
        self.resultados, self.normas_rodadas, self.fator_rodado = [], normas, self.sp_fator.value()
        self.variaveis_rodadas, self.faixas_rodadas = list(self.variaveis), self.faixas_texto()   # p/ o relatório
        n = self._n_pedidas = min(self.total(), F.LIMITE_RODADAS)
        self.barra.setRange(0, n)
        self.barra.setValue(0)
        self._rod = Rodador(_foto(self.proj), self.variaveis, self.valores_por_variavel(), normas,
                            self.sp_fator.value(), self.cb_motor.currentData() or "interno",
                            self.cb_fonte.currentData(), F.LIMITE_RODADAS)
        self._rod.progresso.connect(self._progresso)
        self._rod.variante.connect(self._variante)
        self._rod.terminou.connect(self._terminou)
        self._rod.falhou.connect(self._falhou)
        self.bt_rodar.setEnabled(False)
        self.bt_cancelar.setEnabled(True)
        if sincrono:
            self._rod.executar()
            return self.resultados
        self._th = QThread(self)
        self._rod.moveToThread(self._th)
        self._th.started.connect(self._rod.executar)
        self._rod.terminou.connect(self._th.quit)
        self._rod.falhou.connect(self._th.quit)
        self._th.finished.connect(self._fim_thread)
        self._th.start()
        return None

    def cancelar(self):
        if self._rod is not None:
            self._rod.parar = True
            self.lb_eta.setText("cancelando…")

    def _progresso(self, k, n, eta):
        self.barra.setRange(0, n)
        self.barra.setValue(k)
        self.lb_eta.setText("" if eta is None or k >= n else f"faltam ~{max(1, round(eta))} s")

    def _variante(self, k, r):
        self.resultados.append(r)
        self.lb_resumo.setText(f"Rodando… {len(self.resultados)} variante(s) prontas.")

    def _terminou(self, res):
        self.resultados = list(res)
        self.bt_cancelar.setEnabled(False)
        self._mostrar()

    def _falhou(self, t: str):
        self.bt_cancelar.setEnabled(False)
        self.lb_eta.setText("")
        self.lb_resumo.setText("Erro ao rodar as variantes: " + t.strip().splitlines()[-1])
        self._atualizar_total()

    def _fim_thread(self):
        self._th.deleteLater()
        self._th = None
        self._atualizar_total()

    def _mostrar(self):
        from nucleo.otimizacao.rodar import otimo
        res, fator = self.resultados, self.fator_rodado
        self.tabela.preencher(res, self.variaveis_rodadas, self.normas_rodadas, fator)
        self.grafico.mostrar(res, fator)
        k = otimo(res, fator)
        tempo = sum(r.get("segundos", 0) for r in res)
        pedidas = getattr(self, "_n_pedidas", len(res))
        self.lb_resumo.setText(f"{len(res)} variante(s) em {RL.br(tempo, 1)} s. " + (
            f"Ótima: {res[k]['nome']} — massa {RL.br(res[k]['massa'], 1)} kg, razão máxima "
            f"{RL.br(res[k]['razao_max'])}." if k is not None else
            f"Nenhuma variante atende todas as normas com razão ≤ {RL.br(fator, 2)}."))
        for b in (self.bt_aplicar, self.bt_relatorio):
            b.setEnabled(bool(res))
        self.lb_eta.setText(f"cancelado: {len(res)} de {pedidas} variantes (a ótima é só entre estas)"
                            if len(res) < pedidas else "")
        self.barra.setValue(self.barra.maximum())
        self.abas.setCurrentIndex(1)
        self._atualizar_total()

    # ---- aplicar / relatório --------------------------------------------------------------------------------------
    def aplicar(self) -> str | None:
        i = self.tabela.escolhida()
        if i is None or not self.resultados or self._aplicar is None:
            return None
        r = self.resultados[i]
        if i == 0 and not self._aplicou:
            self.lb_aplicado.setText("A variante Atual é o próprio modelo — nada a aplicar.")
            return None
        txt = self._aplicar(self.variaveis_rodadas, r["valores"])
        self._aplicou = True
        marcadas = {ln.var["chave"] for ln in self.linhas if ln.marcada()}
        self._montar_linhas(marcadas)                         # os valores atuais agora são os da variante
        self._atualizar_total()
        self.lb_aplicado.setText(f"{r['nome']} aplicada ao modelo (Ctrl+Z desfaz).")
        return txt

    def gerar_relatorio(self, saida: str | Path | None = None, formatos=None) -> dict:
        if not self.resultados:
            return {}
        if formatos is None:
            from interface.janela.salvar_como import formatos_salvos
            formatos = [k for k in formatos_salvos(self.cfg) if k in RL.FORMATOS] or ["word"]
        if saida is None:
            nome = Path(str(getattr(self.proj, "arquivo", "modelo"))).stem
            ini = Path(self.proj.pasta_trabalho) / "relatorio" / f"{nome} - análise otimizada.docx"
            saida, _ = QFileDialog.getSaveFileName(self, "Relatório comparativo", str(ini),
                                                   "Relatório (*.docx *.sm *.xlsx)")
            if not saida:
                return {}
        base = Path(saida)
        out = RL.gerar({k: base.with_suffix(RL.FORMATOS[k]) for k in formatos}, self.resultados,
                       self.variaveis_rodadas, self.normas_rodadas, self.fator_rodado, self.faixas_rodadas,
                       Path(str(getattr(self.proj, "arquivo", ""))).stem)
        self.lb_aplicado.setText("Relatório: " + ", ".join(Path(a).name for a in out.values()))
        return out
