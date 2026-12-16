"""Diálogos e painel de relações do esboço (como os PropertyManagers do SOLIDWORKS): Adicionar relações (só as que se
aplicam à seleção) + relações/cotas existentes, Cota inteligente entre duas entidades, Deslocar entidades, Padrão
linear e Padrão circular."""

from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QSizePolicy, QCheckBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPushButton, QToolButton, QVBoxLayout, QWidget)
from nucleo import esboco_rel as R  # noqa: F401 (reexportado)
from interface.esboco.dialogos_relacoes import (  # noqa: F401
    COR_ESTADO,
    DialogoCotaSel,
    DialogoDeslocar,
    DialogoPadraoCircular,
    DialogoPadraoLinear,
    PainelRelacoes,
    _botoes,
    _sp,
    botoes_relacao)


LARG_CAMPO = 56     # px mínimos dos campos numéricos: o padrão do Qt vinha da faixa (±1e7) e alargava o painel


class PainelPropriedades(QWidget):
    """PropertyManager "Propriedades da linha/arco/ponto" do SOLIDWORKS: aparece ao clicar numa entidade —
    relações existentes, estado (preta = totalmente definida), opções e parâmetros editáveis."""
    construcao = Signal(bool)
    parametros = Signal(dict)        # {'comprimento','angulo','a','b'} — só o que mudou
    apagar_rel = Signal(str, int)    # ('rel'|'cota', índice)
    editar_cota = Signal(int)
    relacao = Signal(str)            # Adicionar relações (Horizontal, Vertical, Fixa…)
    ponto = Signal(object)           # coordenadas digitadas do ponto: (X, Y, Z) no esboço 3D, (u, v) no plano

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        self.lb_titulo = QLabel("—")
        self.lb_titulo.setStyleSheet("font-weight: 700; font-size: 10pt;")
        self.lb_titulo.setWordWrap(True)                     # título longo quebra em vez de ser cortado
        v.addWidget(self.lb_titulo)
        v.addWidget(QLabel("Relações existentes"))
        self.lista = QListWidget()
        self.lista.setMinimumHeight(54)
        self.lista.setMaximumHeight(110)
        self.lista.setToolTip("Relações e cotas desta entidade. Duplo clique numa cota muda o valor; Del apaga.")
        self.lista.itemDoubleClicked.connect(self._duplo)
        v.addWidget(self.lista)
        self.bt_apagar = QPushButton("Apagar relação")
        self.bt_apagar.clicked.connect(self._apagar)
        v.addWidget(self.bt_apagar)
        self.lb_estado = QLabel("—")
        self.lb_estado.setStyleSheet("font-weight: 600;")
        self.lb_estado.setWordWrap(True)
        v.addWidget(self.lb_estado)
        self.lb_add = QLabel("Adicionar relações")
        self.lb_add.setStyleSheet("font-weight: 600; margin-top: 4px;")
        v.addWidget(self.lb_add)
        caixa = QVBoxLayout()
        caixa.setSpacing(1)
        v.addLayout(caixa)
        self.bt_add = botoes_relacao(caixa, self.relacao.emit)
        self.lb_add.hide()
        self.ck_construcao = QCheckBox("Para construção")
        self.ck_construcao.toggled.connect(lambda s: None if self._carregando else self.construcao.emit(s))
        v.addWidget(self.ck_construcao)
        self.lb_perfil = QLabel()
        self.lb_perfil.setWordWrap(True)
        v.addWidget(self.lb_perfil)
        f = QFormLayout()
        f.setSpacing(2)
        self.sp_comp = _sp(0, 1e7, 0.0, " mm", 3)
        self.sp_ang = _sp(-360, 360, 0.0, "°", 3)
        self.sp_au, self.sp_av = _sp(-1e7, 1e7, 0.0, " mm", 3), _sp(-1e7, 1e7, 0.0, " mm", 3)
        self.sp_bu, self.sp_bv = _sp(-1e7, 1e7, 0.0, " mm", 3), _sp(-1e7, 1e7, 0.0, " mm", 3)
        self.lb_comp, self.lb_ang = QLabel("Comprimento"), QLabel("Ângulo")
        self.lb_a, self.lb_b = QLabel("Início (u, v)"), QLabel("Fim (u, v)")
        ha, hb = QHBoxLayout(), QHBoxLayout()
        ha.addWidget(self.sp_au)
        ha.addWidget(self.sp_av)
        hb.addWidget(self.sp_bu)
        hb.addWidget(self.sp_bv)
        f.addRow(self.lb_comp, self.sp_comp)
        f.addRow(self.lb_ang, self.sp_ang)
        f.addRow(self.lb_a, ha)
        f.addRow(self.lb_b, hb)
        self.sp_x, self.sp_y, self.sp_z = (_sp(-1e8, 1e8, 0.0, " mm", 3) for _ in range(3))
        self.lb_x, self.lb_y, self.lb_z = QLabel("X"), QLabel("Y"), QLabel("Z")     # ponto do esboço 3D (SW)
        for lb, sp in ((self.lb_x, self.sp_x), (self.lb_y, self.sp_y), (self.lb_z, self.sp_z)):
            f.addRow(lb, sp)
        v.addLayout(f)
        self.lb_info = QLabel()
        self.lb_info.setWordWrap(True)
        self.lb_info.setStyleSheet("color: #78909c; font-size: 8pt;")
        v.addWidget(self.lb_info)
        self._carregando = False
        self.p = None
        for s in (self.sp_comp, self.sp_ang, self.sp_au, self.sp_av, self.sp_bu, self.sp_bv, self.sp_x, self.sp_y,
                  self.sp_z):
            s.editingFinished.connect(self._editou)
            s.setMinimumWidth(LARG_CAMPO)
            s.setSizePolicy(QSizePolicy.Ignored, s.sizePolicy().verticalPolicy())   # encolhe com o painel

    def mostrar_relacoes(self, possiveis: list[str]):
        """Adicionar relações: só as que cabem na entidade (linha: Horizontal, Vertical, Fixa…)."""
        for t, b in self.bt_add.items():
            b.setVisible(t in possiveis)
        self.lb_add.setVisible(bool(possiveis))

    def _duplo(self, it):
        tipo, k = it.data(Qt.UserRole)
        if tipo == "cota":
            self.editar_cota.emit(k)

    def _apagar(self):
        it = self.lista.currentItem()
        if it is not None:
            self.apagar_rel.emit(*it.data(Qt.UserRole))

    def carregar(self, p: dict | None):
        """Mostra as propriedades (dicionário de nucleo.esboco_prop.propriedades)."""
        self.p = p
        self._carregando = True
        try:
            self.lista.clear()
            if p is None:
                self.lb_titulo.setText("—")
                return
            self.lb_titulo.setText(f"{p['titulo']} — {p.get('nome') or p['ref']}")
            for tipo, k, txt in p["relacoes"]:
                it = QListWidgetItem(txt)
                it.setData(Qt.UserRole, (tipo, k))
                self.lista.addItem(it)
            if not p["relacoes"]:
                self.lista.addItem("(nenhuma)")
            cor = {"sub": COR_ESTADO["sub"], "def": "#111111", "conf": COR_ESTADO["conf"]}.get(p["estado"], "#555")
            self.lb_estado.setText(f"ⓘ {p['estado_txt']}")
            self.lb_estado.setStyleSheet(f"font-weight: 600; color: {cor};")
            self.bt_apagar.setEnabled(bool(p["relacoes"]))
            linha = p["tipo"] == "linha"
            self.ck_construcao.setVisible(p["tipo"] != "ponto")
            self.ck_construcao.setChecked(bool(p.get("construcao")))
            self.lb_perfil.setText(f"Membro: {p['perfil']}" if p.get("perfil") else "")
            self.lb_perfil.setVisible(bool(p.get("perfil")))
            for w in (self.lb_comp, self.sp_comp, self.lb_ang, self.sp_ang, self.lb_b, self.sp_bu, self.sp_bv):
                w.setVisible(linha)
            if linha:
                self.lb_comp.setText("Comprimento")
                self.lb_a.setText("Início (u, v)")
                self.sp_comp.setValue(p["comprimento"])
                self.sp_ang.setValue(p["angulo"] if p["angulo"] is not None else 0.0)
                self.sp_au.setValue(float(p["a"][0]))
                self.sp_av.setValue(float(p["a"][1]))
                self.sp_bu.setValue(float(p["b"][0]))
                self.sp_bv.setValue(float(p["b"][1]))
            elif p["tipo"] == "arco":
                self.lb_comp.setText("Raio")
                self.lb_comp.setVisible(True)
                self.sp_comp.setVisible(True)
                self.sp_comp.setValue(p["raio"])
                self.lb_a.setText("Centro (u, v)")
                self.sp_au.setValue(float(p["c"][0]))
                self.sp_av.setValue(float(p["c"][1]))
            else:
                self.lb_a.setText("Ponto (u, v)")
                self.sp_au.setValue(float(p["p"][0]))
                self.sp_av.setValue(float(p["p"][1]))
            xyz = p["tipo"] == "ponto" and bool(p.get("xyz"))
            for w in (self.lb_a, self.sp_au, self.sp_av):
                w.setVisible(not xyz)
            for w, sp, q in zip((self.lb_x, self.lb_y, self.lb_z), (self.sp_x, self.sp_y, self.sp_z),
                                p.get("p3", (0.0, 0.0, 0.0))):
                w.setVisible(xyz)
                sp.setVisible(xyz)
                sp.setValue(float(q))
            pt = p["tipo"] == "ponto" and p["estado"] != "def" and not p.get("perfil")
            editavel = linha and p["estado"] != "def" and not p.get("perfil")
            for s in (self.sp_comp, self.sp_ang, self.sp_au, self.sp_av, self.sp_bu, self.sp_bv):
                s.setReadOnly(not (editavel or pt))
            if linha and p.get("angulo") is None:                # esboço 3D: pontas em (x, y) não se editam
                for s in (self.sp_ang, self.sp_au, self.sp_av, self.sp_bu, self.sp_bv):
                    s.setReadOnly(True)
            for s in (self.sp_x, self.sp_y, self.sp_z):
                s.setReadOnly(not pt)
            self.lb_info.setText(
                f"Plano: {p.get('plano') or '—'}. " +
                ("Totalmente definida: mude pelas cotas (duplo clique na cota)." if p["estado"] == "def" else
                 "Membro: os valores seguem a barra." if p.get("perfil") else
                 "Mude os valores e tecle Enter: a ponta anda respeitando as relações." if linha else
                 "Mude as coordenadas e tecle Enter: o ponto anda (e as linhas ligadas a ele)." if pt else ""))
        finally:
            self._carregando = False

    def _editou(self):
        if self._carregando or self.p is None:
            return
        if self.p["tipo"] == "ponto":
            if self.sp_x.isReadOnly():
                return
            novo = ((self.sp_x.value(), self.sp_y.value(), self.sp_z.value()) if self.p.get("xyz") else
                    (self.sp_au.value(), self.sp_av.value()))
            velho = self.p["p3"] if self.p.get("xyz") else self.p["p"]
            if max(abs(a - float(b)) for a, b in zip(novo, velho)) > 1e-3:
                self.ponto.emit(novo)
            return
        if self.p["tipo"] != "linha" or self.sp_comp.isReadOnly():
            return
        p, d = self.p, {}
        if abs(self.sp_comp.value() - p["comprimento"]) > 1e-3:
            d["comprimento"] = self.sp_comp.value()
        if p["angulo"] is not None and abs((self.sp_ang.value() - p["angulo"] + 180) % 360 - 180) > 1e-3:
            d["angulo"] = self.sp_ang.value()
        a = (self.sp_au.value(), self.sp_av.value())
        b = (self.sp_bu.value(), self.sp_bv.value())
        if max(abs(a[0] - p["a"][0]), abs(a[1] - p["a"][1])) > 1e-3:
            d["a"] = a
        if max(abs(b[0] - p["b"][0]), abs(b[1] - p["b"][1])) > 1e-3:
            d["b"] = b
        if d:
            self.parametros.emit(d)


