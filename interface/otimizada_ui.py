"""Janela da Análise otimizada (aba 6, botão depois do Analisar — pedido de 22/dez: "abre uma janela que mostra todos
os perfis e modelos que o usuário escolheu; ele roda várias versões tentando achar qual perfil, altura é mais
otimizada; escolhe as normas e o fator — quero 0,8 de todas as normas — e o que deseja alterar").

Aba "Variáveis e faixas": as variáveis do modelo (nucleo/otimizacao/variaveis) agrupadas por treliça/membro/seções,
cada uma com a caixa de variar, o passo (cotas) ou a ordem/série (perfis) e a barra de faixa (interface/
otimizada_faixa); normas, fator, motor e combinações; o total de rodadas (produto) com aviso e limite.
Aba "Resultados": tabela ordenável (interface/otimizada_resultados) e gráfico com a lista "Gráfico:" (interface/
otimizada_grafico: massa × razão, o padrão, e as opções em linha na ordem da faixa); Adotar a variante no modelo
(interface/otimizada_adotar: botão com o nome da escolhida, clique no gráfico, duplo clique na tabela; Ctrl+Z pela
janela principal) e Gerar relatório comparativo (nucleo/otimizacao/relatorio, nos formatos do Salvar resultados como).
As variantes rodam numa linha de fundo (interface/otimizada_rodador) com barra de progresso, tempo restante e
Cancelar."""
from __future__ import annotations

import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QSplitter,
                               QTabWidget, QVBoxLayout, QWidget)

from interface.otimizada_adotar import AdotarMixin
from interface.otimizada_faixa import LinhaVariavel
from interface.otimizada_execucao import ExecucaoOtimizadaMixin, _foto  # noqa: F401 (r52: _foto reexportado)
from interface.otimizada_grafico import GraficoOtim
from interface.otimizada_resultados import TabelaResultados
from nucleo.otimizacao import grafico as GR
from nucleo.otimizacao import faixas as F
from nucleo.otimizacao import variaveis as V


