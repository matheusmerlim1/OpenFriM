"""Documento de origem (parte de Janela): o modelo feito de um arquivo do SOLIDWORKS (ou IGES) guarda o documento;
ao abrir, se ele mudou, pergunta se atualiza a análise — refaz as barras do documento e leva apoios, cargas e
combinações (nucleo.origem.atualizar)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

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

    def verificar_origem(self, responder=None) -> bool:
        """Chamado ao abrir o modelo. responder(lista) → bool (testes, sem diálogo). True = vai atualizar."""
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
        if responder is not None:
            sim = responder(mud)
        else:
            sim = QMessageBox.question(
                self, "Documento de origem alterado",
                f"O documento de onde esta análise foi gerada mudou depois dela:\n{texto}\n\n"
                "Atualizar a análise com o documento novo? (as barras são refeitas; apoios, cargas e combinações "
                "são levados pela posição)") == QMessageBox.Yes
        if sim:
            self.atualizar_da_origem()
        return sim

    def atualizar_da_origem(self):
        import os
        from nucleo import sw_com, sw_montagem
        o = self.proj.sap.origem
        arq = O.principal(self.proj.sap)
        if o.get("tipo") == "iges":
            return self._origem_lida(None)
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
        if o.get("tipo") == "iges":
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
        avisos = O.atualizar(velho, novo)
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
        self.editor.recarregar()
        self._modelo_mudou()
        self.desenhar(resetar_camera=True)
        return avisos