ESTILO_MODIFICAR = """
#modificar { background: #f2f2f2; border: 1px solid #8c8c8c; }
#modificar QLabel#titulo { color: #1a1a1a; font-weight: 600; background: transparent; }
#modificar QToolButton { background: transparent; border: 1px solid transparent; border-radius: 3px;
                         min-width: 22px; min-height: 20px; font-weight: 700; font-size: 12pt; }
#modificar QToolButton:hover { background: #dcebf8; border-color: #9cc3e6; }
#modificar QToolButton#ok { color: #2e7d32; }
#modificar QToolButton#x { color: #c62828; }
#modificar QToolButton#volta { color: #37474f; }
#modificar QDoubleSpinBox { background: #ffffff; color: #000000; border: 1px solid #8c8c8c; padding: 2px 4px;
                            selection-background-color: #3399ff; selection-color: #ffffff; }
"""


class DialogoModificar(QDialog):
    """Caixa "Modificar" do SOLIDWORKS: aparece junto da cota, com o valor já selecionado; ✓ (Enter) aplica,
    ✗ (Esc) cancela, ↺ volta ao valor de antes."""

    def __init__(self, pai, titulo: str, valor: float, sufixo: str = " mm"):
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QCursor
        super().__init__(pai, Qt.Tool | Qt.FramelessWindowHint)
        self.setObjectName("modificar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(ESTILO_MODIFICAR)            # caixa clara do SW, texto escuro (não herda o tema escuro)
        self.v0 = float(valor)
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(3)
        lb = QLabel(f"Modificar — {titulo}")
        lb.setObjectName("titulo")
        v.addWidget(lb)
        h = QHBoxLayout()
        h.setSpacing(2)
        self.bt_ok, self.bt_x, self.bt_volta = QToolButton(), QToolButton(), QToolButton()
        for b, t, dica in ((self.bt_ok, "✓", "OK (Enter)"), (self.bt_x, "✗", "Cancelar (Esc)"),
                           (self.bt_volta, "↺", "Voltar ao valor anterior")):
            b.setText(t)
            b.setToolTip(dica)
            b.setAutoRaise(True)
            h.addWidget(b)
        self.bt_ok.setObjectName("ok")
        self.bt_x.setObjectName("x")
        self.bt_volta.setObjectName("volta")
        h.addStretch(1)
        v.addLayout(h)
        self.sp = _sp(-1e7, 1e7, self.v0, sufixo, 3)
        self.sp.setMinimumWidth(150)
        v.addWidget(self.sp)
        self.bt_ok.clicked.connect(self.accept)
        self.bt_x.clicked.connect(self.reject)
        self.bt_volta.clicked.connect(lambda *_: self.sp.setValue(self.v0))
        self.sp.lineEdit().returnPressed.connect(self.accept)
        self.sp.selectAll()
        self.sp.setFocus()
        self.adjustSize()
        self.move(QCursor.pos() + QPoint(16, 10))

    def showEvent(self, ev):
        """Ao aparecer, a caixa pega o teclado: o valor já vem selecionado e os números digitados entram direto
        (a caixa abre no meio do clique na vista 3D, que segurava o foco — antes era preciso clicar no campo).
        Repete depois do clique terminar, que devolvia a ativação à vista."""
        from PySide6.QtCore import QTimer
        super().showEvent(ev)
        self._focar()
        for ms in (0, 60, 200):
            QTimer.singleShot(ms, self._focar)

    def _focar(self):
        if not self.isVisible() or (self.sp.hasFocus() and self.isActiveWindow() and getattr(self, "_focado", False)):
            return
        self.raise_()
        self.activateWindow()
        self.sp.setFocus(Qt.OtherFocusReason)
        if not getattr(self, "_focado", False):          # seleciona só na abertura (não apaga o que já foi digitado)
            self.sp.selectAll()
        self._focado = self.sp.hasFocus()

    def valor(self) -> float:
        return float(self.sp.value())


class PainelMultiplo(QWidget):
    """PropertyManager "Propriedades" do SW com várias entidades (ou um ponto) selecionadas: Entidades selecionadas,
    Relações existentes + estado, Adicionar relações (só as que cabem) e Opções › Para construção."""
    relacao = Signal(str)
    construcao = Signal(bool)
    apagar_rel = Signal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)

        def titulo(txt):
            lb = QLabel(txt)
            lb.setStyleSheet("font-weight: 600; margin-top: 4px;")
            v.addWidget(lb)
            return lb
        titulo("Entidades selecionadas")
        self.lista_sel = QListWidget()
        self.lista_sel.setMaximumHeight(70)
        v.addWidget(self.lista_sel)
        titulo("Relações existentes")
        self.lista_rel = QListWidget()
        self.lista_rel.setMaximumHeight(80)
        self.lista_rel.setToolTip("Del ou o botão abaixo apaga a relação/cota marcada")
        v.addWidget(self.lista_rel)
        self.bt_apagar = QPushButton("Apagar relação")
        self.bt_apagar.clicked.connect(self._apagar)
        v.addWidget(self.bt_apagar)
        self.lb_estado = QLabel("—")
        v.addWidget(self.lb_estado)
        titulo("Adicionar relações")
        self.caixa_add = QVBoxLayout()
        self.caixa_add.setSpacing(1)
        v.addLayout(self.caixa_add)
        self.lb_nenhuma = QLabel("(nenhuma relação se aplica a esta seleção)")
        self.lb_nenhuma.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        v.addWidget(self.lb_nenhuma)
        self.bt_add = botoes_relacao(self.caixa_add, self.relacao.emit)
        titulo("Opções")
        self.ck_construcao = QCheckBox("Para construção")
        self.ck_construcao.clicked.connect(lambda v_: self.construcao.emit(bool(v_)))
        v.addWidget(self.ck_construcao)

    def _apagar(self):
        it = self.lista_rel.currentItem()
        if it is not None and it.data(Qt.UserRole):
            self.apagar_rel.emit(*it.data(Qt.UserRole))

    def carregar(self, nomes: list[str], rels: list[tuple[str, int, str]], estado: str | None,
                 possiveis: list[str], construcao: bool | None):
        """construcao: None = não se aplica (só pontos); True/False = todas as linhas/arcos são de construção."""
        from nucleo.esboco_prop import ESTADO_TXT
        self.lista_sel.clear()
        self.lista_sel.addItems(nomes)
        self.lista_rel.clear()
        for t, k, txt in rels:
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, (t, k))
            self.lista_rel.addItem(it)
        self.bt_apagar.setEnabled(bool(rels))
        cor = COR_ESTADO.get(estado or "", "#9aa5ad")
        self.lb_estado.setText(f"ⓘ  {ESTADO_TXT.get(estado, '—') if estado else '—'}")
        self.lb_estado.setStyleSheet(f"font-weight: 600; color: {cor if cor != '#111111' else '#e0e0e0'};")
        for t, b in self.bt_add.items():
            b.setVisible(t in possiveis)
        self.lb_nenhuma.setVisible(not possiveis)
        self.ck_construcao.setEnabled(construcao is not None)
        self.ck_construcao.setChecked(bool(construcao))