class DialogoOtimizada(AdotarMixin, ExecucaoOtimizadaMixin, QDialog):
    def __init__(self, pai, proj, aplicar=None, cfg=None, motor: str | None = None):
        """aplicar(variaveis, valores) → texto: põe a variante no modelo do usuário (a janela guarda o Ctrl+Z)."""
        super().__init__(pai)
        self.setWindowTitle("Análise otimizada")
        self.setWindowFlag(Qt.Window, True)
        self.proj, self._aplicar = proj, aplicar
        self.cfg = cfg if cfg is not None else getattr(pai, "cfg", None)
        self.resultados: list = []
        self.normas_rodadas: list = []
        self.fator_rodado = 0.8
        self._th = self._rod = None
        self._aplicou = False
        self.variaveis_rodadas, self.faixas_rodadas, self.valores_rodados = [], {}, {}
        v = QVBoxLayout(self)
        self.abas = QTabWidget()
        self.abas.addTab(self._aba_variaveis(motor), "1 Variáveis e faixas")
        self.abas.addTab(self._aba_resultados(), "2 Resultados")
        v.addWidget(self.abas, 1)
        self.resize(1100, 720)
        from interface.dica_campos import instalar
        instalar(self)
        self._atualizar_total()

    # ---- aba 1 ----------------------------------------------------------------------------------------------------
    def _aba_variaveis(self, motor) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        lb = QLabel("Marque o que pode variar e arraste a barra de cada um: a alça da esquerda dá quantos valores "
                    "abaixo do atual, a da direita quantos acima. Cada combinação vira uma cópia do modelo, "
                    "analisada e verificada pelas normas marcadas — o seu modelo só muda em \"Adotar no modelo\".")
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.area, 1)
        self._montar_linhas()
        v.addWidget(self._caixa_normas(motor))
        self.lb_total = QLabel("")
        self.lb_total.setWordWrap(True)
        v.addWidget(self.lb_total)
        h = QHBoxLayout()
        self.bt_rodar = QPushButton("Analisar variantes")
        self.bt_rodar.setToolTip("Roda todas as combinações marcadas (cópias do modelo) e mostra a comparação")
        self.bt_rodar.clicked.connect(lambda: self.rodar())
        self.bt_cancelar = QPushButton("Cancelar")
        self.bt_cancelar.setToolTip("Para depois da variante que está rodando (as prontas ficam na tabela)")
        self.bt_cancelar.setEnabled(False)
        self.bt_cancelar.clicked.connect(self.cancelar)
        self.barra = QProgressBar()
        self.barra.setFormat("%v de %m")
        self.lb_eta = QLabel("")
        for x in (self.bt_rodar, self.bt_cancelar):
            h.addWidget(x)
        h.addWidget(self.barra, 1)
        h.addWidget(self.lb_eta)
        v.addLayout(h)
        return w

    def _montar_linhas(self, marcadas: set | None = None):
        self.variaveis = V.descobrir(self.proj.sap)
        for ln in getattr(self, "linhas", []):
            ln.deleteLater()
        self.linhas: list[LinhaVariavel] = []
        corpo = QWidget()
        cv = QVBoxLayout(corpo)
        grupos: dict = {}
        for var in self.variaveis:
            grupos.setdefault(var["grupo"], []).append(var)
        if not self.variaveis:
            cv.addWidget(QLabel("O modelo não tem barras com perfil nem treliça para variar."))
        for g, vs in grupos.items():
            gb = QGroupBox(g)
            gv = QGridLayout(gb)
            for c, t in enumerate(LinhaVariavel.CABECALHO):
                lb = QLabel(t)
                lb.setStyleSheet("font-weight: bold;")
                gv.addWidget(lb, 0, c)
            gv.setColumnStretch(3, 1)
            for r, var in enumerate(vs, 1):
                ln = LinhaVariavel(var, parent=self)
                ln.ck.setChecked(bool(marcadas and var["chave"] in marcadas))
                ln.mudou.connect(self._atualizar_total)
                for c, w in enumerate(ln.celulas()):
                    gv.addWidget(w, r, c)
                self.linhas.append(ln)
            cv.addWidget(gb)
        cv.addStretch(1)
        self.area.setWidget(corpo)

    def _caixa_normas(self, motor) -> QGroupBox:
        from nucleo.normas import NORMAS, norma_do_modelo
        from nucleo.projeto import motores_instalados
        gb = QGroupBox("Normas e critério")
        h = QHBoxLayout(gb)
        g = QGridLayout()
        salvas = self._cfg_json("otimizada/normas") or [norma_do_modelo(self.proj.sap)]
        self.ck_normas = {}
        for k, n in enumerate(NORMAS):
            ck = QCheckBox(n)
            ck.setToolTip(NORMAS[n]["titulo"])
            ck.setChecked(n in salvas)
            ck.toggled.connect(lambda _: self._atualizar_total())
            g.addWidget(ck, k // 4, k % 4)
            self.ck_normas[n] = ck
        h.addLayout(g, 3)
        f = QFormLayout()
        self.sp_fator = QDoubleSpinBox()
        self.sp_fator.setRange(0.10, 2.00)
        self.sp_fator.setSingleStep(0.05)
        self.sp_fator.setDecimals(2)
        self.sp_fator.setValue(float(self._cfg("otimizada/fator", 0.8)))
        self.sp_fator.setToolTip("Razão máxima aceita em TODAS as normas marcadas (ex.: 0,80 = sobra de 20 %)")
        f.addRow("Fator de utilização máximo", self.sp_fator)
        self.cb_motor = QComboBox()
        for k, t in motores_instalados().items():
            self.cb_motor.addItem(t, k)
        i = self.cb_motor.findData(self._cfg("otimizada/motor", "interno"))
        self.cb_motor.setCurrentIndex(max(0, i))
        self.cb_motor.setToolTip("Motor da análise de cada variante (o interno é o mais rápido para 1ª ordem)")
        f.addRow("Motor da análise", self.cb_motor)
        self.cb_fonte = QComboBox()
        self.cb_fonte.addItem("geradas pela norma", "norma")
        self.cb_fonte.addItem("do modelo (Verificar aço)", "modelo")
        self.cb_fonte.setToolTip("Combinações de cada norma: geradas pelo tipo dos padrões (como o Comparar normas) "
                                 "ou as marcadas no modelo")
        f.addRow("Combinações das normas", self.cb_fonte)
        h.addLayout(f, 2)
        return gb

    # ---- aba 2 ----------------------------------------------------------------------------------------------------
    def _aba_resultados(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.lb_resumo = QLabel("Rode as variantes na aba 1.")
        self.lb_resumo.setWordWrap(True)
        v.addWidget(self.lb_resumo)
        sp = QSplitter(Qt.Vertical)
        self.tabela = TabelaResultados()
        sp.addWidget(self.tabela)
        sp.addWidget(self._caixa_grafico())
        sp.setSizes([340, 280])
        v.addWidget(sp, 1)
        h = QHBoxLayout()
        self.bt_aplicar = QPushButton("Adotar a ótima no modelo")
        self.bt_aplicar.setToolTip("Põe no seu modelo os valores da variante escolhida na tabela ou no gráfico (sem "
                                   "escolha: a ótima) — duplo clique numa linha também adota. Ctrl+Z desfaz.")
        self.bt_aplicar.clicked.connect(lambda: self.aplicar())
        self.ligar_adotar()
        self.bt_relatorio = QPushButton("Gerar relatório comparativo…")
        self.bt_relatorio.setToolTip("O que aumenta e o que diminui em relação ao modelo atual, por norma, com "
                                     "tabelas e gráficos — nos formatos do Salvar resultados como (aba 7): Word, "
                                     "SMath, Excel")
        self.bt_relatorio.clicked.connect(lambda: self.gerar_relatorio())
        for b in (self.bt_aplicar, self.bt_relatorio):
            b.setEnabled(False)
            h.addWidget(b)
        h.addStretch(1)
        self.lb_aplicado = QLabel("")
        h.addWidget(self.lb_aplicado)
        v.addLayout(h)
        return w

    def _caixa_grafico(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        h = QHBoxLayout()
        h.addWidget(QLabel("Gráfico:"))
        self.cb_grafico = QComboBox()
        for k, t in GR.MODOS.items():
            self.cb_grafico.addItem(t, k)
            self.cb_grafico.setItemData(self.cb_grafico.count() - 1, GR.DICA[k], Qt.ToolTipRole)
        self.cb_grafico.setToolTip("O que o gráfico mostra: massa × razão (padrão) ou uma grandeza por variante, "
                                   "na ordem da faixa, com o nome do perfil no eixo. Clique num ponto para escolher a "
                                   "variante na tabela")
        h.addWidget(self.cb_grafico)
        h.addStretch(1)
        v.addLayout(h)
        opc = getattr(self.parent(), "grafico", None)
        self.grafico = GraficoOtim(self.cfg, opc=opc if hasattr(opc, "unidade") else None)
        self.cb_grafico.currentIndexChanged.connect(lambda _: self.grafico.definir_modo(self.cb_grafico.currentData()))
        v.addWidget(self.grafico, 1)
        return w

    # ---- leitura --------------------------------------------------------------------------------------------------
    def _cfg(self, k, padrao):
        return self.cfg.value(k, padrao) if self.cfg is not None else padrao

    def _cfg_json(self, k):
        try:
            return json.loads(self._cfg(k, "") or "null")
        except (TypeError, ValueError):
            return None

    def normas(self) -> list[str]:
        return [n for n, c in self.ck_normas.items() if c.isChecked()]

    def valores_por_variavel(self) -> dict:
        return {ln.var["chave"]: ln.valores() for ln in self.linhas if ln.marcada()}

    def faixas_texto(self) -> dict:
        return {ln.var["chave"]: ln.texto() for ln in self.linhas if ln.marcada()}

    def total(self) -> int:
        return F.total(self.valores_por_variavel())

    def _atualizar_total(self):
        n = self.total()
        cor, extra = "", ""
        if n > F.LIMITE_RODADAS:
            cor, extra = "#c62828", f" — acima do limite: rodam só as primeiras {F.LIMITE_RODADAS}. Diminua as faixas."
        elif n > F.AVISO_RODADAS:
            cor, extra = "#ef6c00", " — vai demorar: diminua as faixas se quiser a resposta mais rápido."
        marc = [ln for ln in self.linhas if ln.marcada()]
        prod = " × ".join(str(len(ln.valores())) for ln in marc) or "só o modelo atual"
        self.lb_total.setText(f"Total: {n} rodada{'s' if n != 1 else ''} ({prod}){extra}")
        self.lb_total.setStyleSheet(f"color: {cor};" if cor else "")
        self.bt_rodar.setEnabled(bool(self.normas()) and self._th is None)

    def closeEvent(self, ev):
        self.cancelar()
        if self._th is not None:                    # espera a norma que está rodando (cancelar é checado entre elas):
            self._th.quit()                         # com timeout, o QThread era destruído rodando e o programa caía
            self._th.wait()
        super().closeEvent(ev)
