"""Relatório, tabelas, imagens para PPTX/memória e memória de cálculo."""
from __future__ import annotations
import json
from pathlib import Path
import pyvista as pv
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox
from interface.janela.constantes import VISTAS


TAM_ROTULO_FIG = 30           # px no PNG de 1600 px que vai a 15,5 cm no Word ≈ 9 pt


class RelatorioMixin:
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
        rods = [r for (c, an), r in sorted(self.proj.rodadas.items()) if an == a] or list(self.proj.rodadas.values())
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
        todas = [r for (_, an), r in self.proj.rodadas.items() if an == a]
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

    def imagem_analise(self, arq, combo: str, vista: str, tamanho=(1600, 1000), camera: str | None = None,
                       marcar: dict | None = None, limpa: bool = False, escala_def: float | None = None,
                       razao_limite: float | None = None, setas_memoria: bool = False, nos_apoio: bool = False,
                       caixa: tuple | None = None, chumbadores: bool = False, metade: dict | None = None) -> str:
        """PNG da vista 3D (tema claro) mostrando `vista` da combinação `combo`, sem mexer na tela. camera = "iso" |
        "xy" | "xz" | "yz" | "isometrica" | "perspectiva" (None = a da tela); marcar = {"rotulos"|"apoios"|"perfis"|
        "valores": bool} só nesta imagem; escala_def = escala da deformada só nesta imagem (0 = geometria indeformada,
        colorida pelo deslocamento; None = a da tela); razao_limite = na vista da razão, rótulo "barra: razão" só nas
        barras acima dele (as 5 maiores se nenhuma; self._rotulos_razao); setas_memoria = forças concentradas em
        destaque (vermelho, grossas, "Q = … kN", marca no nó); nos_apoio = número dos nós com apoio (figura das
        reações, 20/dez); caixa = enquadrar só essa região (vista ampliada); chumbadores = rótulo do
        chumbador nos apoios (só numa figura da memória, 21/dez: nas demais poluía o desenho); metade = numerar
        só os números pares ou ímpares (nucleo/figura_metades). limpa = sem cabeçalho, sem legenda e sem
        nome da vista: o texto do cabeçalho
        e os dados da legenda ficam em self.ultima_imagem (o PowerPoint os põe como texto e formas editáveis)."""
        antes = (self.cb_combo.currentText(), self.cb_vista.currentText())
        cks = {k: getattr(self, f"ck_{k}") for k in (marcar or {})}
        ck_antes = {k: ck.isChecked() for k, ck in cks.items()}
        for cb, t in ((self.cb_combo, combo), (self.cb_vista, vista)):
            cb.blockSignals(True)
            cb.setCurrentText(t)
        for k, ck in cks.items():
            ck.blockSignals(True)
            ck.setChecked(bool(marcar[k]))
        self._tema_render = "claro"
        cam_antes = self._camera
        self._limpa_fig = limpa
        self._titulo_fig = "" if limpa else None
        self._legenda_dados = None
        self._cab_fig = ""
        self._fator_fig = escala_def
        self._razao_limite_fig = razao_limite
        self._setas_fig = setas_memoria
        self._chumb_fig = chumbadores
        self._metade_fig = metade
        self._tam_rotulo_fig = TAM_ROTULO_FIG if razao_limite is not None else None
        from interface.janela import cache_figuras as CF      # a mesma figura já desenhada: copia (20/dez)
        ch = CF.chave(self, combo, vista, {"tamanho": tuple(tamanho), "camera": camera, "marcar": marcar,
                                           "limpa": limpa, "escala_def": escala_def, "razao_limite": razao_limite,
                                           "setas": setas_memoria, "nos_apoio": nos_apoio, "caixa": caixa,
                                           "chumbadores": chumbadores, "metade": metade})
        off = None if CF.usar(self, ch, arq) else pv.Plotter(off_screen=True, window_size=tamanho)
        try:
            if off is None:
                return str(arq)
            off.set_background("white")
            self.desenhar(pl=off)
            if nos_apoio:
                self._numeros_apoio(off)
            if camera:
                self.camera(camera, off)
            else:
                self._mesma_camera(off)
            if caixa is not None:
                off.reset_camera(bounds=caixa)
            from interface.janela import legenda_faixa as LF
            self._faixa_fig = LF.separar(off)             # legendas numa faixa, fora do modelo
            off.screenshot(str(arq))
            self.ultima_imagem = {"arquivo": str(arq), "cab": self._cab_fig, "legenda": self._legenda_dados}
            CF.guardar(self, ch, arq)
        finally:
            self._camera = cam_antes
            self._tema_render = None
            self._limpa_fig = False
            self._titulo_fig = None
            self._fator_fig = self._razao_limite_fig = self._tam_rotulo_fig = None
            self._setas_fig = False
            self._chumb_fig = self._metade_fig = None
            if off is not None:
                off.close()
            for cb, t in zip((self.cb_combo, self.cb_vista), antes):
                cb.setCurrentText(t)
                cb.blockSignals(False)
            for k, ck in cks.items():
                ck.setChecked(ck_antes[k])
                ck.blockSignals(False)
        return str(arq)

    def _numeros_apoio(self, pl):
        """Número de cada nó com apoio (algum grau restrito), em destaque, para a tabela de reações."""
        m = self.proj.sap
        nos = sorted(j for j, r in m.restricoes.items() if any(r) and j in m.juntas)
        if nos:
            self._rotulos(pl, [m.juntas[j] for j in nos], [f"Nó {j}" for j in nos], cor="#b71c1c",
                          tam=TAM_ROTULO_FIG, fora=True)

    def imagens_pptx(self, pasta, combos: list[str], vistas: list[str]) -> list[dict]:
        """Imagens do PowerPoint: cada resultado de cada combinação de 4 ângulos (superior, frontal, perspectiva,
        isométrica), sem cabeçalho nem legenda na imagem — o texto e a escala de cores vão como peças editáveis."""
        from nucleo.pptx_analises import ANGULOS, TAMANHO_IMAGEM, aparar_margens
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        out = []
        for c in combos:
            for v in vistas:
                vis, info = [], {}
                for cam, nome in ANGULOS:
                    arq = pasta / f"{self.proj._seguro(c)} - {self.proj._seguro(v)} - {nome}.png"
                    self.imagem_analise(arq, c, v, TAMANHO_IMAGEM, cam, limpa=True, escala_def=0.0)   # indeformada
                    aparar_margens(arq)
                    vis.append((nome, str(arq)))
                    info = self.ultima_imagem
                out.append({"titulo": f"{c} — {v}", "cab": info.get("cab", ""), "vistas": vis,
                            "legenda": info.get("legenda")})
        return out

    def imagens_memoria(self, pasta, combos: list[str], vistas: list[str], deformada: bool = False,
                        razao_limite: float = 0.80, servico: list[str] | None = None) -> dict:
        """Figuras da memória de cálculo (nucleo/memoria_mc): modelo em 3 vistas, apoios, numeração, cargas de cada
        padrão, razão pela norma e cada vista escolhida em cada combinação. {chave: arquivo}. Resultados na geometria
        indeformada, só com as cores (20/dez); deformada=True usa a escala da tela. Razão: rótulo "barra: razão"
        acima de razao_limite; servico = combinações de serviço (figura "servico:<combo>")."""
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        fig = {}
        base = combos[0] if combos else self.cb_combo.currentText()

        def img(chave, combo, vista, **kw):
            arq = pasta / f"{self.proj._seguro(chave.replace(':', ' - '))}.png"
            fig[chave] = self.imagem_analise(arq, combo, vista, **kw)

        img("iso", base, "Modelo (seções)", camera="iso")
        img("planta", base, "Modelo (seções)", camera="xy")
        img("elevacao", base, "Modelo (seções)", camera="xz")
        img("secoes", base, "Modelo (seções)", camera="iso", marcar={"perfis": True})
        img("apoios", base, "Modelo (seções)", camera="iso", marcar={"apoios": True})
        if getattr(self.proj.sap, "chumbadores", None):           # figura única com o chumbador de cada apoio
            img("chumbadores", base, "Modelo (seções)", camera="iso", marcar={"apoios": True}, chumbadores=True)
        img("numeracao", base, "Modelo (seções)", camera="iso", marcar={"rotulos": True})
        from nucleo.figura_metades import metades
        for k, mt in enumerate(metades(self.proj.sap), 1):    # identificação: pares numa figura, ímpares na outra
            img(f"numeracao_{k}", base, "Modelo (seções)", camera=mt["camera"], marcar={"rotulos": True}, metade=mt)
        img("reacoes", base, "Modelo (seções)", camera="iso", marcar={"apoios": True}, nos_apoio=True)
        from nucleo.icamento_geo import gancho_do_esboco
        from nucleo.pptx_analises import aparar_margens
        if gancho_do_esboco(self.proj.sap) is not None:   # esboço "Içamento": lingas, ângulos e CG (18/dez)
            self._ic_fig = True
            try:
                img("icamento", base, "Modelo (seções)", camera="iso")
            finally:
                self._ic_fig = False
        nomes = {self.cb_combo.itemText(k) for k in range(self.cb_combo.count())}
        for p, pad in self.proj.sap.padroes.items():
            if p in nomes and (pad.nos or pad.barras or pad.pontos or pad.peso_proprio):
                img(f"cargas:{p}", p, "Cargas", camera="iso", marcar={"valores": True}, setas_memoria=True)
                if Path(fig[f"cargas:{p}"]).exists():
                    aparar_margens(fig[f"cargas:{p}"])             # recorte rente ao modelo
        if getattr(self, "aisc", None):
            img("razao", base, "Razão (norma)", camera="iso", razao_limite=razao_limite)
            from nucleo.memoria_calculo.razao_rotulos import regiao_ampliada, rotuladas
            cx = regiao_ampliada(self.proj.sap, [f for f, _ in rotuladas(self.aisc, razao_limite)])
            if cx is not None:                            # rótulos juntos numa região: vista ampliada (20/dez)
                img("razao_zoom", base, "Razão (norma)", camera="iso", razao_limite=razao_limite, caixa=cx)
        for c in servico or []:
            if c in nomes:
                img(f"servico:{c}", c, "Deformada", camera="iso", escala_def=0.0)
        for c in combos:
            for v in vistas:
                img(f"{v}:{c}", c, v, camera="iso", escala_def=None if deformada else 0.0)
        return fig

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
            varias = self._verificar_normas(dados, pilha, saidas, analise)   # normas do relatório (21/dez)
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
        m = self.proj.sap
        if not FE.combos_servico(m):
            novas = {c: k for c, k in FE.gerar_servico(m.padroes, m.combos).items() if c not in m.combos}
            for c, casos in novas.items():
                m.combos[c] = {"tipo": "Linear Add", "aco": FE.SERVICO, "casos": casos}
            if novas:
                self._lista_combos()
                self.modificado = True
                self.log(f"Combinações de serviço criadas (fatores 1,0): {', '.join(novas)}")
        rods, _ = FE.rodadas_servico(self.proj, analise or "1a")
        return list(rods)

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
