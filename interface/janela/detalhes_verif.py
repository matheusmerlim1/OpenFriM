"""Detalhes da verificação (pedido de 17/dez, como o Steel Design Details do SAP2000): na vista Razão (norma) — ou
em qualquer vista, depois de verificar —, clique na barra e use o botão "Detalhes da verificação…" (painel Barra
selecionada) ou o botão direito sobre ela. A janela mostra o perfil (nome, material, nº de tubos), o comprimento, a
combinação e a estação que governam, a equação, as parcelas que somadas dão a razão (barra empilhada + tabela), os
valores de entrada e a razão de cada combinação (clique numa linha: as parcelas dela). Abas extras quando houver:
tubo pela EN 12811-1 equação (9) e abraçadeiras ligadas à barra (Analisar abraçadeiras)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from nucleo import detalhes_barra as DB
from nucleo.normas import instavel as IV

CORES_PARCELAS = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#9c755f"]


def _n(v, casas: int = 3) -> str:
    """Número com o separador decimal do idioma (UX A12); texto passa direto."""
    from interface.numero_tela import num
    return num(v, casas)


class BarraParcelas(QWidget):
    """Barra horizontal empilhada: cada parcela com a sua cor, o total e a linha do limite 1,0."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.termos, self.total = [], 0.0
        self.setMinimumHeight(64)

    def definir(self, termos: list, total: float):
        self.termos, self.total = list(termos), float(total)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        texto = pal.color(QPalette.WindowText)
        fm = QFontMetrics(self.font())
        w, h = self.width() - 16, self.height()
        esc = max(1.0, self.total) * 1.08
        x0, y0, alt = 8.0, 6.0, h - fm.height() - 14.0
        p.setPen(texto)
        p.drawRect(QRectF(x0, y0, w, alt))
        x = x0
        for k, t in enumerate(self.termos):
            larg = max(0.0, t["valor"]) / esc * w
            if larg <= 0:
                continue
            cor = QColor(CORES_PARCELAS[k % len(CORES_PARCELAS)])
            p.fillRect(QRectF(x, y0, larg, alt), cor)
            s = _n(t["valor"], 2)
            if fm.horizontalAdvance(s) + 6 < larg:
                p.setPen(QColor("white"))
                p.drawText(QRectF(x, y0, larg, alt), Qt.AlignCenter, s)
            x += larg
        xl = x0 + w / esc                                   # limite 1,0
        p.setPen(QColor("#c62828"))
        p.drawLine(int(xl), int(y0 - 3), int(xl), int(y0 + alt + 3))
        p.setPen(texto)
        p.drawText(QRectF(xl - 30, y0 + alt + 2, 60, fm.height() + 6), Qt.AlignHCenter | Qt.AlignTop, "1,0")
        tot = f"total {_n(self.total, 3)}"
        p.drawText(QRectF(x0, y0 + alt + 2, max(0.0, xl - x0 - 34), fm.height() + 6),
                   Qt.AlignLeft | Qt.AlignTop, tot)
        p.end()


def _tabela(colunas: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectRows)
    t.setWordWrap(False)
    return t


def _preencher(t: QTableWidget, linhas: list[list], cores: list | None = None):
    t.setRowCount(len(linhas))
    for i, ln in enumerate(linhas):
        for c, v in enumerate(ln):
            it = QTableWidgetItem(v if isinstance(v, str) else _n(v))
            if c > 0 and not isinstance(v, str):
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if cores and c == 0 and cores[i]:
                it.setBackground(QColor(cores[i]))
                it.setForeground(QColor("white"))
            t.setItem(i, c, it)
    t.resizeColumnsToContents()
    t.horizontalHeader().setStretchLastSection(True)
    _altura_exata(t)


def _altura_exata(t: QTableWidget):
    """Altura da tabela = cabeçalho + todas as linhas (sem rolagem própria; a aba inteira rola)."""
    t.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.resizeRowsToContents()
    barra = t.horizontalScrollBar().sizeHint().height() if t.horizontalHeader().length() > t.viewport().width() else 0
    t.setFixedHeight(t.horizontalHeader().sizeHint().height() + t.verticalHeader().length() + 2 * t.frameWidth()
                     + barra + 2)


def _rolavel(w: QWidget) -> QScrollArea:
    """A aba dentro de uma área com rolagem (janela baixa não corta as tabelas)."""
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QScrollArea.NoFrame)
    sa.setWidget(w)
    return sa


