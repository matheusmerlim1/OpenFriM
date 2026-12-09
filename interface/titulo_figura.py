"""Diálogo de "Imagem da vista": editar o título da imagem e o título da legenda (escala de cores) e escolher se a
deformação (sem deformação / deformada, escala N×) entra no título."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout


class DialogoTituloFigura(QDialog):
    def __init__(self, pai, titulo: str, deformacao: str, titulo_legenda: str):
        super().__init__(pai)
        self.setWindowTitle("Imagem da vista — títulos")
        self.setMinimumWidth(560)
        self.deformacao = deformacao
        self.ed_titulo = QLineEdit(titulo)
        self.ck_def = QCheckBox(f"Incluir a deformação no título ({deformacao})" if deformacao else
                                "Incluir a deformação no título (este resultado não tem deformada)")
        self.ck_def.setChecked(False)
        self.ck_def.setEnabled(bool(deformacao))
        self.ed_legenda = QLineEdit(titulo_legenda)
        self.ed_legenda.setPlaceholderText("vazio = sem título na legenda")
        self.previa = QLabel()
        self.previa.setWordWrap(True)
        f = QFormLayout()
        f.addRow("Título da imagem", self.ed_titulo)
        f.addRow("", self.ck_def)
        f.addRow("Título da legenda", self.ed_legenda)
        f.addRow("Fica assim", self.previa)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Gerar imagem…")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(f)
        lay.addWidget(bb)
        for w in (self.ed_titulo, self.ed_legenda):
            w.textChanged.connect(self._previa)
        self.ck_def.toggled.connect(self._previa)
        self._previa()

    def titulo(self) -> str:
        t = self.ed_titulo.text().strip()
        if self.ck_def.isChecked() and self.deformacao:
            t = f"{t} — {self.deformacao}" if t else self.deformacao
        return t

    def titulos(self) -> tuple[str, str]:
        """(título da imagem, título da legenda); ' | ' no título da legenda quebra a linha."""
        return self.titulo(), self.ed_legenda.text().strip().replace(" | ", "\n")

    def _previa(self, *_):
        self.previa.setText(f"<b>{self.titulo() or '(sem título)'}</b><br>legenda: {self.ed_legenda.text() or '—'}")
