"""Caixa "Liberações e molas da barra" (aba Barras do editor): para cada grau de liberdade das pontas I e J (P, V2,
V3, T, M2, M3), preso, liberado livre (rótula, k = 0) ou liberado com mola de rigidez k (Partial Fixity do SAP2000).

O valor de k é digitado e mostrado na unidade do sistema escolhido na caixa "Unidades" da janela (giro em
<momento>/rad, translação em <força>/<comprimento>); o modelo guarda N·mm/rad e N/mm (nucleo.molas_unidades)."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QLabel, QLineEdit

from nucleo import molas_unidades as MU
from interface.editor_abas.util import fmt, num

DICA = ("Marque o grau de liberdade liberado na ponta. Rigidez vazia ou 0 = livre (rótula); valor > 0 = mola "
        "(ligação semirrígida, Partial Fixity do SAP2000). A análise com mola é a do OpenSees e a do solver interno "
        "(giros M2/M3); o PyNite e o Code_Aster avisam. Tudo vai para o .$2k.")


class CaixaMolas(QGroupBox):
    """Grade 6 × 2 (GL × ponta) com "liberado" e a rigidez k de cada liberação."""

    def __init__(self, parent=None):
        super().__init__("Liberações e molas da barra selecionada", parent)
        self.setToolTip(DICA)
        g = QGridLayout(self)
        g.setHorizontalSpacing(6)
        for c, (t, dica) in enumerate((("GL", "grau de liberdade da ponta (eixos locais)"),
                                       ("Lib. I", "liberado na ponta I (início)"), ("k em I", "rigidez da mola em I"),
                                       ("Lib. J", "liberado na ponta J (fim)"), ("k em J", "rigidez da mola em J"),
                                       ("Unidade", "unidade de k (caixa Unidades da janela)"))):
            lb = QLabel(f"<b>{t}</b>")
            lb.setToolTip(dica)
            g.addWidget(lb, 0, c)
        self.ck, self.ed, self.lb_un = {}, {}, {}
        for r, gl in enumerate(MU.GLS, start=1):
            g.addWidget(QLabel(gl), r, 0)
            for c, ponta in ((1, "I"), (3, "J")):
                lib = gl + ponta
                ck = QCheckBox()
                ck.setToolTip(f"{lib}: liberar o grau de liberdade {gl} na ponta {ponta}")
                ed = QLineEdit()
                ed.setPlaceholderText("livre (0)")
                ed.setToolTip(f"{lib}: rigidez da mola (vazio ou 0 = livre)")
                ed.setMinimumWidth(ed.fontMetrics().horizontalAdvance("livre (0)") + 16)
                ed.setEnabled(False)
                ck.toggled.connect(ed.setEnabled)
                g.addWidget(ck, r, c)
                g.addWidget(ed, r, c + 1)
                self.ck[lib], self.ed[lib] = ck, ed
            self.lb_un[gl] = QLabel()
            g.addWidget(self.lb_un[gl], r, 5)
        self.lb_barras = QLabel("Selecione uma barra na tabela (ou na vista).")
        self.lb_barras.setWordWrap(True)
        g.addWidget(self.lb_barras, len(MU.GLS) + 1, 0, 1, 6)
        g.setColumnStretch(2, 1)
        g.setColumnStretch(4, 1)
        self.opc = None
        self.unidades(None)

    def unidades(self, opc) -> None:
        """Sistema de unidades da tela (OpcoesGrafico ou None): troca os rótulos e converte os valores digitados."""
        antes = self._valores_internos(self.opc)
        self.opc = opc
        for gl, lb in self.lb_un.items():
            lb.setText(MU.unidade(gl + "I", opc))
        for lib, k in antes.items():
            self.ed[lib].setText(self._fmt(MU.para_tela(k, lib, opc)) if k > 0 else "")

    @staticmethod
    def _fmt(v: float) -> str:
        return fmt(v, 6) if 1e-3 <= abs(v) < 1e12 else f"{v:.6g}".replace(".", ",")

    def _valores_internos(self, opc) -> dict:
        out = {}
        for lib, ed in self.ed.items():
            try:
                v = num(ed.text())
            except ValueError:
                continue
            if v > 0:
                out[lib] = MU.da_tela(v, lib, opc)
        return out

    def mostrar(self, b: dict | None, rotulo: str = "") -> None:
        """Preenche a grade com as liberações e molas da barra (None = limpa)."""
        b = b or {}
        rel = set(b.get("rel_i") or ()) | set(b.get("rel_j") or ())
        molas = b.get("mola") or {}
        for lib, ck in self.ck.items():
            ck.setChecked(lib in rel)
            k = float(molas.get(lib, 0.0) or 0.0)
            self.ed[lib].setText(self._fmt(MU.para_tela(k, lib, self.opc)) if lib in rel and k > 0 else "")
        self.lb_barras.setText(rotulo or "Selecione uma barra na tabela (ou na vista).")

    def ler(self) -> tuple[tuple, tuple, dict]:
        """(liberações em I, liberações em J, {liberação: k em N·mm/rad ou N/mm}) do que está na grade."""
        ri, rj, molas = [], [], {}
        for lib, ck in self.ck.items():
            if not ck.isChecked():
                continue
            (ri if lib.endswith("I") else rj).append(lib)
            txt = self.ed[lib].text()
            try:
                v = num(txt)
            except ValueError:
                raise ValueError(f"{lib}: rigidez '{txt}' não é um número") from None
            if v > 0:
                molas[lib] = MU.da_tela(v, lib, self.opc)
            elif v < 0:
                MU.da_tela(v, lib, self.opc)          # erro claro: negativa
        return tuple(ri), tuple(rj), molas
