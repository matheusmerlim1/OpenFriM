"""Editor da figura de utilização (14/dez: "agora faça o editor da figura de utilização"): a figura que vai para o
relatório, na tela como sai no arquivo, para ajustar à mão — arrastar valores (com linha de chamada até a barra),
títulos e nota; duplo clique edita o texto; botão direito oculta um valor ou volta à posição automática; roda = zoom
na vista, arrastar o fundo = mover. Painel ao lado: título da figura, títulos das vistas, nota, legenda da barra de
cores, tamanho (cm), dpi, fonte, espessura das barras, casas decimais, só U ≥ x, sobreposição, barra de cores.
Desfazer (Ctrl+Z), Salvar como (PNG/SVG/PDF) e Usar no relatório (grava e guarda as edições para a próxima vez)."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget)

from nucleo import figura_razao as F
from interface.figura_mouse import MouseFigura

DICA = ("Arraste um valor, um título ou a nota para mudar de lugar · duplo clique edita o texto · botão direito: "
        "ocultar valor / voltar à posição · roda: zoom na vista · arraste o fundo da vista para mover · Ctrl+Z desfaz")


class EditorFigura(QDialog):
    """dados = {'m', 'razoes', 'vistas', 'plano', 'norma', 'metodo', 'combos'}; ao_usar(opcoes, vistas) grava a figura
    do relatório; escolher_vistas() → nova lista de vistas (ou None)."""

    def __init__(self, pai, dados: dict, opcoes: dict | None = None, ao_usar=None, escolher_vistas=None):
        super().__init__(pai)
        self.setWindowTitle("Editor da figura de utilização")
        self.d = dict(dados)
        self.d["vistas"] = [dict(v) for v in (dados.get("vistas") or
                                              F.vistas_padrao(dados["m"], dados["razoes"],
                                                              F.plano_automatico(dados["m"])
                                                              if dados.get("plano", "auto") == "auto" else dados["plano"]))]
        self.op = F.opcoes_completas(opcoes)
        if not self.op["largura_cm"]:
            self.op["largura_cm"] = round((6.2 * len(self.d["vistas"]) + 1.4) * 2.54, 1)
        self.ao_usar, self.escolher_vistas = ao_usar, escolher_vistas
        self.historico: list = []
        self.figura = self.canvas = None
        self._montando = False
        lay = QHBoxLayout(self)
        lay.addWidget(self._painel())
        dir_ = QVBoxLayout()
        self.area = QScrollArea()
        self.area.setWidgetResizable(False)
        self.area.setAlignment(Qt.AlignCenter)
        self.area.setMinimumSize(720, 420)
        dir_.addWidget(self.area, 1)
        dica = QLabel(DICA)
        dica.setWordWrap(True)
        dica.setStyleSheet("color: #666;")
        dir_.addWidget(dica)
        lay.addLayout(dir_, 1)
        QShortcut(QKeySequence.Undo, self, self.desfazer)
        self.resize(1500, 820)
        self._preencher()
        self.redesenhar()

    # ---- painel de opções ----
    def _painel(self) -> QWidget:
        w = QWidget()
        w.setFixedWidth(330)
        v = QVBoxLayout(w)
        g = QGroupBox("Textos")
        f = QFormLayout(g)
        self.ed_titulo, self.ed_nota, self.ed_barra = QLineEdit(), QLineEdit(), QLineEdit()
        self.ed_titulo.setPlaceholderText("sem título")
        f.addRow("Título da figura", self.ed_titulo)
        self.lista = QListWidget()
        self.lista.setMaximumHeight(110)
        f.addRow("Títulos das vistas", self.lista)
        f.addRow("Nota", self.ed_nota)
        f.addRow("Legenda das cores", self.ed_barra)
        v.addWidget(g)
        g = QGroupBox("Tamanho e traço")
        f = QFormLayout(g)
        self.sp_larg, self.sp_alt = self._dspin(5, 120, " cm"), self._dspin(5, 80, " cm")
        self.sp_dpi = self._spin(72, 600, " dpi")
        self.sp_fs = self._spin(5, 24, " pt")
        self.sp_lw = self._dspin(0.5, 15, " pt")
        for r, s in (("Largura", self.sp_larg), ("Altura", self.sp_alt), ("Resolução", self.sp_dpi),
                     ("Fonte", self.sp_fs), ("Espessura das barras", self.sp_lw)):
            f.addRow(r, s)
        v.addWidget(g)
        g = QGroupBox("Valores")
        f = QFormLayout(g)
        self.ck_rot = QCheckBox("Mostrar os valores nas barras")
        self.ck_sobre = QCheckBox("Esconder valores sobrepostos")
        self.ck_cb = QCheckBox("Barra de cores")
        self.sp_casas = self._spin(1, 4, "")
        self.sp_umin = self._dspin(0, 5, "")
        self.sp_umin.setSingleStep(0.1)
        f.addRow(self.ck_rot)
        f.addRow("Só U ≥", self.sp_umin)
        f.addRow("Casas decimais", self.sp_casas)
        f.addRow(self.ck_sobre)
        f.addRow(self.ck_cb)
        v.addWidget(g)
        h = QHBoxLayout()
        self.bt_enq = QPushButton("Enquadrar vistas")
        self.bt_pos = QPushButton("Posições automáticas")
        self.bt_oc = QPushButton("Mostrar ocultos")
        for b in (self.bt_enq, self.bt_pos):
            h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        self.bt_desf = QPushButton("Desfazer")
        self.bt_vistas = QPushButton("Vistas…")
        self.bt_vistas.setEnabled(self.escolher_vistas is not None)
        for b in (self.bt_oc, self.bt_desf, self.bt_vistas):
            h.addWidget(b)
        v.addLayout(h)
        v.addStretch(1)
        h = QHBoxLayout()
        self.bt_salvar = QPushButton("Salvar como…")
        self.bt_usar = QPushButton("Usar no relatório")
        self.bt_usar.setDefault(True)
        self.bt_fechar = QPushButton("Fechar")
        for b in (self.bt_salvar, self.bt_usar, self.bt_fechar):
            h.addWidget(b)
        v.addLayout(h)
        self.lb_estado = QLabel()
        self.lb_estado.setWordWrap(True)
        v.addWidget(self.lb_estado)
        return w

    @staticmethod
    def _spin(lo, hi, suf):
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setSuffix(suf)
        return s

    @staticmethod
    def _dspin(lo, hi, suf):
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(1)
        s.setSuffix(suf)
        return s

    def _preencher(self):
        """Opções → campos (sem disparar redesenho), e liga os sinais na primeira vez."""
        self._montando = True
        o = self.op
        self.ed_titulo.setText(o["titulo"])
        self.ed_nota.setText(o["textos"].get("nota", ""))
        self.ed_nota.setPlaceholderText("nota padrão (envoltória das combinações…)")
        self.ed_barra.setText(o["textos"].get("barra", ""))
        self.ed_barra.setPlaceholderText(f"U ({self.d.get('norma', '')}, {self.d.get('metodo', '')})")
        self.lista.clear()
        for k, vv in enumerate(self.d["vistas"]):
            it = QListWidgetItem(o["textos"].get(f"v{k}:titulo", vv["titulo"]))
            it.setFlags(it.flags() | Qt.ItemIsEditable)
            self.lista.addItem(it)
        self.sp_larg.setValue(o["largura_cm"])
        self.sp_alt.setValue(o["altura_cm"])
        self.sp_dpi.setValue(int(o["dpi"]))
        self.sp_fs.setValue(int(o["fs"]))
        self.sp_lw.setValue(o["lw"])
        self.ck_rot.setChecked(o["rotulos"])
        self.ck_sobre.setChecked(o["sem_sobrepor"])
        self.ck_cb.setChecked(o["barra_cores"])
        self.sp_casas.setValue(o["casas"])
        self.sp_umin.setValue(o["u_min"])
        self._montando = False
        if getattr(self, "_ligado", False):
            return
        self._ligado = True
        for w in (self.ed_titulo, self.ed_nota, self.ed_barra):
            w.editingFinished.connect(self._dos_campos)
        for s in (self.sp_larg, self.sp_alt, self.sp_dpi, self.sp_fs, self.sp_lw, self.sp_casas, self.sp_umin):
            s.valueChanged.connect(self._dos_campos)
        for c in (self.ck_rot, self.ck_sobre, self.ck_cb):
            c.toggled.connect(self._dos_campos)
        self.lista.itemChanged.connect(self._dos_campos)
        self.bt_enq.clicked.connect(lambda: self._limpar("limites"))
        self.bt_pos.clicked.connect(lambda: self._limpar("posicoes"))
        self.bt_oc.clicked.connect(lambda: self._limpar("ocultos"))
        self.bt_desf.clicked.connect(self.desfazer)
        self.bt_vistas.clicked.connect(self._vistas)
        self.bt_salvar.clicked.connect(lambda: self.salvar_como())
        self.bt_usar.clicked.connect(self.usar)
        self.bt_fechar.clicked.connect(self.reject)

    def _dos_campos(self, *_):
        """Campos → opções."""
        if self._montando:
            return
        self.guardar()
        o = self.op
        o["titulo"] = self.ed_titulo.text().strip()
        for chave, ed in (("nota", self.ed_nota), ("barra", self.ed_barra)):
            if ed.text().strip():
                o["textos"][chave] = ed.text().strip()
            else:
                o["textos"].pop(chave, None)
        for k, vv in enumerate(self.d["vistas"]):
            t = self.lista.item(k).text().strip() if k < self.lista.count() else ""
            if t and t != vv["titulo"]:
                o["textos"][f"v{k}:titulo"] = t
            else:
                o["textos"].pop(f"v{k}:titulo", None)
        o.update(largura_cm=self.sp_larg.value(), altura_cm=self.sp_alt.value(), dpi=self.sp_dpi.value(),
                 fs=self.sp_fs.value(), lw=self.sp_lw.value(), rotulos=self.ck_rot.isChecked(),
                 sem_sobrepor=self.ck_sobre.isChecked(), barra_cores=self.ck_cb.isChecked(),
                 casas=self.sp_casas.value(), u_min=self.sp_umin.value())
        self.redesenhar()

    def _limpar(self, chave):
        self.guardar()
        self.op[chave] = [] if chave == "ocultos" else {}
        self.redesenhar()

    def _vistas(self):
        novas = self.escolher_vistas()
        if novas:
            self.guardar()
            self.d["vistas"] = [dict(v) for v in novas]
            for k in ("posicoes", "textos", "limites"):          # as chaves 'v<k>' mudam de sentido
                self.op[k] = {c: x for c, x in self.op[k].items() if not c.startswith("v")}
            self.op["ocultos"] = []
            self._preencher()
            self.redesenhar()

    # ---- desfazer ----
    def guardar(self):
        self.historico.append((copy.deepcopy(self.op), copy.deepcopy(self.d["vistas"])))
        del self.historico[:-50]

    def desfazer(self):
        if not self.historico:
            return
        self.op, self.d["vistas"] = self.historico.pop()
        self._preencher()
        self.redesenhar()

    def mudou(self):
        """Chamado pelo mouse depois de mexer nas opções."""
        self.redesenhar()

    # ---- figura ----
    def montar(self):
        d = self.d
        return F.montar_figura(d["m"], d["razoes"], d["vistas"], d.get("plano", "auto"), d.get("norma", "AISC 360-16"),
                               d.get("metodo", "ASD"), d.get("combos", ()), self.op)

    def redesenhar(self):
        """Refaz a figura e mostra do tamanho certo (proporção e fontes como no arquivo, escala para caber)."""
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        self.figura = self.montar()
        w_in, h_in = self.figura.get_size_inches()
        vp = self.area.viewport().size()
        dpi = max(30.0, min((vp.width() - 8) / w_in, (vp.height() - 8) / h_in, 110.0))
        self.figura.set_dpi(dpi)
        self.canvas = FigureCanvasQTAgg(self.figura)
        self.canvas.setFixedSize(int(w_in * dpi), int(h_in * dpi))
        self.mouse = MouseFigura(self, self.canvas)
        self.area.setWidget(self.canvas)
        self.canvas.draw()
        self.lb_estado.setText(f"{self.op['largura_cm']:.1f} × {self.op['altura_cm']:.1f} cm, {self.op['dpi']} dpi"
                               f" · {len(self.op['posicoes'])} texto(s) movido(s), {len(self.op['ocultos'])} oculto(s)")

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.figura is not None:
            self.redesenhar()

    def salvar_como(self, arq: str | None = None):
        if arq is None:
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar a figura", "utilizacao.png",
                                                 "PNG (*.png);;SVG (*.svg);;PDF (*.pdf)")
            if not arq:
                return None
        d = self.d
        out = F.figura_utilizacao(d["m"], d["razoes"], arq, d["vistas"], d.get("plano", "auto"), d.get("norma", "AISC 360-16"),
                                  d.get("metodo", "ASD"), d.get("combos", ()), opcoes=self.op)
        self.lb_estado.setText(f"Salva em {out}")
        return out

    def usar(self):
        if self.ao_usar:
            arq = self.ao_usar(copy.deepcopy(self.op), copy.deepcopy(self.d["vistas"]))
            self.lb_estado.setText(f"Figura do relatório: {arq}")
        self.accept()
