"""Painel do içamento (PropertyManager à esquerda, com o modelo à vista — pedido de 18/dez): olhais escolhidos com
clique nos nós (ou digitados), prévia do CG, do peso e das lingas, altura do gancho ↔ ângulo da linga mais aberta ↔
comprimento da linga mais longa (os três ligados), ângulo mínimo admitido (aviso), padrões do peso e fatores da
norma. ✓ grava o esboço "Içamento" e gera o modelo de içamento; Recarregar só grava o esboço; ✗ fecha.

Só os campos: a conta e a vista ficam em interface/janela/icamento_vista.py."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QPushButton, QVBoxLayout, QWidget)

from interface.esboco.paineis import _cabecalho, _spin, botao_recarregar, estreitar
from interface.icamento_criterios_ui import GrupoCriterios, eh_pacote, normas
from interface.lingas_ui import GrupoLinga
from nucleo import icamento as I

AJUDA = ("Clique nos NÓS da vista para pôr/tirar os pontos de amarração (olhais) — ou digite o nó. A vista mostra o "
         "CG, o gancho e as lingas com o ângulo e o comprimento. ✓ grava o esboço 3D \"Içamento\" e gera o modelo "
         "de içamento; Recarregar só grava o esboço; Ctrl+Z desfaz.")


def _rotulo(txt: str) -> QLabel:
    lb = QLabel(txt)
    lb.setWordWrap(True)
    return lb


class PainelIcamento(QWidget):
    """Campos do içamento. Sinais: ok, cancelar, recarregar, mudou (qualquer campo), gancho(modo) — um dos três
    campos ligados (MODOS de nucleo/icamento_geo) foi mexido; olhal_digitado(texto); remover(lista de índices)."""
    ok = Signal()
    cancelar = Signal()
    recarregar = Signal()
    mudou = Signal()
    gancho = Signal(str)
    olhal_digitado = Signal(str)
    remover = Signal(list)
    sugerir = Signal()

    def __init__(self, padroes: list[str], peso: set, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(4)
        h, self.lb_titulo = _cabecalho("Içamento", self.ok, self.cancelar)
        self.bt_recarregar = botao_recarregar(h, self.recarregar)
        v.addLayout(h)
        self.lb_ajuda = _rotulo(AJUDA)
        self.lb_ajuda.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        v.addWidget(self.lb_ajuda)
        v.addWidget(self._grupo_olhais())
        g = QGroupBox("Prévia")
        gv = QVBoxLayout(g)
        self.lb_previa = _rotulo("—")
        gv.addWidget(self.lb_previa)
        v.addWidget(g)
        v.addWidget(self._grupo_gancho())
        v.addWidget(self._grupo_peso(padroes, peso))
        v.addWidget(self._grupo_fatores())
        self.linga = GrupoLinga()                    # elemento linga (só tração, sem perfil — 22/dez)
        self.linga.mudou.connect(self.mudou.emit)
        self.sp_d = self.linga.sp_d
        v.addWidget(self.linga)
        self.criterios = GrupoCriterios()            # pacote DNV-ST-N001 + AISC 360-16 completo (21/dez)
        v.addWidget(self.criterios)
        v.addStretch(1)
        self.cb_norma.currentTextChanged.connect(self._habilitar)
        self._habilitar()

    # ---- grupos ------------------------------------------------------------------------------------------------
    def _grupo_olhais(self) -> QGroupBox:
        g = QGroupBox("Pontos de amarração (olhais)")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QListWidget.ExtendedSelection)
        self.lista.setToolTip("Olhais escolhidos (clique no nó da vista põe/tira). Del ou Remover tira os marcados.")
        gv.addWidget(self.lista)
        h = QHBoxLayout()
        self.ed_no = QLineEdit()
        self.ed_no.setPlaceholderText("nó (Enter)")
        self.ed_no.setToolTip("Rótulo do nó a acrescentar como olhal (vários: separe com ;)")
        self.ed_no.returnPressed.connect(self._digitou)
        h.addWidget(self.ed_no, 1)
        for txt, dica, f in (("Remover", "Tira os olhais marcados na lista", self._remover),
                             ("Cantos", "Sugere os 4 cantos do nível mais alto", self.sugerir.emit)):
            b = QPushButton(txt)
            b.setToolTip(dica)
            b.clicked.connect(lambda *_, f=f: f())
            h.addWidget(b)
        gv.addLayout(h)
        return g

    def _grupo_gancho(self) -> QGroupBox:
        g = QGroupBox("Gancho e lingas (os três campos são ligados)")
        f = QFormLayout(g)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.sp_ang = _spin(5.0, 89.9, "°", 1, 60.0)
        self.sp_ang.setToolTip("Ângulo com a horizontal da linga mais aberta → altura do gancho")
        self.sp_alt = _spin(0.1, 200.0, " m", 3, 1.0)
        self.sp_alt.setToolTip("Altura do gancho acima do olhal mais alto")
        self.sp_comp = _spin(0.01, 500.0, " m", 3, 1.0)
        self.sp_comp.setToolTip("Comprimento da linga mais longa (as outras saem da geometria)")
        for modo, sp, txt in (("angulo", self.sp_ang, "Ângulo da linga mais aberta"),
                              ("altura", self.sp_alt, "Altura do gancho acima do olhal mais alto"),
                              ("comprimento", self.sp_comp, "Comprimento da linga mais longa")):
            sp.valueChanged.connect(lambda *_, m=modo: self.gancho.emit(m))
            f.addRow(_rotulo(txt), sp)
        self.sp_min = _spin(5.0, 89.9, "°", 1, 45.0)
        self.sp_min.setToolTip("Linga abaixo deste ângulo com a horizontal fica vermelha na vista, com aviso")
        self.sp_min.valueChanged.connect(lambda *_: self.mudou.emit())
        f.addRow(_rotulo("Ângulo mínimo admitido (aviso)"), self.sp_min)
        return g

    def _grupo_peso(self, padroes, peso) -> QGroupBox:
        g = QGroupBox("Peso içado (padrões de carga)")
        gv = QVBoxLayout(g)
        self.ck_pad = {}
        for p in padroes:
            ck = QCheckBox(p, checked=p in peso)
            ck.toggled.connect(lambda *_: self.mudou.emit())
            self.ck_pad[p] = ck
            gv.addWidget(ck)
        self.sp_cont = _spin(1.0, 1.5, "", 2, 1.0)
        self.sp_cont.setToolTip("Contingência de peso (objeto não pesado): multiplica o peso em todas as combinações")
        self.sp_cont.valueChanged.connect(lambda *_: self.mudou.emit())
        f = QFormLayout()
        f.addRow(_rotulo("Contingência de peso"), self.sp_cont)
        gv.addLayout(f)
        return g

    def _grupo_fatores(self) -> QGroupBox:
        g = QGroupBox("Fatores")
        f = QFormLayout(g)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.cb_norma = QComboBox()
        self.cb_norma.addItems(normas())
        self.cb_local = QComboBox()
        self.cb_local.addItems(I.LOCAIS)
        self.cb_local.setCurrentText("Offshore")
        self.cb_skl = QComboBox()
        for t, x in I.SKL.items():
            self.cb_skl.addItem(t, x)
        for cb, txt in ((self.cb_norma, "Fatores"), (self.cb_local, "Local (DAF, Tab. 16-1)"),
                        (self.cb_skl, "SKL (DNV 16.2.6)")):
            estreitar(cb)
            cb.currentIndexChanged.connect(lambda *_: self.mudou.emit())
            f.addRow(_rotulo(txt), cb)
        self.sp_man = [_spin(1, 5, "", 2, x) for x in (2.0, 1.35, 2.0)]
        for t, s in zip(("Manual: barras do olhal", "Manual: demais barras", "Manual: olhal"), self.sp_man):
            f.addRow(_rotulo(t), s)
        self.sp_lat = _spin(0.0, 20.0, " %", 1, 5.0)
        self.sp_lat.setToolTip("API RP 2A 5.4.2.1: força lateral no olhal = 5 % da carga estática da linga")
        f.addRow(_rotulo("Força lateral no olhal"), self.sp_lat)
        return g

    # ---- ações -------------------------------------------------------------------------------------------------
    def _habilitar(self):
        n = self.cb_norma.currentText()
        self.cb_local.setEnabled(n.startswith("DNV"))
        self.cb_skl.setEnabled(n.startswith("DNV"))
        for s in self.sp_man:
            s.setEnabled(n == "Manual")
        self.criterios.setVisible(eh_pacote(n))

    def _digitou(self):
        t = self.ed_no.text().strip()
        if t:
            self.olhal_digitado.emit(t)
        self.ed_no.clear()

    def _remover(self):
        ks = sorted(self.lista.row(it) for it in self.lista.selectedItems())
        if ks:
            self.remover.emit(ks)

    def mostrar_olhais(self, linhas: list[str]):
        self.lista.clear()
        self.lista.addItems(linhas)
        lin = self.lista.sizeHintForRow(0) if linhas else self.lista.fontMetrics().height() + 8
        self.lista.setFixedHeight(lin * max(2, min(len(linhas), 6)) + 2 * self.lista.frameWidth() + 4)

    def definir_ligados(self, altura_mm: float, angulo: float, comprimento_mm: float):
        """Mostra os três campos ligados sem disparar o sinal gancho."""
        for sp, x in ((self.sp_alt, altura_mm / 1e3), (self.sp_ang, angulo), (self.sp_comp, comprimento_mm / 1e3)):
            sp.blockSignals(True)
            sp.setValue(x)
            sp.blockSignals(False)

    def valor_ligado(self, modo: str) -> float:
        """Valor do campo ligado em unidades do núcleo (graus ou mm)."""
        return {"angulo": self.sp_ang.value(), "altura": self.sp_alt.value() * 1e3,
                "comprimento": self.sp_comp.value() * 1e3}[modo]

    def padroes(self) -> list[str]:
        return [p for p, ck in self.ck_pad.items() if ck.isChecked()]

    def parametros(self) -> dict:
        """Parâmetros de nucleo/icamento.montar, menos olhais e altura (vêm da janela)."""
        return dict(padroes=self.padroes(), norma=self.cb_norma.currentText(), local=self.cb_local.currentText(),
                    skl=self.cb_skl.currentData(), contingencia=self.sp_cont.value(), diametro=self.sp_d.value(),
                    lateral=self.sp_lat.value() / 100, manual=tuple(s.value() for s in self.sp_man),
                    linga=self.linga.dados())

    def carregar(self, prm: dict):
        """Campos a partir dos parâmetros gravados (nucleo/icamento_geo.ler_parametros)."""
        for p, ck in self.ck_pad.items():
            ck.blockSignals(True)
            ck.setChecked(p in prm["padroes"])
            ck.blockSignals(False)
        for w, f, x in ((self.cb_norma, "setCurrentText", prm["norma"]), (self.cb_local, "setCurrentText", prm["local"]),
                        (self.cb_skl, "setCurrentIndex", max(0, self.cb_skl.findData(prm["skl"]))),
                        (self.sp_cont, "setValue", prm["contingencia"]),
                        (self.sp_lat, "setValue", prm["lateral"] * 100), (self.sp_min, "setValue", prm["angulo_min"]),
                        *((s, "setValue", x) for s, x in zip(self.sp_man, prm["manual"]))):
            w.blockSignals(True)
            getattr(w, f)(x)
            w.blockSignals(False)
        self.linga.blockSignals(True)
        self.linga.carregar(prm.get("linga") or {"tipo": "cabo", "d": prm["diametro"]})
        self.linga.blockSignals(False)
        self._habilitar()
