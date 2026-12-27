"""Arquivo: novo, abrir, importar (IGES/SOLIDWORKS), exportar e salvar."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox
from interface.editor import EditorModelo
from nucleo.projeto import Projeto, definir_opensees
from nucleo.sem_gc import sem_gc_em
from interface.janela.dialogo_iges import DialogoIGES
from nucleo import registro_erros as R
from nucleo import pasta_trabalho as PT
from nucleo.esboco_modelo.adotar import adotar
from interface.janela.constantes import VERSAO


FILTROS_SALVAR = "OpenFriM / SAP2000 com os dados do OpenFriM (*.$2k);;SAP2000 — só o modelo (*.s2k);;SOLIDWORKS — peça soldada (*.sldprt)"


class ArquivoMixin:
    """Arquivo: novo, abrir, importar (IGES/SOLIDWORKS), exportar e salvar. (parte de Janela)."""

    def log(self, txt: str):
        from nucleo.registro_erros import anotar_acao
        anotar_acao(txt)                                            # contexto do próximo erro registrado
        self.txt_log.appendPlainText(txt)
        self.statusBar().showMessage(txt.splitlines()[0] if txt else "", 30000)   # última mensagem numa linha

    def _titulo(self):
        nome = self.proj.arquivo.name if self.proj else "sem modelo"
        self.setWindowTitle(f"{'*' if self.modificado else ''}{nome} — OpenFriM {VERSAO}")

    # ---- arquivo -----------------------------------------------------------------------------------------------
    def _descartar_ok(self) -> bool:
        if not self.modificado or self.vista.iren is None:
            return True
        from interface.pt import perguntar
        r = perguntar(self, "Modelo alterado", "Salvar as alterações antes?",
                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Save:
            return self.salvar() is not None
        return r == QMessageBox.Discard

    def novo(self, modelo: str = "branco", valores: dict | None = None):
        """Modelo novo em branco ou pronto (nucleo/modelos_prontos: viga, treliça, pórtico, prédio, galpão)."""
        if not self._descartar_ok():
            return
        from nucleo import modelos_prontos as MP
        m = MP.gerar(modelo, valores)
        if m is None:
            self._carregar(Projeto.novo())
            self.editor.abas.setCurrentIndex(2)                # começa pelas seções
            self.log("Modelo novo: defina seções, depois barras (por coordenadas), apoios, cargas e combinações.")
            return
        base = Projeto.novo()
        self._carregar(Projeto(base.arquivo, base.pasta_trabalho, m))
        self.modificado = True
        self._titulo()
        self.log(f"Modelo pronto — {MP.POR_CHAVE[modelo].nome}: {len(m.juntas)} nós, {len(m.barras)} barras, "
                 f"{len(m.restricoes)} apoios, padrões {', '.join(m.padroes)} e combinação COMB1. Rode a análise (F5) "
                 "ou ajuste o que quiser.")

    def novo_assistente(self):
        """Arquivo › Novo (Ctrl+N): escolher em branco ou um modelo pronto, como o New Model do SAP2000."""
        from interface.novo_modelo_ui import DialogoNovo
        if not self._descartar_ok():
            return
        d = DialogoNovo(self, self.cfg.value("novo/ultimo", "branco") or "branco")
        if d.exec() != QDialog.Accepted:
            return
        chave = d.modelo().chave
        self.cfg.setValue("novo/ultimo", chave)
        self.modificado = False                                # já confirmou o descarte acima
        self.novo(chave, d.valores())

    def _pedir_arquivo(self):
        if not self._descartar_ok():
            return
        arq, _ = QFileDialog.getOpenFileName(self, "Modelo do SAP2000 ou do OpenFriM",
                                             self.cfg.value("pasta", ""),
                                             "Modelos (*.$2k *.s2k *.sdb *.sldprt *.sldasm *.igs *.iges);;SAP2000 texto (*.$2k *.s2k);;"
                                             "SAP2000 binário — precisa do SAP2000 instalado (*.sdb);;"
                                             "Peça soldada ou montagem do SOLIDWORKS — precisa do SOLIDWORKS (*.sldprt *.sldasm);;"
                                             "Linhas IGES do SOLIDWORKS (*.igs *.iges)")
        if arq:
            self.abrir(arq)

    def importar_iges(self, arq: str | None = None, secao: str | None = None, grupos: list[int] | None = None,
                      tol: float | None = None) -> list[int]:
        """Linhas de um IGES exportado do SOLIDWORKS → barras. Um diálogo mostra os esboços do arquivo (o usuário
        marca quais são membros estruturais), o perfil e a tolerância de ligação das pontas."""
        from nucleo.iges import ler_linhas
        from nucleo.modelador import catalogo, importar_linhas, secao_catalogo
        if not self.proj:
            self._carregar(Projeto.novo())
        if arq is None:
            arq, _ = QFileDialog.getOpenFileName(self, "Linhas IGES (SOLIDWORKS: Salvar como › IGES, com esboços)",
                                                 self.cfg.value("pasta", ""), "IGES (*.igs *.iges)")
            if not arq:
                return []
        linhas, info = ler_linhas(arq)
        if not linhas:
            QMessageBox.warning(self, "IGES sem linhas",
                                "Nenhuma linha no arquivo. No SOLIDWORKS: Salvar como › IGES › Opções › marque "
                                "'Exportar entidades de esboço' (os esboços dos membros estruturais viram linhas).")
            return []
        if secao is None or grupos is None or tol is None:
            esc = DialogoIGES(self, Path(arq).name, info["grupos"], linhas, self._perfis_disponiveis(),
                              self.editor.cb_secao_nova.currentText())
            if not esc.exec():
                return []
            grupos, secao, tol = esc.resultado()
        sel = sorted({i for g in grupos for i in info["grupos"][g]["linhas"]}) if info["grupos"] else \
            list(range(len(linhas)))
        m = self.proj.sap
        if secao not in m.secoes:
            if secao not in catalogo():
                QMessageBox.warning(self, "Perfil", f"Perfil '{secao}' não existe no modelo nem no catálogo.")
                return []
            m.secoes[secao] = secao_catalogo(secao, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
        novas = importar_linhas(m, [linhas[i] for i in sel], secao, tol=tol)
        from nucleo.esboco import registrar_importadas
        n_esb = registrar_importadas(m, linhas, info["grupos"], set(sel), secao, tol, f"IGES {Path(arq).stem}")
        adotar(m, tol)                                     # cada esboço do IGES vira um esboço editável (16/dez)
        if len(novas) == len(m.barras) and not m.origem:          # modelo feito só do IGES: guarda o documento
            self.registrar_origem(arq, "iges", None, {"tol": tol})
        self.log(f"IGES {Path(arq).name}: {len(sel)} linha(s) de {len(grupos or [])} esboço(s) → {len(novas)} barras "
                 f"({secao}, tolerância {tol:g} mm). {n_esb} linha(s) entraram no esboço: em Esboço › Membro "
                 f"estrutural dá para trocar o perfil de cada linha ou transformar as outras em barra.")
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar(resetar_camera=True)
        return novas

    def _perfis_disponiveis(self) -> list[str]:
        from nucleo.modelador import catalogo
        do_modelo = list(self.proj.sap.secoes) if self.proj else []
        return do_modelo + [p for p in sorted(catalogo(), key=EditorModelo._ordem_perfil) if p not in do_modelo]

    def _pedir_exe(self):
        arq, _ = QFileDialog.getOpenFileName(self, "OpenSees.exe", "", "OpenSees (OpenSees*.exe)")
        if arq:
            definir_opensees(arq)
            self.cfg.setValue("opensees_exe", arq)
            self.log(f"OpenSees: {arq}")
            self.atualizar_motores()

    def _pedir_aster(self):
        from nucleo import motor_code_aster as CA
        arq, _ = QFileDialog.getOpenFileName(self, "run_aster do Code_Aster", "", "run_aster (run_aster* as_run*)")
        if arq:
            CA.definir(arq)
            self.cfg.setValue("code_aster_exe", arq)
            self.log(f"Code_Aster: {arq}")
            self.atualizar_motores()

    def atualizar_motores(self):
        """Refaz a lista do seletor de motor com o que está instalado agora (mantém a escolha se ainda existir)."""
        from nucleo.projeto import motores_instalados
        atual = self.cb_motor.currentData()
        self.cb_motor.blockSignals(True)
        self.cb_motor.clear()
        for k, nome in motores_instalados().items():
            self.cb_motor.addItem(nome, k)
        self.cb_motor.setCurrentIndex(max(0, self.cb_motor.findData(atual)))
        self.cb_motor.blockSignals(False)
        from interface.janela.casca_ribbon import filtrar
        filtrar(self)                                      # em Cascas só o solver interno

    def abrir(self, arquivo: str):
        from PySide6.QtWidgets import QApplication
        if str(arquivo).lower().endswith((".sldprt", ".sldasm")):   # peça soldada/montagem: modelo novo
            return self.importar_sw(self.lembrar_arquivo(arquivo), novo=True)
        if str(arquivo).lower().endswith((".igs", ".iges")):   # linhas IGES: modelo novo com as barras delas
            self.novo()
            return self.importar_iges(self.lembrar_arquivo(arquivo))
        sdb = str(arquivo).lower().endswith(".sdb")
        if sdb:
            self.log("Abrindo o .sdb numa instância própria e oculta do SAP2000 (a sua não é tocada)…")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        prog = self._progresso()                           # barra na barra de estado (17/dez): leitura e montagem
        prog.iniciar(f"Abrindo {Path(arquivo).name}")
        prog.sem_cancelar()
        self._abrindo = True
        try:
            proj = Projeto.abrir(arquivo, progresso=None if sdb else prog.trecho(0.0, 0.55))
        except Exception as e:  # noqa: BLE001
            prog.fim()
            R.anotar("abrir modelo", str(arquivo))
            QMessageBox.critical(self, "Erro ao ler o modelo", str(e))
            return
        finally:
            self._abrindo = False
            if sdb:
                QApplication.restoreOverrideCursor()
        self.lembrar_arquivo(arquivo)                      # recentes (seta do Abrir) e a pasta
        if sdb:                                            # o projeto é gravado em texto ao lado do .sdb
            proj.arquivo = Path(arquivo).with_suffix(".$2k")
            proj.pasta_trabalho = PT.padrao(proj.arquivo)
        try:
            self._carregar(proj, progresso=prog.trecho(0.55, 1.0, so_barra=True))
        finally:
            prog.fim()
        m = proj.sap
        rot = len(m.rotulos.get("juntas", {})) + len(m.rotulos.get("barras", {}))
        self.log(f"Lido do SAP2000: {len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} seções, "
                 f"{len(m.padroes)} padrões, {len(m.casos)} casos, {len(m.combos)} combinações "
                 f"(unidades do arquivo: {m.unidades_origem}; convertidas para N, mm"
                 + (f"; {rot} nome(s) de nó/barra em texto mantidos" if rot else "") + ").")
        from nucleo import origem as O
        externo = not m.origem and (sdb or not O.e_projeto_openfrim(arquivo))
        if externo and not sdb:                            # exportado pelo SAP2000: o projeto fica ao lado (16/dez)
            proj.arquivo = O.arquivo_projeto(arquivo)
            proj.pasta_trabalho = PT.padrao(proj.arquivo)
        if externo:                                        # o arquivo do SAP2000 vira documento de origem
            self.registrar_origem(arquivo, "sap2000")
            self.modificado = True
            self._titulo()
            self.log(f"Salvar (Ctrl+S) grava {proj.arquivo.name}; o arquivo do SAP2000 ({Path(arquivo).name}) não é "
                     "alterado — ao abrir o projeto, o OpenFriM avisa se ele mudou e oferece atualizar o modelo.")
        for a in m.avisos:
            self.log("Aviso da importação: " + a)
        if m.avisos:
            from interface import aviso_nao_modal
            aviso_nao_modal.mostrar(self, "_aviso_importacao", "Importação do SAP2000",
                                    "O modelo foi lido. O que o programa não representa:\n\n• " + "\n• ".join(m.avisos))
        self.verificar_origem(getattr(self, "responder_origem", None))   # documento do SOLIDWORKS/IGES/SAP2000 mudou?

    def exportar_sap(self, arq: str | None = None) -> Path | None:
        """Arquivo para o SAP2000 com perfis, padrões, casos, cargas e combinações: .sdb (gerado pelo SAP2000
        instalado, numa instância própria e oculta) ou .$2k (texto; File › Open no SAP2000)."""
        from PySide6.QtWidgets import QApplication
        from nucleo.modelador import exportar_sap
        from nucleo.sap_api import disponivel
        if not self.proj:
            return None
        if arq is None:
            sug = str(self.proj.arquivo.with_suffix(".sdb" if disponivel() else ".s2k"))
            filtros = ("SAP2000 binário (*.sdb);;SAP2000 texto (*.s2k *.$2k)" if disponivel()
                       else "SAP2000 texto (*.s2k *.$2k)")
            arq, _ = QFileDialog.getSaveFileName(self, "Exportar para o SAP2000", sug, filtros)
            if not arq:
                return None
        sdb = str(arq).lower().endswith(".sdb")
        if sdb:
            self.log("Gerando o .sdb numa instância própria e oculta do SAP2000…")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        try:
            import copy
            p = exportar_sap(self.proj.sap, arq) if sdb else exportar_sap(copy.deepcopy(self.proj.sap), arq)
        except Exception as e:  # noqa: BLE001
            R.anotar("exportar para o SAP2000", str(arq))
            QMessageBox.critical(self, "Erro ao exportar", str(e))
            return None
        finally:
            if sdb:
                QApplication.restoreOverrideCursor()
        m = self.proj.sap
        self.log(f"Exportado para o SAP2000: {p} — {len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} "
                 f"seções (AISC pela biblioteca AISC16M; demais com modificadores que reproduzem o catálogo), "
                 f"{len(m.padroes)} padrões, {len(m.combos)} combinações; sem as tabelas próprias do OpenFriM "
                 "(o SAP2000 abre sem avisos).")
        from nucleo.cintas import aviso_sap
        if aviso_sap(m):                                  # link-cinta → Hook do SAP2000
            self.log("  atenção: " + aviso_sap(m))
        from nucleo.abracadeira_giro import aviso_sap as aviso_abr
        if aviso_abr(m):                                  # abraçadeira que gira: partida e liberada no .$2k
            self.log("  " + aviso_abr(m))
        return p

    def exportar_sw(self, arq: str | None = None) -> None:
        """Peça soldada nativa do SOLIDWORKS (.sldprt): um esboço 3D e um membro estrutural por perfil, com o material
        e o datacard (nucleo.sw_gravar), feita no SOLIDWORKS próprio do OpenFriM, em segundo plano."""
        import copy
        import os
        from nucleo import sw_com, sw_gravar
        if not self.proj:
            return None
        if not sw_com.disponivel():
            QMessageBox.warning(self, "SOLIDWORKS", "O SOLIDWORKS não está instalado nesta máquina.")
            return None
        if arq is None:
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar peça soldada do SOLIDWORKS",
                                                 str(self.proj.arquivo.with_suffix(".SLDPRT")),
                                                 "Peça soldada do SOLIDWORKS (*.sldprt)")
            if not arq:
                return None
        pid = int(os.environ["OPENFRIM_SW_PID"]) if os.environ.get("OPENFRIM_SW_PID") else None
        self.log(f"Gerando {Path(arq).name} no SOLIDWORKS próprio do OpenFriM (área de trabalho virtual separada; o "
                 "seu SOLIDWORKS não é tocado)…")
        self._em_segundo_plano(sw_gravar.gravar_sldprt, self._sw_gravado, copy.deepcopy(self.proj.sap), arq,
                               pid=pid)
        return None

    def _sw_gravado(self, r: dict):
        self.log(f"Peça soldada do SOLIDWORKS salva: {r['arquivo']} — {r['barras']} barra(s) em {r['membros']} "
                 f"membro(s) estrutural(is) ({', '.join(r['perfis'])}); material {r['material'] or '—'}; perfis de "
                 f"soldagem na pasta \"{Path(r['arquivo']).stem} - perfis SOLIDWORKS\".")
        return r

    def receber_arquivo(self, arquivo: str) -> None:
        """Arquivo mandado por outro clique duplo (interface/instancia.py): janela à frente e abre aqui. Chegou no
        meio de outra abertura (a barra processa eventos na leitura): espera ela terminar."""
        if getattr(self, "_abrindo", False):
            from interface.temporizador import depois
            depois(300, self, lambda: self.receber_arquivo(arquivo))
            return
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        if self._descartar_ok():
            self.abrir(arquivo)

    @sem_gc_em                                            # coletor parado na carga (nucleo.sem_gc)
    def _carregar(self, proj: Projeto, progresso=None):
        """Modelo novo na janela: esboço, tabelas, árvore e desenho. progresso(k, n, etapa): só redesenha a barra
        (sem processar eventos: o estado da janela fica pela metade até o fim)."""
        passo = progresso or (lambda k, n, etapa="": None)
        self._rot_desloc, self._rotulos_vista = {}, []           # valores arrastados: do modelo anterior não
        # títulos editados da vista: ficam no modelo (proj.sap.titulos_vista, gravados no projeto — 16/dez)
        self.esb.historico.clear()
        self.esb.refazer.clear()
        if self.esb.ativo or self.esb.membro:              # outro modelo: fecha o esboço sem mexer no novo
            self.esb.ativo = self.esb.membro = False
            self.esb.sel, self.esb.ini, self.esb.plano = [], None, None
            self.canto.mostrar(None)
            self.pilha.setCurrentIndex(0)
        self.proj = proj
        self.aisc, self.figuras, self.barra_sel, self.modificado = {}, [], None, False
        passo(0, 4, "Esboço do modelo")
        adotar(proj.sap)                                   # barras/linhas abertas viram esboço editável (16/dez)
        passo(1, 4, "Tabelas e árvore")
        self.editor.definir_modelo(proj.sap)
        self.destaque = None
        self.fechar_pm(redesenhar=False)
        self.arvore.carregar(proj.sap)
        self._arvore_resultados()
        self._lim_camera = self._limites()
        self._lista_combos()
        from interface.janela.casca_ribbon import sincronizar
        sincronizar(self)                                  # Modelo de análise do arquivo (Barras | Cascas)
        self._info()
        self._titulo()
        passo(2, 4, "Desenhando")
        self.desenhar(resetar_camera=True)
        passo(4, 4, "Pronto")

    def salvar(self, como: bool = False) -> Path | None:
        if not self.proj:
            return None
        arq = None
        if como or (not self.proj.arquivo.exists() and self.proj.arquivo.name == "sem título.$2k"):
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar modelo", str(self.proj.arquivo), FILTROS_SALVAR)
            if not arq:
                return None
            ext = Path(arq).suffix.lower()
            if ext == ".sldprt":                     # cópia para o SOLIDWORKS: o arquivo do projeto continua o .$2k
                return self.exportar_sw(arq)
            if ext in (".s2k", ".sdb"):              # cópia só para o SAP2000 (sem as tabelas do OpenFriM)
                return self.exportar_sap(arq)
        p = self.lembrar_arquivo(self.proj.salvar(arq))
        self.modificado = False
        self._titulo()
        self.log(f"Modelo salvo: {p}  (abre no SAP2000: File › Import › SAP2000 .s2k; para uma cópia só do SAP2000 "
                 "ou uma peça soldada do SOLIDWORKS: Salvar como… › tipo .s2k ou .sldprt)")
        return p
