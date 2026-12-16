"""Documento de origem (parte de Janela): o modelo feito de um arquivo do SOLIDWORKS, IGES ou SAP2000 guarda o
documento; ao abrir, se ele mudou, pergunta se atualiza o modelo — refaz as barras do documento e, nas barras iguais,
mantém perfil, material, fatores e cargas do usuário; leva apoios, cargas e combinações (nucleo.origem.atualizar).
"Usar perfis do arquivo" (16/dez) atualiza igual, mas as barras iguais ficam com o perfil do documento (fatores,
material e cargas continuam do modelo). "Não" fica guardado: só pergunta de novo quando o arquivo mudar outra vez."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QMessageBox

from nucleo import origem as O


class OrigemMixin:
    """Verifica e atualiza o modelo a partir do documento de origem."""

    def _vertical_y(self, vertical: str | None, perguntar: bool) -> bool:
        """Eixo que aponta para cima no documento do SOLIDWORKS: Y (padrão do SOLIDWORKS) ou Z (template Friplan).
        O OpenFriM tem Z para cima (gravidade em −Z); documento com Y para cima é girado na leitura."""
        if vertical is not None:
            return str(vertical).upper().startswith("Y")
        if not perguntar or QApplication.instance() is None or QApplication.platformName() == "offscreen":    # testes: documentos com Z para cima
            return False
        itens = ["Y — padrão do SOLIDWORKS", "Z — template Friplan"]
        atual = 0 if str(self.cfg.value("sw/vertical", "Y")) == "Y" else 1
        txt = "Qual eixo aponta para cima no documento do SOLIDWORKS?\n(no OpenFriM a vertical é Z, gravidade em −Z)"
        it, ok = QInputDialog.getItem(self, "Eixo vertical do documento", txt, itens, atual, False)
        vy = (it if ok else itens[atual]).startswith("Y")
        self.cfg.setValue("sw/vertical", "Y" if vy else "Z")
        return vy

    def _na_vertical(self, dados: dict, vy) -> dict:
        if not vy:
            return dados
        from nucleo.sw_montagem import vertical_y
        self.log("SOLIDWORKS com Y para cima: modelo girado para Z vertical (gravidade em −Z).")
        return vertical_y(dados)

    def registrar_origem(self, arq, tipo: str, dados: dict | None = None, opcoes: dict | None = None):
        if not arq or not Path(arq).exists() or not self.proj:
            return None
        deps = (dados or {}).get("arquivos", [])
        try:
            o = O.registrar(self.proj.sap, arq, tipo, deps, opcoes)
        except OSError as e:
            self.log(f"Documento de origem não registrado ({e})")
            return None
        self.log(f"Documento de origem guardado no modelo: {Path(arq).name}"
                 + (f" + {len(o['arquivos']) - 1} peça(s)" if len(o["arquivos"]) > 1 else "")
                 + " — ao abrir o modelo, o OpenFriM avisa se ele mudou.")
        return o

    def _chave_recusa(self) -> str:
        import hashlib
        txt = f"{self.proj.arquivo}|{O.principal(self.proj.sap)}"
        return "origem/recusada/" + hashlib.sha1(txt.encode("utf-8")).hexdigest()[:16]

    def _aviso_origem_caixa(self, titulo: str, texto: str):
        """Aviso sem travar a abertura (caixa não modal)."""
        cx = QMessageBox(QMessageBox.Information, titulo, texto, QMessageBox.Ok, self)
        cx.setModal(False)
        cx.show()
        self._aviso_origem = cx
        return cx

    def _sdb_sem_sap(self) -> bool:
        """Documento .sdb e o SAP2000 não está instalado: não dá para reler (avisa e segue com o modelo salvo)."""
        arq = O.principal(self.proj.sap) or ""
        if self.proj.sap.origem.get("tipo") != "sap2000" or not arq.lower().endswith(".sdb"):
            return False
        from nucleo import sap_api
        if sap_api.disponivel():
            return False
        self.log(f"O modelo do SAP2000 {Path(arq).name} mudou, mas o SAP2000 não está instalado nesta máquina — "
                 "o .sdb só é lido por ele. A análise continua com o modelo salvo.")
        self._aviso_origem_caixa("Modelo do SAP2000 alterado",
                                 f"O modelo do SAP2000 de onde esta análise saiu mudou:\n{Path(arq).name}\n\n"
                                 "O SAP2000 não está instalado nesta máquina e o .sdb só é lido por ele.\n"
                                 "A análise continua com o modelo salvo.")
        return True

    def caixa_origem(self, mud) -> QMessageBox:
        """Pergunta ao abrir: o documento de origem mudou — atualizar o modelo? (texto em linhas curtas, com quebra)."""
        lista = "\n".join(f"• {Path(a).name}: {m}" for a, m in mud)
        cx = QMessageBox(QMessageBox.Question, "Arquivo de origem alterado",
                         f"O arquivo de onde este modelo foi gerado mudou depois que ele foi salvo:\n{lista}\n\n"
                         "Deseja atualizar o modelo com o arquivo novo?", QMessageBox.NoButton, self)
        cx.setInformativeText(
            "Sim: as barras são refeitas do arquivo. As que continuam iguais mantêm o perfil, o material, os fatores "
            "(rótulas, ângulo, modificadores…) e as cargas que você atribuiu; apoios, padrões e combinações também "
            "são levados.\n\nUsar perfis do arquivo: igual, mas as barras iguais ficam com o perfil do arquivo "
            "(material, fatores e cargas continuam os do modelo).\n\nManter: o modelo salvo continua como está e esta mudança não é perguntada de novo "
            "(Arquivo › Atualizar do arquivo de origem faz depois, se quiser).")
        cx.sim = cx.addButton("Atualizar o modelo", QMessageBox.AcceptRole)
        cx.perfis = cx.addButton("Usar perfis do arquivo", QMessageBox.AcceptRole)
        cx.nao = cx.addButton("Manter o modelo salvo", QMessageBox.RejectRole)
        cx.setDefaultButton(cx.sim)
        for lb in cx.findChildren(QLabel):
            lb.setWordWrap(True)
        return cx

    def verificar_origem(self, responder=None) -> bool:
        """Chamado ao abrir o modelo. responder(lista) → True, False ou "perfis" (testes, sem diálogo); "perfis" =
        atualizar usando os perfis do arquivo. Devolve True (ou "perfis") se vai atualizar.
        Resposta "não" fica guardada (configurações) com o conteúdo do arquivo: só pergunta de novo se ele mudar."""
        if not self.proj or not getattr(self.proj.sap, "origem", None):
            return False
        mud = O.alterados(self.proj.sap)
        if not mud:
            return False
        texto = "\n".join(f"• {Path(a).name}: {m}" for a, m in mud)
        self.log("Documento de origem mudou: " + "; ".join(f"{Path(a).name} {m}" for a, m in mud))
        if any(m == "não encontrado" for _, m in mud) and Path(O.principal(self.proj.sap)).exists() is False:
            QMessageBox.information(self, "Documento de origem", "O documento de onde este modelo saiu não foi "
                                    f"encontrado:\n{texto}\n\nA análise continua com o modelo salvo.")
            return False
        if self._sdb_sem_sap():
            return False
        ass = O.assinatura(mud)
        if str(self.cfg.value(self._chave_recusa(), "")) == ass:
            self.log("Atualização já recusada para esta versão do arquivo de origem — o modelo salvo continua "
                     "(Arquivo › Atualizar do arquivo de origem faz, se quiser).")
            return False
        if responder is not None:
            sim = responder(mud)
        else:
            cx = self.caixa_origem(mud)
            cx.exec()
            b = cx.clickedButton()
            sim = "perfis" if b is cx.perfis else b is cx.sim
        if sim:
            self.cfg.remove(self._chave_recusa())
            self.atualizar_da_origem(perfis_do_arquivo=sim == "perfis")
        else:
            self.cfg.setValue(self._chave_recusa(), ass)
            self.log("Modelo salvo mantido; esta versão do arquivo de origem não será perguntada de novo.")
        return sim

    def atualizar_origem_perfis_manual(self):
        """Arquivo › Atualizar do arquivo de origem usando os perfis do arquivo."""
        return self.atualizar_origem_manual(perfis_do_arquivo=True)

    def atualizar_origem_manual(self, perfis_do_arquivo: bool = False):
        """Arquivo › Atualizar do arquivo de origem: relê o documento mesmo sem mudança (ou depois de um "não")."""
        if not self.proj or not getattr(self.proj.sap, "origem", None):
            self._aviso_origem_caixa("Arquivo de origem", "Este modelo não foi gerado de um arquivo do SOLIDWORKS, "
                                     "IGES ou SAP2000 — não há arquivo de origem para reler.")
            return None
        arq = O.principal(self.proj.sap)
        if not Path(arq).exists():
            self._aviso_origem_caixa("Arquivo de origem", f"O arquivo de origem não foi encontrado:\n{arq}")
            return None
        if self._sdb_sem_sap():
            return None
        self.cfg.remove(self._chave_recusa())
        return self.atualizar_da_origem(perfis_do_arquivo=perfis_do_arquivo)

    def atualizar_da_origem(self, perfis_do_arquivo: bool = False):
        import os
        self._origem_perfis_arquivo = bool(perfis_do_arquivo)       # lido em _origem_lida (leitura em 2º plano)
        from nucleo import sw_com, sw_montagem
        o = self.proj.sap.origem
        arq = O.principal(self.proj.sap)
        if o.get("tipo") == "iges":
            return self._origem_lida(None)
        if o.get("tipo") == "sap2000":
            from nucleo.conversor_sap import ler_sap
            self.log(f"Relendo o modelo do SAP2000 {Path(arq).name}…")
            self._em_segundo_plano(ler_sap, self._origem_lida, arq)
            return None
        if not sw_com.disponivel():                            # sem SOLIDWORKS: relê o próprio arquivo (16/dez)
            from nucleo.sldprt import sem_sw
            self.log(f"Relendo {Path(arq).name} direto do arquivo (sem SOLIDWORKS; só leitura)…")
            self._em_segundo_plano(sem_sw.ler, self._origem_lida, arq)
            return None
        pid = int(os.environ["OPENFRIM_SW_PID"]) if os.environ.get("OPENFRIM_SW_PID") else None
        self.log(f"Relendo {Path(arq).name} pelo SOLIDWORKS (só leitura)…")
        f = sw_montagem.ler_montagem if arq.lower().endswith(".sldasm") else sw_com.ler_peca
        self._em_segundo_plano(f, self._origem_lida, arq, pid)
        return None

    def _origem_lida(self, dados: dict | None):
        """Modelo refeito do documento + o que o usuário tinha posto (apoios, cargas, combinações…)."""
        from nucleo import leitor_sw, ligar_tubos
        from nucleo.modelador import novo_modelo
        velho = self.proj.sap
        o = dict(velho.origem)
        arq = O.principal(velho)
        tol = float(o.get("opcoes", {}).get("tol", 1.0))
        if o.get("tipo") == "sap2000":
            novo = dados                                   # ModeloSAP relido do .s2k/.$2k/.sdb
            for a in getattr(novo, "avisos", []):
                self.log("Aviso da importação: " + a)
        elif o.get("tipo") == "iges":
            from collections import Counter
            from nucleo.iges import ler_linhas
            from nucleo.modelador import importar_linhas
            novo = novo_modelo()
            sec = Counter(b["secao"] for b in velho.barras.values()).most_common(1)
            for nome in {sec[0][0]} if sec else ():
                novo.secoes[nome] = velho.secoes[nome]
            linhas, _ = ler_linhas(arq)
            importar_linhas(novo, linhas, sec[0][0] if sec else None, tol=tol)
        else:
            novo, _ = leitor_sw.modelo_de_sw(self._na_vertical(dados, o.get("opcoes", {}).get("vertical_y")), tol=tol)
            if o.get("opcoes", {}).get("ligar"):
                ligar_tubos.ligar(novo)
        resumo = {}
        avisos = O.atualizar(velho, novo, resumo=resumo,
                             perfis_do_arquivo=getattr(self, "_origem_perfis_arquivo", False))
        self._origem_perfis_arquivo = False
        if hasattr(velho, "arquivo"):
            novo.arquivo = velho.arquivo
        self.proj.sap = novo
        O.registrar(novo, arq, o.get("tipo", ""), [c["arquivo"] for c in o["arquivos"][1:]], o.get("opcoes"))
        from nucleo.esboco_modelo.adotar import adotar
        adotar(novo, tol)                                  # linhas do documento relido: esboço editável (16/dez)
        self.editor.definir_modelo(novo)
        self.log(f"Análise atualizada com {Path(arq).name}: {len(novo.barras)} barras (antes {len(velho.barras)}); "
                 f"{len(novo.restricoes)} apoios, {len(novo.combos)} combinações levadas.")
        for a in avisos:
            self.log("Aviso (atualização): " + a)
        self.log("Atualização: " + O.texto_resumo(resumo).replace("\n", " "))
        self._aviso_origem_caixa("Modelo atualizado", f"Modelo atualizado com {Path(arq).name}:\n\n"
                                 + O.texto_resumo(resumo) + ("\n\nDetalhes no registro (log)." if avisos else ""))
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar(resetar_camera=True)
        return avisos
