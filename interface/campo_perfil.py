"""Campo de perfil com escolha no catálogo (pedido de 10/dez: "na parte onde tem o perfil tem que ter a opção de
escolher os perfis disponíveis, não só escrever o nome").

[família ▾] [perfil ▾]: a família ("W (AISC)", "C (AISC)", "W (Gerdau)", "Meus perfis"…) filtra a lista de perfis,
em ordem de altura/área. O perfil também aceita digitação, com sugestões do catálogo inteiro (contém, sem diferenciar
maiúsculas). Mesma interface de um QLineEdit para quem usa: text(), setText() e o sinal textChanged. O botão com
ícone de caixa abre "Escolher perfil pelas cotas" (interface.escolher_perfil_ui) com as famílias do catálogo."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QHBoxLayout, QWidget

ORDEM = ("AISC", "Gerdau", "ArcelorMittal", "DIN 1025")


def familias(cat: dict | None = None) -> dict[str, list[str]]:
    """{família: [perfis]} do catálogo (perfis por altura e área; famílias AISC primeiro)."""
    import re
    if cat is None:
        from nucleo.modelador import catalogo
        cat = catalogo()
    por: dict = {}
    for nome, c in cat.items():
        por.setdefault(c.get("familia", "Outros"), []).append(((c.get("d", 0) or 0, c.get("A", 0) or 0), nome))

    def chave(f):
        m = re.search(r"\((.+)\)", f)
        org = m.group(1) if m else f
        return (ORDEM.index(org) if org in ORDEM else len(ORDEM), org, f)
    return {f: [n for _, n in sorted(por[f])] for f in sorted(por, key=chave)}


class CampoPerfil(QWidget):
    textChanged = Signal(str)

    def __init__(self, valor: str = "", cat: dict | None = None, pai=None):
        super().__init__(pai)
        if cat is None:
            from nucleo.modelador import catalogo
            cat = catalogo()
        self._cat = cat
        self.grupos = familias(cat)
        self._familia_de = {n: f for f, ns in self.grupos.items() for n in ns}
        self._maiusc = {n.upper(): n for n in cat}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.cb_familia = QComboBox()
        self.cb_familia.addItems(list(self.grupos))
        self.cb_familia.setToolTip("Família do catálogo: filtra a lista de perfis ao lado")
        self.cb_familia.setMaxVisibleItems(20)
        self.cb_perfil = QComboBox()
        self.cb_perfil.setEditable(True)
        self.cb_perfil.setInsertPolicy(QComboBox.NoInsert)
        self.cb_perfil.setMaxVisibleItems(25)
        self.cb_perfil.setToolTip("Escolha na lista ou digite o nome (ex. W250X32.7)")
        comp = QCompleter(sorted(cat), self.cb_perfil)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.cb_perfil.setCompleter(comp)
        for cb, n in ((self.cb_familia, 8), (self.cb_perfil, 11)):     # largura pela proporção, não pelo maior item
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(n)
            cb.view().setMinimumWidth(180)
        lay.addWidget(self.cb_familia, 2)
        lay.addWidget(self.cb_perfil, 3)
        from interface.escolher_perfil_ui import botao_escolher
        self.bt_escolher = botao_escolher(self.abrir_escolha)
        lay.addWidget(self.bt_escolher)
        self.cb_familia.currentTextChanged.connect(self._familia_mudou)
        self.cb_perfil.currentTextChanged.connect(self._perfil_mudou)
        self.setText(valor)

    def abrir_escolha(self, exec_: bool = True):
        """Caixa Escolher perfil pelas cotas (nível 1 = "Catálogo", nível 2 = família); OK → setText."""
        from interface.escolher_perfil_ui import escolher
        dlg = escolher(self, {"Catálogo": self.grupos}, self.text(), rotulos=("Catálogo", "Família"), exec_=False)
        if not exec_:
            return dlg
        if dlg.exec() and dlg.escolhido:
            self.setText(dlg.escolhido)
        return dlg.escolhido

    # ---- mesma interface de um QLineEdit
    def text(self) -> str:
        return self.cb_perfil.currentText().strip()

    def setText(self, nome: str):
        nome = self._maiusc.get((nome or "").strip().upper(), (nome or "").strip())
        fam = self._familia_de.get(nome)
        if fam and fam != self.cb_familia.currentText():
            self.cb_familia.setCurrentText(fam)            # preenche a lista da família
        elif self.cb_perfil.count() == 0:
            self._familia_mudou(self.cb_familia.currentText(), manter=True)
        self.cb_perfil.setCurrentText(nome)

    def perfis_da_lista(self) -> list[str]:
        return [self.cb_perfil.itemText(i) for i in range(self.cb_perfil.count())]

    # ----
    def _familia_mudou(self, fam: str, manter: bool = False):
        atual = self.text()
        self.cb_perfil.blockSignals(True)
        self.cb_perfil.clear()
        self.cb_perfil.addItems(self.grupos.get(fam, []))
        self.cb_perfil.blockSignals(False)
        if manter or self._familia_de.get(atual) == fam:
            self.cb_perfil.setCurrentText(atual)
        elif self.cb_perfil.count():
            self.cb_perfil.setCurrentIndex(0)               # trocou a família: o 1º perfil dela
        self._perfil_mudou(self.text())

    def _perfil_mudou(self, nome: str):
        c = self._cat.get(self._maiusc.get(nome.strip().upper(), nome.strip()))
        if c:
            d, bf, a = c.get("d"), c.get("bf"), c.get("A")
            partes = [f"d = {d:g} mm" if d else "", f"bf = {bf:g} mm" if bf else "", f"A = {a:g} mm²" if a else ""]
            self.cb_perfil.setToolTip(f"{nome} — " + ", ".join(p for p in partes if p))
        self.textChanged.emit(self.text())
