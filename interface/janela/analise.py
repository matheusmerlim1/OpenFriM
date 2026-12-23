"""Rodar a análise (em segundo plano), verificação pela norma e escolha do resultado."""
from __future__ import annotations
import traceback
import numpy as np
from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import QDialog, QMessageBox
from nucleo.modelador import validar
from nucleo.normas import destravado as DT, norma_do_modelo
from nucleo.projeto import ANALISES
from nucleo import registro_erros as R
from interface.janela.constantes import TENSAO_VISTA, VISTAS
from contextlib import nullcontext as _nada
from interface.esboco.recarregar import sem_desenhar


class Trabalho(QObject):
    """Roda uma função fora da tela (a janela não trava durante o OpenSees)."""
    terminou = Signal(object)
    falhou = Signal(str)

    def __init__(self, func, *args, **kw):
        super().__init__()
        self.func, self.args, self.kw = func, args, kw

    def executar(self):
        try:
            self.terminou.emit(self.func(*self.args, **self.kw))
        except Exception:  # noqa: BLE001 — qualquer erro vai para o log da janela
            self.falhou.emit(traceback.format_exc())


class AnaliseMixin:
    """Rodar a análise (em segundo plano), verificação pela norma e escolha do resultado. (parte de Janela)."""

    def _lista_combos(self):
        atual = self.cb_combo.currentText()
        from nucleo.conversor_sap import combos_analisaveis
        nomes = combos_analisaveis(self.proj.sap) + [p for p in self.proj.sap.padroes if p not in self.proj.sap.combos]
        self.cb_combo.blockSignals(True)
        self.cb_combo.clear()
        self.cb_combo.addItems(nomes)
        if atual in nomes:
            self.cb_combo.setCurrentText(atual)
        self.cb_combo.blockSignals(False)

    def _info(self):
        m = self.proj.sap
        err = validar(m)
        txt = (f"{len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} seções, {len(m.padroes)} padrões, "
               f"{len(m.combos)} combinações.")
        if err:
            txt += "<br><span style='color:#c62828'>Falta para rodar: " + "; ".join(err[:4]) + "</span>"
        self.lb_info.setText(txt)
        from interface.janela.ribbon_soldagem import habilitar_perfis
        habilitar_perfis(self)                              # Canto / Aparar só com perfil modelado

    def _modelo_mudou(self, desenhar: bool = True):
        """O modelo mudou: projeto, árvore, resultados, combos, título e vista (desenhar=False: quem chama desenha)."""
        from nucleo.esboco_modelo.regenerar import regenerar
        regenerar(self.proj.sap)                     # nó movido: plano por referência / linha convertida vão junto
        self.proj.atualizar()
        self.arvore.carregar(self.proj.sap)
        self._arvore_resultados()
        self.aisc = {}
        self.fadiga_res = self.icamento_res = self.abrac_res = None          # resultados velhos
        self._atualizar_painel_resultados()
        self.modificado = True
        self._lista_combos()
        self._info()
        self._titulo()
        lim = self._limites()
        if lim != self._lim_camera:                       # modelo cresceu/mudou de extensão: reenquadra
            self._lim_camera = lim
            self._sem_camera = True
        with sem_desenhar(self) if not desenhar else _nada():
            self._rodada_mudou()

    def _limites(self):
        if not self.proj or not self.proj.sap.juntas:
            return None
        P = np.array(list(self.proj.sap.juntas.values()))
        return tuple(np.round(np.r_[P.min(axis=0), P.max(axis=0)], 1))

    # ---- análise -----------------------------------------------------------------------------------------------
    def _em_segundo_plano(self, func, ao_terminar, *args, **kw):
        th = QThread(self)
        tr = Trabalho(func, *args, **kw)
        tr.moveToThread(th)
        th.started.connect(tr.executar)
        tr.nome, tr.ao_terminar = getattr(func, "__name__", ""), ao_terminar
        tr.terminou.connect(self._trabalho_terminou)
        # métodos da janela (não lambdas): o Qt os chama na linha da TELA — lambda rodava na linha do trabalho e a
        # caixa "Erro" travava ("Não está respondendo", 16/dez)
        tr.falhou.connect(self._trabalho_falhou)
        for s in (tr.terminou, tr.falhou):
            s.connect(th.quit)
        th.finished.connect(self._trabalho_fim)
        self._threads.append((th, tr))
        self._liberar(False)
        th.start()

    def _trabalho_terminou(self, r):
        self.sender().ao_terminar(r)                 # ao_terminar pode ser lambda: chamado daqui, na linha da tela

    def _trabalho_falhou(self, t: str):
        tr = self.sender()
        if hasattr(self, "_fim_progresso"):
            self._fim_progresso()                    # barra de progresso da abertura não fica presa
        R.registrar_texto(t, "análise", getattr(tr, "nome", ""))
        self.log(t)
        QMessageBox.warning(self, "Erro", t.strip().splitlines()[-1])

    def _trabalho_fim(self):
        th = self.sender()
        self._liberar(True)
        self._threads[:] = [x for x in self._threads if x[0] is not th]

    def _liberar(self, sim: bool):
        self.ac_rodar.setEnabled(sim)
        self.ac_aisc.setEnabled(sim)
        self.ac_comparar.setEnabled(sim)
        self.editor.setEnabled(sim and self.proj is not None)

    def _pode_rodar(self) -> bool:
        if not self.proj:
            return False
        err = validar(self.proj.sap)
        from interface.janela.verificar_modelo import avisar_incompleto, conferir_ao_rodar
        if err:
            return avisar_incompleto(self, err)
        return conferir_ao_rodar(self)          # avisos só no log (17/dez); erro: "Analisar assim mesmo?" (22/dez)

    def rodar(self, escolher=None):
        """Rodar (F5): diálogo com as combinações para marcar (uma ou várias), a análise, o motor e o botão que cria
        os casos L1, L2, L3… (combinações das cargas). escolher(diálogo) → bool: testes (sem exec)."""
        from interface.analise_ui import DialogoAnalise
        if not self._pode_rodar():
            return None
        d = DialogoAnalise(self, self.proj, ANALISES, self.cb_analise.currentData(), self.cb_motor.currentData(),
                           self.cb_combo.currentText())
        ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
        if d.criados:
            self.log(f"Casos criados: {', '.join(d.criados)}")
            self.editor.recarregar()
            self._modelo_mudou()
        if not ok or not d.escolhidas:
            return None
        cs, a, m = d.escolhidas, d.cb_analise.currentData(), d.cb_motor.currentData()
        self.cb_analise.setCurrentIndex(max(0, self.cb_analise.findData(a)))
        self.cb_motor.setCurrentIndex(max(0, self.cb_motor.findData(m)))
        self.log(f"Rodando {', '.join(cs)} — {ANALISES[a]} ({d.cb_motor.currentText()})…")
        self._em_segundo_plano(self._rodar_varias, self._rodaram, cs, a, m)
        return cs

    def _rodar_varias(self, combos, analise, motor):
        """Uma rodada por combinação (thread de fundo); a que falhar não para as outras."""
        out = []
        for c, r in zip(combos, self.proj.rodar_varias(combos, analise, motor)):   # em paralelo quando cabe
            if isinstance(r, Exception):        # registra e segue
                R.anotar("análise", f"combinação {c}")
                out.append((c, f"{type(r).__name__}: {r}"))
            else:
                out.append(r)
        return out

    def _rodaram(self, rods):
        boas = [r for r in rods if not isinstance(r, tuple)]
        for r in rods:
            if isinstance(r, tuple):
                self.log(f"{r[0]}: ERRO — {r[1]}")
            else:
                self._rodou(r, redesenhar=False)
        if boas:
            with sem_desenhar(self):                              # a vista é desenhada 1× no fim (eram 3)
                self.cb_combo.setCurrentText(boas[0].combo)       # mostra a 1ª; as outras pela caixa de combinação
                vista = {"flamb": "Modo de flambagem", "inel2": "Deformada"}.get(boas[0].analise, "Deformada")
                self._rodada_mudou()
                self.cb_vista.setCurrentText(vista)
        if len(rods) > 1:
            self.log(f"{len(boas)} de {len(rods)} combinação(ões) rodada(s) — troque a combinação na barra para ver "
                     "cada resultado")
        self._log_cintas(boas)
        if boas:
            self._ir_para_resultados()
        self.desenhar()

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

    def verificar_automatico(self) -> bool:
        """Razão (norma) sem verificação feita (16/dez: o botão só avisava "rode a verificação primeiro"): roda a
        análise e a verificação pela norma do modelo e pinta as barras pela razão. False se não deu para rodar."""
        if not self.proj or not self.proj.sap.barras or not self.proj.combos_aco():
            self.log("Razão (norma): o modelo precisa de barras e de ao menos um padrão de carga ou combinação.")
            return False
        if not self._pode_rodar():
            return False
        m = self.cb_motor.currentData()
        self.log(f"Razão (norma): verificando pela {norma_do_modelo(self.proj.sap)} (aba Norma) — 1ª ordem em "
                 f"{len(self.proj.combos_aco())} combinação(ões)…")
        self._em_segundo_plano(self.proj.verificar_aisc, self._verificou, "1a", True, m)
        return True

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
        tit = f"Resultados — {self.cb_combo.currentText()}" + (f" ({ANALISES[rod.analise]})" if rod else " (sem análise)")
        grupos = [("", [("Deslocamentos (deformada)", "Deformada")]),
                  ("Esforços", [(v.replace("Esforço ", ""), v) for v in VISTAS if v.startswith("Esforço")]),
                  ("Tensões", [(v.replace("Tensão de ", "").replace("Tensão ", "").capitalize(), v) for v in TENSAO_VISTA])]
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

    def _rodou(self, rod, redesenhar: bool = True):
        txt = f"{rod.combo} — {ANALISES[rod.analise]}: {len(rod.passos)} passo(s), {rod.segundos:.1f} s"
        if rod.analise == "flamb":
            txt += "; λ = " + ", ".join(f"{l:.2f}" for l, _ in rod.modos)
        if rod.analise == "inel2":
            txt += f"; fator final {rod.final.fator_carga:.2f}; carga limite (20 %) {rod.fator_limite():.2f}"
        self.log(txt)
        for a in getattr(rod, "avisos", []):
            self.log("  atenção: " + a)
        if not redesenhar:
            return
        self._log_cintas([rod])
        vista = {"flamb": "Modo de flambagem", "inel2": "Deformada"}.get(rod.analise, "Deformada")
        self._rodada_mudou()
        self.cb_vista.setCurrentText(vista)
        self._ir_para_resultados()
        self.desenhar()

    def verificar(self, escolher=None):
        """Verificar norma (F6): diálogo para escolher a norma e o método; Verificar grava a escolha no modelo (como a
        aba Norma, que preenche o que a norma define) e roda. escolher(janela, modelo) → (norma, método) | None."""
        if not self._pode_rodar():
            return
        if escolher is None:
            from interface.comparar_ui import DialogoVerificar

            def escolher(pai, sap):
                d = DialogoVerificar(pai, sap)
                return d.resposta() if d.exec() == QDialog.Accepted else None
        r = escolher(self, self.proj.sap)
        if not r:
            return
        norma, metodo = r
        if isinstance(norma, (list, tuple)):                       # várias marcadas → Comparar normas
            if len(norma) > 1:
                return self.comparar_normas(list(norma), "norma")
            norma = norma[0]
        ed = self.editor
        if norma != norma_do_modelo(self.proj.sap):
            ed.cb_norma.setCurrentText(norma)                      # dispara o preenchimento da aba Norma
        if metodo and ed.cb_metodo.currentText() != metodo:
            ed.cb_metodo.setCurrentText(metodo)
        ed._metodo()
        m = self.cb_motor.currentData()
        self.log(f"Verificação {norma_do_modelo(self.proj.sap)} — 1ª ordem em {len(self.proj.combos_aco())} combinações de resistência…")
        self._em_segundo_plano(self.proj.verificar_aisc, self._verificou, "1a", True, m)

    def comparar_normas(self, normas: list[str] | None = None, fonte: str = "norma", mostrar: bool = True):
        """Verifica por cada norma escolhida e mostra o parecer comparativo (Shift+F6)."""
        from interface.comparar_ui import DialogoNormas
        from nucleo.comparacao import verificar_normas
        if not self._pode_rodar():
            return
        if normas is None:
            d = DialogoNormas(self, self.proj.sap)
            if d.exec() != QDialog.Accepted:
                return
            normas, fonte = d.normas(), d.fonte()
        if not normas:
            return
        self._mostrar_parecer = mostrar
        self.log(f"Comparando {len(normas)} norma(s): {', '.join(normas)}…")
        self._em_segundo_plano(verificar_normas, self._comparou, self.proj, normas, "1a",
                               self.cb_motor.currentData(), fonte)

    def _comparou(self, res):
        from interface.comparar_ui import DialogoParecer
        self.comparacao = res
        # vista colorida pela norma que governa em cada barra
        gov = {t["barra"]: res["normas"][t["governa"]]["barras"][t["barra"]] for t in res["tabela"]}
        if gov:
            self._verificou(gov)
        for lin in res["parecer"]:
            self.log(lin)
        self.editor.recarregar()                                     # combinações geradas aparecem na aba
        if getattr(self, "_mostrar_parecer", True):
            DialogoParecer(self, res).exec()

    def _verificou(self, aisc):
        self.aisc = aisc
        self._atualizar_painel_resultados()
        pior = max(aisc.items(), key=lambda kv: kv[1]["razao"])
        n_falha = sum(r["razao"] > 1 for r in aisc.values())
        self.log(f"{pior[1].get('norma') or norma_do_modelo(self.proj.sap)}: maior razão {pior[1]['razao']:.3f} na barra {pior[0]} ({pior[1]['secao']}, "
                 f"{pior[1]['combo']}, {pior[1]['eq']}); {n_falha} barra(s) acima de 1,0")
        for t in ("O que falha e o que fazer: botão Diagnóstico (aba 7 Resultados)." if n_falha else "", DT.resumo_aviso(aisc)):
            t and self.log(t)
        with sem_desenhar(self):                                  # a vista é desenhada 1× (eram 2)
            self.cb_vista.setCurrentText("Razão (norma)")
        self.desenhar()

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
        ini = n - 1
        if rod and rod.analise == "inel2":              # abre na carga limite, não no colapso final
            lim = rod.fator_limite()
            ini = int(np.argmin([abs(r.fator_carga - lim) for r in rod.passos]))
        self.sl_passo.setValue(ini)
        self.sl_passo.blockSignals(False)
        self._atualizar_painel_resultados()
        self.desenhar()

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
