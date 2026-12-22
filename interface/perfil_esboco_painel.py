"""Painel do perfil DESENHADO no Editar perfil: ferramentas (linha, retângulo, círculo, arco, cota, apagar, região,
desfazer, ajustar, grade) + área de desenho (interface.perfil_esboco_ui) + a verificação do contorno."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QButtonGroup, QDoubleSpinBox, QGridLayout, QLabel, QToolButton, QVBoxLayout,
                               QWidget)

from interface.perfil_esboco_ui import EsbocoPerfil

FERRAMENTAS = (("linha", "Linha", "Linhas encadeadas: clique ponto a ponto; clique no 1º ponto fecha; Esc termina"),
               ("retangulo", "Retângulo", "Dois cantos opostos"),
               ("circulo", "Círculo", "Centro e um ponto do contorno"),
               ("arco", "Arco", "Centro, início e fim (sentido anti-horário)"),
               ("cota", "Cota", "Clique 1 linha/arco e depois fora (comprimento/raio/Ø) ou 2 pontos/2 linhas "
                                "paralelas (distância); clique no valor de uma cota para mudá-lo"),
               ("selecionar", "Selecionar", "Clique numa entidade (Delete apaga) ou no valor de uma cota"),
               ("apagar", "Apagar", "Clique na entidade para apagar (as cotas dela saem junto)"),
               ("regiao", "Região", "Contorno fechado: clique a(s) região(ões) que formam o perfil (como no "
                                    "SOLIDWORKS); contorno dentro de contorno = furo"))


class PainelDesenho(QWidget):
    mudou = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        g = QGridLayout()
        g.setSpacing(3)
        self.grupo = QButtonGroup(self)
        self.bts = {}
        for i, (k, txt, dica) in enumerate(FERRAMENTAS):
            b = QToolButton()
            b.setText(txt)
            b.setToolTip(dica)
            b.setCheckable(True)
            b.clicked.connect(lambda *_, k=k: self.esboco.definir_modo(k))
            self.grupo.addButton(b)
            self.bts[k] = b
            g.addWidget(b, i // 5, i % 5)
        self.bt_desfazer = QToolButton()
        self.bt_desfazer.setText("Desfazer")
        self.bt_desfazer.setToolTip("Desfaz a última mudança do desenho (Ctrl+Z)")
        self.bt_ajustar = QToolButton()
        self.bt_ajustar.setText("Ajustar")
        self.bt_ajustar.setToolTip("Enquadra o desenho (roda do mouse = zoom; botão do meio = arrastar)")
        g.addWidget(self.bt_desfazer, 1, 3)
        g.addWidget(self.bt_ajustar, 1, 4)
        self.sp_grade = QDoubleSpinBox()
        self.sp_grade.setRange(0.0, 500.0)
        self.sp_grade.setDecimals(1)
        self.sp_grade.setValue(5.0)
        self.sp_grade.setPrefix("Grade ")
        self.sp_grade.setSuffix(" mm")
        self.sp_grade.setToolTip("Passo do snap à grade (0 = sem grade); pontas e centros sempre atraem")
        g.addWidget(self.sp_grade, 2, 0, 1, 2)
        v.addLayout(g)
        self.esboco = EsbocoPerfil()
        v.addWidget(self.esboco, 1)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.bt_desfazer.clicked.connect(lambda: self.esboco.desfazer())
        self.bt_ajustar.clicked.connect(lambda: self.esboco.ajustar())
        self.sp_grade.valueChanged.connect(lambda x: setattr(self.esboco, "grade", float(x)))
        self.esboco.mudou.connect(self._mudou)
        self.modo("retangulo")
        self._mudou(emitir=False)

    def modo(self, k: str):
        self.bts[k].setChecked(True)
        self.esboco.definir_modo(k)

    def carregar(self, e: dict):
        self.esboco.carregar(e)
        self._mudou(emitir=False)

    def _mudou(self, emitir=True):
        est = self.esboco.estado
        ok = est["fechado"] and est["escolhidas"]
        self.lb.setStyleSheet("" if ok else "color: #c62828;")
        self.lb.setText(est["msg"])
        if emitir:
            self.mudou.emit()
