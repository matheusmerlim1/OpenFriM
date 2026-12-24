"""Relatório, tabelas, imagens para PPTX/memória e memória de cálculo."""
from __future__ import annotations
import json
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox
from interface.janela.constantes import VISTAS
from interface.janela.imagens_figura import ImagensFiguraMixin
from nucleo import projeto_rodadas as PR


class RelatorioMixin(ImagensFiguraMixin):
    """Relatório, tabelas, imagens para PPTX/memória e memória de cálculo. (parte de Janela)."""

    # ---- relatório da análise (Word / SMath / PowerPoint) ------------------------------------------------------
    def combos_rodados(self) -> list[str]:
        if not self.proj:
            return []
        a = self.cb_analise.currentData()
        ordem = [self.cb_combo.itemText(k) for k in range(self.cb_combo.count())]
        feitos = {c for (c, an) in self.proj.rodadas if an == a}
        return [c for c in ordem if c in feitos] + sorted(feitos - set(ordem))

    def relatorio(self, formatos=None):
        """Botão Relatório: escolhe formatos, combinações e imagens e gera os arquivos."""
        if not self.proj:
            return None
        from interface.relatorio_ui import DialogoRelatorio
        combos = self.combos_rodados()
        if not combos:
            QMessageBox.information(self, "Relatório", "Rode a análise primeiro (F5) — o relatório usa os resultados.")
            return None
        nome = Path(str(self.proj.arquivo)).stem if getattr(self.proj, "arquivo", None) else "relatorio"
        todos = [self.cb_combo.itemText(k) for k in range(self.cb_combo.count())]
        from nucleo.memoria_calculo.opcoes import disponiveis
        verifs = disponiveis(self.proj, getattr(self, "aisc", None),
                             {"fadiga": getattr(self, "fadiga_res", None),
                              "abracadeiras": getattr(self, "abrac_res", None),
                              "icamento": getattr(self, "icamento_res", None)})
        d = DialogoRelatorio(self, combos, VISTAS[3:], self.proj.pasta_trabalho / "relatorio", f"{nome} - relatório",
                             formatos or ("word", "smath", "pptx"), self._dados_relatorio(),
                             sem_analise=[c for c in todos if c and c not in combos], verificacoes=verifs)
        if d.exec() != QDialog.Accepted:
            return None
        self.cfg.setValue("relatorio/dados", json.dumps({k: v for k, v in d.dados().items() if k != "normas"},
                                                        ensure_ascii=False))
        return self.gerar_relatorio(d.saidas(), d.combos(), d.vistas(), d.dados())

    def cores_linhas(self, preencher=None):
        """Cores das linhas/perfis na vista do modelo (por perfil, por material ou única), gravadas no modelo.
        preencher(diálogo) → True/False: testes (sem exec). Não descarta resultados (só aparência)."""
        from interface.cores_ui import DialogoCores
        if not self.proj:
            return None
        d = DialogoCores(self, self.proj.sap)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        if preencher is not None and d.result() != QDialog.Accepted:
            d.aplicar()
        self.modificado = True
        if self.cb_vista.findText("Modelo (seções)") >= 0:           # as cores aparecem na vista do modelo
            self.cb_vista.setCurrentText("Modelo (seções)")
        self.desenhar()
        from nucleo.cores_modelo import MODOS, modo
        self.log(f"Cores das linhas: {MODOS[modo(self.proj.sap)].lower()}")
        return d

    def tabelas_resultados(self) -> list:
        """Tabelas no formato do SAP2000 para as rodadas da análise escolhida (e a verificação da norma, se feita)."""
        from nucleo import tabelas_sap
        if not self.proj:
            return []
        a = self.cb_analise.currentData()
        rods = [r for (c, an), r in PR.em_ordem(self.proj) if an == a] or list(self.proj.rodadas.values())
        lim = float(self._dados_relatorio().get("limite_flecha", 360.0) or 360.0)
        from nucleo.unidades import converter_tabela
        return [converter_tabela(t, getattr(self, "grafico", None))          # nas unidades escolhidas (canto da janela)
                for t in tabelas_sap.todas(self.proj, rods, getattr(self, "aisc", None), lim)
                + self.tabelas_fadiga_icamento()]

    def _log_cintas(self, rods: list) -> list[str]:
        """Depois de rodar: tração máxima e cinta recomendada de cada link-cinta e o chumbador especificado de cada
        apoio com chumbador (nucleo/chumbadores), pela envoltória da análise, no log."""
        from nucleo import chumbadores as CH, cintas as CI
        if not self.proj or not rods:
            return []
        a = rods[0].analise
        todas = [r for (_, an), r in PR.em_ordem(self.proj) if an == a]
        linhas = CI.linhas_log(self.proj, todas, getattr(self, "grafico", None)) if CI.cintas(self.proj.sap) else []
        if getattr(self.proj.sap, "chumbadores", None):
            try:
                linhas += CH.linhas_log(self.proj, todas)
            except (ValueError, KeyError) as e:
                linhas.append(f"Chumbadores: não verificados — {e}")
        from nucleo.lingas_res import linhas_log as _log_lingas       # lingas: tração máx., frouxa, WLL (22/dez)
        linhas += _log_lingas(self.proj, todas)
        from nucleo.sapatas import linhas_log as _log_sapatas          # sapatas: razão e combinação (22/dez)
        linhas += _log_sapatas(self.proj, todas)
        for t in linhas:
            self.log(t)
        return linhas

    def mostrar_tabelas(self):
        """Botão Tabelas (Ctrl+T): como o Display › Show Tables do SAP2000."""
        if not self.proj or not self.proj.rodadas:
            QMessageBox.information(self, "Tabelas", "Rode a análise primeiro (F5) — as tabelas mostram os resultados.")
            return None
        from interface.tabelas_ui import DialogoTabelas
        d = DialogoTabelas(self, self.tabelas_resultados(), self.proj.pasta_trabalho)
        self._dlg_tabelas = d
        d.show()
        return d

    def _dados_relatorio(self) -> dict:
        """Capa da última memória (QSettings), para não redigitar nº, cliente, autores…"""
        try:
            return json.loads(self.cfg.value("relatorio/dados", "") or "{}")
        except (TypeError, ValueError):
            return {}

    def gerar_relatorio(self, saidas: dict, combos: list[str], vistas: list[str], dados: dict | None = None) -> dict:
        """saidas = {"word"|"smath"|"pptx": caminho}; dados = capa da memória (nucleo/memoria_mc.PADRAO_DADOS) e
        "verificar" (rodar a verificação pela norma se ainda não rodou). Devolve {formato: arquivo gerado}."""
        from nucleo import cache_disco as CD, memoria_mc, relatorio_analise as R
        analise = self.cb_analise.currentData()
        dados = dict(dados or {})
        ativou = CD.pasta(self.proj) is None              # o que não mudou vem do disco (20/dez)
        if ativou:
            CD.ativar(self.proj, CD.pasta_padrao(next(iter(saidas.values()))))
        CD.uso(self.proj, zerar=True)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        aisc_antes, varias = getattr(self, "aisc", None), False
        from contextlib import ExitStack
        pilha = ExitStack()                               # várias normas: o modelo volta intacto no fim
        try:
            from interface.janela import plotter_lote as PL
            pilha.enter_context(PL.lote(self))            # figuras do Word e do PowerPoint: um plotter por tamanho
            from nucleo import legenda_cache as LC
            pilha.enter_context(LC.ativa(CD.pasta(self.proj)))   # escalas de cores iguais: do cache (r26)
            varias = self._verificar_normas(dados, pilha, saidas, analise)   # normas do relatório (21/dez)
            if dados.get("verificar") and not getattr(self, "aisc", None) and "word" in saidas \
                    and R.tem(dados.get("conteudo"), "desloc"):
                self._servico_antes(dados)                # ELS no modelo antes: a chave do cache é a do modelo final
            if dados.pop("verificar", False) and not getattr(self, "aisc", None):   # Word, PowerPoint e SMath
                self.aisc = self.proj.verificar_aisc("1a", True, self.cb_motor.currentData())
            cont = dados.get("conteudo")
            from nucleo.memoria_calculo import opcoes as OP
            for k, v in (("abrac_res", "abracadeiras"), ("fadiga_res", "fadiga"), ("icamento_res", "icamento")):
                dados.setdefault(k, getattr(self, k, None) if OP.verif(dados, v) else None)   # diagnóstico e tabelas
            aisc = (getattr(self, "aisc", None) or None) if R.tem(cont, "verificacao") else None
            if not OP.verif(dados, "barras"):                 # verificação das barras desligada (21/dez)
                aisc = None
            res = R.resumos(self.proj, combos, analise)
            imagens, figuras = [], {}
            if "word" in saidas or "pptx" in saidas:
                pasta = Path(next(iter(saidas.values()))).parent / "imagens"
                pasta.mkdir(parents=True, exist_ok=True)
                if "word" in saidas:
                    serv = self._garantir_servico(dados, analise) if R.tem(cont, "desloc") else []
                    pilha.enter_context(CD.congelado(self.proj))   # modelo fixo até o fim: hash 1× (não 1×/figura)
                    figuras = self.imagens_memoria(pasta, combos, vistas, servico=serv,
                                                   deformada=bool(dados.get("deformada_fig")),
                                                   razao_limite=float(dados.get("razao_rotulo") or 0.80))
            pilha.enter_context(CD.congelado(self.proj))          # sem Word: daqui (rodada 11 de tempo)
            # fotos de cada análise em 4 ângulos: no PowerPoint, no Word (Apêndice B) e no SMath
            pasta_an = Path(next(iter(saidas.values()))).parent / "imagens"
            analises = self.imagens_pptx(pasta_an, combos, vistas) if vistas else []
            feitos = {}
            if "word" in saidas:
                feitos["word"] = memoria_mc.gerar(self.proj, saidas["word"], res, figuras,
                                                  aisc, dados, analise,
                                                  analises=analises)
            if "smath" in saidas:
                feitos["smath"] = R.gerar_smath(self.proj, saidas["smath"], res, aisc=aisc, analises=analises,
                                                passo=dados.get("passo", "pior"), dados=dados)
            if "pptx" in saidas:
                feitos["pptx"] = R.gerar_pptx(self.proj, saidas["pptx"], res, imagens, aisc=aisc, analises=analises,
                                              passo=dados.get("passo", "pior"), dados=dados)
        finally:
            pilha.close()
            from nucleo import png_fundo as PF
            PF.soltar_bytes()                             # PNG guardados para o Word (r26)
            if varias:
                self.aisc = aisc_antes                    # a tela continua com a verificação de antes
            QApplication.restoreOverrideCursor()
            u = CD.uso(self.proj)
            self.log(f"Memória: reaproveitado do cache ({CD.pasta(self.proj)}): {u.get('figuras', 0)} figura(s), "
                     f"{u.get('rodadas', 0)} rodada(s), {u.get('verificacao', 0)} verificação(ões)")
            if ativou:
                CD.desativar(self.proj)
        for k, a in feitos.items():
            self.log(f"Relatório {k}: {a}")
        return feitos

    def _verificar_normas(self, dados: dict, pilha, saidas: dict, analise) -> bool:
        """Normas marcadas no relatório diferentes da do modelo: verifica por cada uma (nucleo.comparacao, o mesmo
        do Comparar normas) e põe o resultado em dados["normas_res"]; a 1ª vira a verificação do relatório."""
        from nucleo import relatorio_analise as R
        from nucleo.memoria_calculo import opcoes as OP
        from nucleo.normas import norma_do_modelo
        normas = dados.pop("normas", None) or []
        if (not normas or normas == [norma_do_modelo(self.proj.sap)] or not R.tem(dados.get("conteudo"), "verificacao")
                or not OP.verif(dados, "barras")):
            return False
        from nucleo.comparacao import modelo_intacto, verificar_normas
        if "word" in saidas and R.tem(dados.get("conteudo"), "desloc"):
            self._garantir_servico(dados, analise)        # ELS do Anexo C ficam no modelo (como com uma norma)
        pilha.enter_context(modelo_intacto(self.proj))    # combinações das normas só durante o relatório
        cmp = verificar_normas(self.proj, normas, "1a", self.cb_motor.currentData(), "norma")
        self.comparacao = cmp
        for t in cmp["parecer"]:
            self.log(t)
        self.aisc = cmp["normas"][normas[0]]["barras"]
        dados["normas_res"] = cmp
        return True

    def _garantir_servico(self, dados: dict, analise) -> list[str]:
        """Critério de flecha do Anexo C: sem combinações de serviço ("Deflection") no modelo, cria as de fatores
        1,0 (ELS-01…, nucleo/memoria_calculo/flecha_els) e roda; devolve os nomes."""
        from nucleo.memoria_calculo import flecha_els as FE, flecha_secao as FS
        if FS.criterio(dados) != "anexo_c":
            return []
        self._criar_servico()
        rods, _ = FE.rodadas_servico(self.proj, analise or "1a")
        return list(rods)

    def _criar_servico(self) -> dict:
        """Combinações de serviço de fatores 1,0 (ELS-01…) no modelo, se ele não tem nenhuma; {nome: casos}."""
        from nucleo.memoria_calculo import flecha_els as FE
        m = self.proj.sap
        if FE.combos_servico(m):
            return {}
        novas = {c: k for c, k in FE.gerar_servico(m.padroes, m.combos).items() if c not in m.combos}
        for c, casos in novas.items():
            m.combos[c] = {"tipo": "Linear Add", "aco": FE.SERVICO, "casos": casos}
        if novas:
            self._lista_combos()
            self.modificado = True
            self.log(f"Combinações de serviço criadas (fatores 1,0): {', '.join(novas)}")
        return novas

    def _servico_antes(self, dados: dict) -> None:
        """Rodada 13 de tempo: as ELS do Anexo C entram no modelo ANTES da verificação pela norma da memória — antes
        entravam depois, e a memória seguinte (modelo salvo com as ELS) não achava no cache a verificação nem as
        rodadas (chave do modelo sem as ELS): no andaime grande com o OpenSees eram mais de 4 min de novo. Só quando
        as ELS não mudam as combinações verificadas (combos_aco: sem nenhuma "Strength" no modelo seriam todas)."""
        from nucleo.memoria_calculo import flecha_secao as FS
        if FS.criterio(dados) != "anexo_c":
            return
        todas = self.proj.combos
        if any(d.get("aco") == "Strength" and k in todas for k, d in self.proj.sap.combos.items()):
            self._criar_servico()                         # sem "Strength", combos_aco = todas: as ELS entram depois

    def gerar_memoria(self, saida: str | None = None):
        if not self.proj:
            return
        if not saida:
            saida, _ = QFileDialog.getSaveFileName(self, "Memória de cálculo",
                                                   str(self.proj.pasta_trabalho / "memoria.docx"), "Word (*.docx)")
        if saida:
            from nucleo import memoria         # python-docx só quando gera (abertura mais rápida)
            memoria.gerar(self.proj, saida, self.aisc, self.figuras)
            self.log(f"Memória gravada: {saida}")
