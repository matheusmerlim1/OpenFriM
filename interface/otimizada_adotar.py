"""Análise otimizada › Adotar a variante no modelo (pedido de 29/dez: "eu rodo o modelo e ele me mostra qual é o
melhor; tem que ter a opção de eu clicar na linha … um botão de atualizar o modelo para o perfil adotado — ele
ajusta todo o modelo para o perfil que eu escolhi"). O "Aplicar ao modelo" já fazia isso, mas não aparecia:

- o botão diz o que vai acontecer: "Adotar V3 no modelo (W250X38.5)" com a linha escolhida; sem escolha, "Adotar
  a ótima (V2 — …) no modelo"; a linha Atual (o próprio modelo) não se adota;
- clique num ponto do gráfico escolhe a linha da tabela (e o anel do gráfico acompanha a tabela);
- duplo clique numa linha pergunta "Adotar V3 no modelo?" e adota;
- depois: "Modelo atualizado para V3 — rode a análise de novo" (Ctrl+Z na janela principal desfaz).
Parte de DialogoOtimizada (interface/otimizada_ui)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from nucleo.otimizacao import grafico as GR

MAX_ROTULO = 40


class AdotarMixin:
    """Botão Adotar, seleção pelo gráfico e duplo clique (parte de DialogoOtimizada)."""

    def ligar_adotar(self):
        self.tabela.itemSelectionChanged.connect(self._sel_mudou)
        self.tabela.doubleClicked.connect(lambda ix: self._duplo_clique(ix.row()))
        self.grafico.clicado.connect(self.tabela.selecionar)
        self.bt_aplicar.setEnabled(False)

    def rotulo_variante(self, i: int) -> str:
        """"W250X38.5" (os valores que variam, como no eixo do gráfico), cortado no meio se for longo."""
        t = GR.rotulo(self.resultados[i], self.valores_rodados)
        return t if len(t) <= MAX_ROTULO else t[:MAX_ROTULO // 2 - 1] + "…" + t[-(MAX_ROTULO // 2 - 1):]

    def _selecionada(self) -> int | None:
        rows = self.tabela.selectionModel().selectedRows() if self.tabela.selectionModel() else []
        if not rows:
            return None
        it = self.tabela.item(rows[0].row(), 0)
        return None if it is None else it.data(Qt.UserRole)

    def texto_adotar(self) -> tuple[str, bool]:
        """(texto do botão, habilitado) conforme a linha escolhida."""
        if not self.resultados:
            return "Adotar a ótima no modelo", False
        sel = self._selecionada()
        i = self.tabela.escolhida()
        if i is None:
            return "Adotar a ótima no modelo", False
        r = self.resultados[i]
        if r.get("erro"):
            return f"{r['nome']} falhou — escolha outra variante", False
        if i == 0 and not self._aplicou:
            return "Atual é o modelo de hoje", False
        if sel is None:
            return f"Adotar a ótima ({r['nome']} — {self.rotulo_variante(i)}) no modelo", True
        return f"Adotar {r['nome']} no modelo ({self.rotulo_variante(i)})", True

    def _sel_mudou(self):
        txt, ok = self.texto_adotar()
        self.bt_aplicar.setText(txt)
        self.bt_aplicar.setEnabled(ok and self._aplicar is not None)
        self.grafico.selecionar(self._selecionada())

    def perguntar(self, texto: str) -> bool:
        """Confirmação do duplo clique (os testes clicam no Sim da caixa, como o usuário)."""
        r = QMessageBox.question(self, "Análise otimizada", texto, QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        return r == QMessageBox.Yes

    def _duplo_clique(self, row: int):
        it = self.tabela.item(row, 0)
        if it is None or self._aplicar is None:
            return None
        i = it.data(Qt.UserRole)
        r = self.resultados[i]
        if r.get("erro") or (i == 0 and not self._aplicou):
            return None
        if not self.perguntar(f"Adotar {r['nome']} no modelo? ({self.rotulo_variante(i)})"):
            return None
        return self.aplicar(i)

    def aplicar(self, i: int | None = None) -> str | None:
        """Adota a variante `i` (padrão: a escolhida na tabela; sem escolha, a ótima) no modelo do usuário."""
        i = self.tabela.escolhida() if i is None else i
        if i is None or not self.resultados or self._aplicar is None:
            return None
        r = self.resultados[i]
        if i == 0 and not self._aplicou:
            self.lb_aplicado.setText("A variante Atual é o próprio modelo — nada a adotar.")
            return None
        txt = self._aplicar(self.variaveis_rodadas, r["valores"])
        self._aplicou = True
        marcadas = {ln.var["chave"] for ln in self.linhas if ln.marcada()}
        self._montar_linhas(marcadas)                         # os valores atuais agora são os da variante
        self._atualizar_total()
        self.lb_aplicado.setText(f"Modelo atualizado para {r['nome']} — rode a análise de novo (Ctrl+Z desfaz).")
        self.lb_aplicado.setStyleSheet("color: #2e7d32; font-weight: bold;")
        self._sel_mudou()
        return txt