class PainelParcelas(QWidget):
    """Equação, barra empilhada, parcelas e valores de entrada de um resultado (nucleo.detalhes_verificacao)."""

    def __init__(self, pai=None):
        super().__init__(pai)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.lb_eq = QLabel()
        self.lb_eq.setWordWrap(True)
        f = QFont(self.lb_eq.font())
        f.setBold(True)
        self.lb_eq.setFont(f)
        self.barra = BarraParcelas()
        self.t_termos = _tabela(["Parcela", "Expressão", "Valor", "% do total"])
        self.t_ent = _tabela(["Grandeza", "Valor", "Unidade"])
        self.lb_notas = QLabel()
        self.lb_notas.setWordWrap(True)
        for w in (self.lb_eq, self.barra, self.t_termos, QLabel("Valores de entrada:"), self.t_ent, self.lb_notas):
            v.addWidget(w)
        v.addStretch(1)                                     # sobra de altura embaixo, não entre as tabelas

    def mostrar(self, pc: dict, titulo: str = ""):
        tot = pc["total"]
        inst = bool(pc.get("instavel"))                    # fa ≥ F'e (ASD 89/API): sem razão (erros-15)
        self.lb_eq.setText(f"{titulo}{pc['equacao']}: {pc['formula']} = {IV.ROTULO if inst else _n(tot)}")
        if inst:
            tot = sum(t["valor"] for t in pc["termos"])
        self.barra.definir(pc["termos"], tot)
        lin = [[t["nome"], t["expr"], t["valor"], f"{100 * t['valor'] / tot:.1f} %".replace(".", ",") if tot else "-"]
               for t in pc["termos"]]
        lin.append(["Total (razão)", "", IV.ROTULO if inst else tot, "100,0 %" if tot and not inst else "-"])
        _preencher(self.t_termos, lin, [CORES_PARCELAS[k % len(CORES_PARCELAS)] for k in range(len(pc["termos"]))]
                   + [None])
        _preencher(self.t_ent, [[n, v, u] for n, v, u in pc["entradas"]])
        self.lb_notas.setText("\n".join(pc.get("notas") or []))
        self.lb_notas.setVisible(bool(pc.get("notas")))


class DialogoDetalhes(QDialog):
    """Janela Detalhes da verificação de uma barra."""

    def __init__(self, pai):
        super().__init__(pai)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(900, 820)
        v = QVBoxLayout(self)
        self.lb_info = QLabel()
        self.lb_info.setWordWrap(True)
        self.abas = QTabWidget()
        bt = QPushButton("Fechar")
        bt.clicked.connect(self.close)
        lin = QHBoxLayout()
        lin.addStretch(1)
        lin.addWidget(bt)
        v.addWidget(self.lb_info)
        v.addWidget(self.abas, 1)
        v.addLayout(lin)
        self.dados, self.painel_norma, self.t_combos = None, None, None

    def mostrar(self, proj, f: int, aisc=None, abrac_res=None):
        d = self.dados = DB.detalhes(proj, f, aisc, abrac_res)
        i = d["info"]
        nome = proj.sap.nome_barra(f) if hasattr(proj.sap, "nome_barra") else f
        self.setWindowTitle(f"Detalhes da verificação — barra {nome}")
        tub = f", {i['tubos']} tubos no feixe" if i["tubos"] > 1 else ""
        txt = (f"Barra {nome} — perfil {i['secao']} ({i['forma'] or 'seção'}, material {i['material']}{tub}); "
               f"L = {_n(i['L'], 0)} mm; nós {i['i']} → {i['j']}.")
        r = (d["norma"] or {}).get("resultado")
        if r:
            txt += (f"\n{r.get('norma', '')} ({r.get('metodo', '')}): razão {IV.texto(r, 3, _n)} — "
                    f"combinação {r['combo']}, "
                    f"estação {_n(r['estacao'], 0)} mm, equação {r['eq']}."
                    + "".join(f"\n⚠ {r[k]}" for k in ("erro", "aviso", "aviso_sap") if r.get(k)))
        self.lb_info.setText(txt)
        while self.abas.count():
            w = self.abas.widget(0)
            self.abas.removeTab(0)
            w.deleteLater()
        if d["norma"]:
            self.abas.addTab(_rolavel(self._aba_norma(d["norma"])), f"Norma de barras — {r.get('norma', '')}")
        if d["tubo"]:
            pn = PainelParcelas()
            x = d["tubo"]["resultado"]
            pn.mostrar(d["tubo"]["parcelas"], f"{x['combo']}, estação {_n(x['estacao'], 0)} mm — ")
            self.abas.addTab(_rolavel(pn), "Tubo — EN 12811-1 (9)")
        if d["abracadeiras"]:
            self.abas.addTab(_rolavel(self._aba_abrac(d["abracadeiras"])), f"Abraçadeiras ({len(d['abracadeiras'])})")
        return d

    def _aba_norma(self, dn: dict) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.painel_norma = PainelParcelas()
        r = dn["resultado"]
        self.painel_norma.mostrar(dn["parcelas"], f"{r['combo']} — ")
        v.addWidget(self.painel_norma)
        cs = dn["combos"]
        if cs:
            v.addWidget(QLabel("Razão em cada combinação (clique numa linha para ver as parcelas dela):"))
            nt = max(len(c["parcelas"]["termos"]) for c in cs)
            nomes = [t["expr"] for t in max(cs, key=lambda c: len(c["parcelas"]["termos"]))["parcelas"]["termos"]]
            self.t_combos = _tabela(["Combinação", "Razão", "Equação", "Estação (mm)"] + nomes[:nt])
            lin = [[c["combo"], c["razao"], c["eq"], _n(c["estacao"], 0)]
                   + [t["valor"] for t in c["parcelas"]["termos"]] + [""] * (nt - len(c["parcelas"]["termos"]))
                   for c in cs]
            _preencher(self.t_combos, lin)
            gov = next((k for k, c in enumerate(cs) if c["combo"] == r["combo"]), 0)
            fb = QFont(self.t_combos.font())
            fb.setBold(True)
            for c in range(self.t_combos.columnCount()):
                it = self.t_combos.item(gov, c)
                if it:
                    it.setFont(fb)
            self.t_combos.resizeColumnsToContents()
            self.t_combos.horizontalHeader().setStretchLastSection(True)
            self.t_combos.selectRow(gov)
            self.t_combos.currentCellChanged.connect(
                lambda lin_, *_: self.painel_norma.mostrar(cs[lin_]["parcelas"], f"{cs[lin_]['combo']} — ")
                if 0 <= lin_ < len(cs) else None)
            v.addWidget(self.t_combos)
        v.addStretch(1)
        return w

    def _aba_abrac(self, lst: list) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        pn = PainelParcelas()
        v.addWidget(pn)

        def ver(k):
            a = lst[k]["resultado"]
            pn.mostrar(lst[k]["parcelas"], f"nó {a['no']} ({a['tipo']}, tubo {a.get('papel2', '')}), {a['combo']} — ")
        t = _tabela(["Nó", "Tipo", "Tubo 2", "Combinação", "Razão", "Governa"])
        _preencher(t, [[str(x["resultado"]["no"]), x["resultado"]["tipo"], str(x["resultado"].get("papel2", "")),
                        x["resultado"]["combo"], x["resultado"]["razao"], x["resultado"]["governa"]] for x in lst])
        t.currentCellChanged.connect(lambda lin_, *_: ver(lin_) if 0 <= lin_ < len(lst) else None)
        v.addWidget(QLabel("Abraçadeiras ligadas à barra (clique numa linha para ver as parcelas dela):"))
        v.addWidget(t)
        ver(0)
        t.selectRow(0)
        v.addStretch(1)
        return w


