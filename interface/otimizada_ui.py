"""Janela da Análise otimizada (aba 5, botão depois do Analisar — pedido de 22/dez: "abre uma janela que mostra todos
os perfis e modelos que o usuário escolheu; ele roda várias versões tentando achar qual perfil, altura é mais
otimizada; escolhe as normas e o fator — quero 0,8 de todas as normas — e o que deseja alterar").

Aba "Variáveis e faixas": as variáveis do modelo (nucleo/otimizacao/variaveis) agrupadas por treliça/membro/seções,
cada uma com a caixa de variar, o passo (cotas) ou a ordem/série (perfis) e a barra de faixa (interface/
otimizada_faixa); normas, fator, motor e combinações; o total de rodadas (produto) com aviso e limite.
Aba "Resultados": tabela ordenável e gráfico (interface/otimizada_resultados); Aplicar ao modelo (com Ctrl+Z, pela
janela principal) e Gerar relatório comparativo (nucleo/otimizacao/relatorio, nos formatos do Salvar resultados como).
As variantes rodam numa linha de fundo (interface/otimizada_rodador) com barra de progresso, tempo restante e
Cancelar."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QSplitter,
                               QTabWidget, QVBoxLayout, QWidget)

from interface.otimizada_faixa import LinhaVariavel
from interface.otimizada_resultados import GraficoOtim, TabelaResultados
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

class DialogoOtimizada(QDialog):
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
        self.variaveis_rodadas, self.faixas_rodadas = [], {}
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
                    "analisada e verificada pelas normas marcadas — o seu modelo só muda em \"Aplicar ao modelo\".")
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
        self.grafico = GraficoOtim(self.cfg)
        sp.addWidget(self.tabela)
        sp.addWidget(self.grafico)
        sp.setSizes([360, 240])
        v.addWidget(sp, 1)
        h = QHBoxLayout()
        self.bt_aplicar = QPushButton("Aplicar ao modelo")
        self.bt_aplicar.setToolTip("Põe no seu modelo os valores da variante escolhida na tabela (sem escolha: a "
                                   "ótima). Ctrl+Z desfaz.")
        self.bt_aplicar.clicked.connect(lambda: self.aplicar())
        self.bt_relatorio = QPushButton("Gerar relatório comparativo…")
        self.bt_relatorio.setToolTip("O que aumenta e o que diminui em relação ao modelo atual, por norma, com "
                                     "tabelas e gráficos — nos formatos do Salvar resultados como (aba 6): Word, "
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

    def closeEvent(self, ev):
        self.cancelar()
        if self._th is not None:                    # espera a norma que está rodando (cancelar é checado entre elas):
            self._th.quit()                         # com timeout, o QThread era destruído rodando e o programa caía
            self._th.wait()
        super().closeEvent(ev)
