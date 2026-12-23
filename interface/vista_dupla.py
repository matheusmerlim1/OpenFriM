"""Tela dividida, como no SAP2000 (Options › Windows): uma 2ª vista do mesmo modelo ao lado (ou embaixo) da
principal, com o que mostrar, a combinação e a câmera próprios — p. ex. a deformada numa e o momento M3 na outra,
ou a isométrica numa e a elevação na outra.

A vista principal continua sendo a de edição (esboço, seleção, PropertyManager); a 2ª só mostra, e é redesenhada
junto com a principal. Gira/aproxima com o mouse como qualquer vista do VTK.
"""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget

CAMERAS_2 = [("iso", "Iso", "Isométrica"), ("xy", "Topo", "Vista de cima (plano XY)"),
             ("xz", "Frente", "Elevação XZ"), ("yz", "Lado", "Elevação YZ")]
NOMES_CAMERA = {"iso": "Isométrica", "xy": "Topo (XY)", "xz": "Frente (XZ)", "yz": "Lado (YZ)"}
MODOS = {"1": "Uma vista", "h": "Duas vistas lado a lado", "v": "Duas vistas, uma sobre a outra"}


class VistaSecundaria(QWidget):
    def __init__(self, j, fora_da_tela: bool = False):
        super().__init__()
        from pyvistaqt import QtInteractor
        self.j = j
        self.cam = "xz"                                      # começa diferente da principal (iso)
        self._sem_camera = True
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        barra = QWidget()
        hb = QHBoxLayout(barra)
        hb.setContentsMargins(4, 2, 4, 2)
        hb.setSpacing(4)
        hb.addWidget(QLabel("Vista 2:"))
        self.cb_vista = QComboBox()
        self.cb_vista.setToolTip("O que esta vista mostra (independente da vista principal)")
        self.cb_combo = QComboBox()
        self.cb_combo.setToolTip("Combinação / caso mostrado nesta vista")
        for cb in (self.cb_vista, self.cb_combo):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
            cb.currentIndexChanged.connect(lambda *_: self.desenhar())
            hb.addWidget(cb)
        self.bt_cam = {}
        for chave, rot, dica in CAMERAS_2:
            b = QToolButton()
            b.setText(rot)
            b.setToolTip(dica)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, c=chave: self.camera(c))
            self.bt_cam[chave] = b
            hb.addWidget(b)
        b = QToolButton()
        b.setText("Ajustar")
        b.setToolTip("Enquadrar o modelo nesta vista")
        b.clicked.connect(lambda: self.j.enquadrar(self.pl))
        hb.addWidget(b)
        hb.addStretch(1)
        fechar = QToolButton()
        fechar.setText("✕")
        fechar.setToolTip("Fechar a 2ª vista (volta a uma vista só)")
        fechar.clicked.connect(lambda: self.j.dividir_tela("1"))
        hb.addWidget(fechar)
        barra.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        lay.addWidget(barra)
        self.pl = QtInteractor(self, off_screen=fora_da_tela)
        self.pl.interactor.setMinimumSize(250, 200)
        lay.addWidget(self.pl.interactor, 1)
        from interface.fundo_vista import pintar
        pintar(self.pl, j.cfg, j.tema)
        self.sincronizar()

    # ---- listas iguais às da principal --------------------------------------------------------------------------
    @staticmethod
    def _copiar(origem: QComboBox, destino: QComboBox, padrao: str | None = None):
        itens = [origem.itemText(k) for k in range(origem.count())]
        atual = destino.currentText() or padrao or origem.currentText()
        if [destino.itemText(k) for k in range(destino.count())] == itens:
            return
        destino.blockSignals(True)
        destino.clear()
        destino.addItems(itens)
        destino.setCurrentText(atual if atual in itens else origem.currentText())
        destino.blockSignals(False)

    def sincronizar(self):
        self._copiar(self.j.cb_vista, self.cb_vista)
        self._copiar(self.j.cb_combo, self.cb_combo)

    # ---- câmera e desenho ---------------------------------------------------------------------------------------
    def camera(self, qual: str, render: bool = True):
        self.cam = qual
        pl = self.pl
        {"iso": pl.view_isometric, "xy": pl.view_xy, "xz": pl.view_xz, "yz": pl.view_yz}[qual]()
        if qual == "iso":
            pl.disable_parallel_projection()
        else:
            pl.enable_parallel_projection()
        self.j.enquadrar(pl, render=False)
        pl.camera.zoom(1.15 if qual == "iso" else 1.0)
        for c, b in self.bt_cam.items():
            b.setChecked(c == qual)
        if render:
            pl.render()

    def rodada(self):
        j = self.j
        if not j.proj:
            return None
        return j.proj.rodadas.get((self.cb_combo.currentText(), j.cb_analise.currentData()))

    def desenhar(self) -> str:
        j, pl = self.j, self.pl
        if not j.proj:
            return ""
        self.sincronizar()
        cam = pl.camera_position
        pl.clear()
        j._limpar_camada_sobre(pl)
        rod = self.rodada()
        combo = self.cb_combo.currentText()
        passo = j.sl_passo.value() if rod is not None and rod is j.rodada() else -1
        try:
            cab = j._desenhar(pl, self.cb_vista.currentText(), combo, rod, passo)
        except Exception as e:  # noqa: BLE001 — modelo incompleto durante a edição
            cab = f"(vista indisponível: {e})"
        cor = j._cores()["texto"]
        pl.add_text(cab, font_size=max(7, j._fonte() - 4), color=cor, position="upper_left", name="cab2")
        pl.add_axes(color=cor)
        pl.add_text(NOMES_CAMERA[self.cam], font_size=max(8, j._fonte() - 3), color=cor, position=(6, 4),
                    name="nome_vista2")
        if self._sem_camera:
            self.camera(self.cam, render=False)
            self._sem_camera = False
        else:
            pl.camera_position = cam
        pl.render()
        self.cabecalho = cab
        return cab

    def fechar(self):
        try:
            self.pl.close()
        except Exception:  # noqa: BLE001
            pass


def dividir_tela(j, modo: str = "h") -> None:
    """Como o Options › Windows do SAP2000: "1" = uma vista; "h" = duas lado a lado; "v" = uma sobre a outra.
    A 2ª vista tem o que mostrar, a combinação e a câmera próprios. (Janela.dividir_tela; saiu de
    interface/janela/desenho.py, que chegava a 400 linhas.)"""
    from PySide6.QtCore import Qt
    if modo not in MODOS:
        raise ValueError(f"modo de tela inválido: {modo}")
    if modo == "1":
        if j.vista2 is not None:
            v, j.vista2 = j.vista2, None
            v.fechar()
            v.setParent(None)
            v.deleteLater()
    else:
        j.divisor.setOrientation(Qt.Horizontal if modo == "h" else Qt.Vertical)
        if j.vista2 is None:
            j.vista2 = VistaSecundaria(j, fora_da_tela=j._fora_da_tela)
            j.divisor.addWidget(j.vista2)
        tot = max(j.divisor.width() if modo == "h" else j.divisor.height(), 2)
        j.divisor.setSizes([tot // 2, tot - tot // 2])
        j.vista2.desenhar()
    for k, a in getattr(j, "ac_tela", {}).items():
        a.setChecked(k == modo)
    j.log(f"Tela: {MODOS[modo].lower()}.")