def tem_detalhes(j, f) -> bool:
    """A barra f tem verificação para detalhar (norma de barras, tubo EN 12811-1 ou abraçadeira)."""
    return DB.tem_detalhes(getattr(j, "proj", None), f, getattr(j, "aisc", None), getattr(j, "abrac_res", None))


def abrir_detalhes(j, f: int | None = None):
    """Abre (ou atualiza) a janela de detalhes da barra f (padrão: a selecionada)."""
    f = getattr(j, "barra_sel", None) if f is None else f
    if not tem_detalhes(j, f):
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(j, "Detalhes da verificação", "Clique numa barra verificada: rode a verificação pela "
                                "norma (Razão (norma), aba 7 Resultados) ou Analisar abraçadeiras (aba 3) primeiro.")
        return None
    if getattr(j, "dlg_detalhes", None) is None:
        j.dlg_detalhes = DialogoDetalhes(j)
    j.dlg_detalhes.mostrar(j.proj, f, getattr(j, "aisc", None), getattr(j, "abrac_res", None))
    j.dlg_detalhes.show()
    j.dlg_detalhes.raise_()
    return j.dlg_detalhes


def botao_detalhes(j) -> QPushButton:
    """Botão do painel Barra selecionada (fica em j.bt_detalhes; habilitado ao selecionar barra verificada)."""
    j.bt_detalhes = QPushButton("Detalhes da verificação (parcelas da razão)…")
    j.bt_detalhes.setToolTip("Perfil da barra e quanto cada esforço (força normal, flexão M33 e M22) soma na razão, "
                             "como o Steel Design Details do SAP2000 (também: botão direito sobre a barra)")
    j.bt_detalhes.setEnabled(False)
    j.bt_detalhes.clicked.connect(lambda: abrir_detalhes(j))
    j.bt_detalhes.setProperty("demo", "detalhes_verif")           # balão animado: as parcelas aparecendo (17/dez)
    from interface.dica_animada import instalar
    instalar(j.bt_detalhes)
    return j.bt_detalhes


def acao_menu(j, menu, f: int) -> None:
    """Item "Detalhes da verificação…" no menu do botão direito sobre a barra (se ela tem verificação)."""
    if not tem_detalhes(j, f):
        return
    from PySide6.QtGui import QAction
    a = QAction(f"Detalhes da verificação (barra {f})…", menu)
    a.triggered.connect(lambda: abrir_detalhes(j, f))
    primeira = menu.actions()[0] if menu.actions() else None
    menu.insertAction(primeira, a)
    if primeira is not None:
        menu.insertSeparator(primeira)
