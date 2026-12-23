"""Pacote de critérios do içamento "DNV-ST-N001 + AISC 360-16 LRFD (completo)" (pedido de 21/dez): grupo do painel e
do diálogo de verificação — uma caixa por verificação + "Todas" (rodar uma só, várias ou todas, como as normas do
relatório), corrosão, distância do γc 1,15, geometria dos olhais (uma linha por olhal), a tabela dos critérios
(nucleo/icamento_criterios.criterios_tabela) e o botão "Ver critérios na Referência". Também as tabelas e o
resumo do resultado de icamento_criterios.verificar."""
from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGridLayout, QGroupBox,
                               QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from nucleo import icamento as I
from nucleo import icamento_criterios as IC

TOPICO = "Içamento — DNV-ST-N001 + AISC 360-16 (completo)"      # tópico da Referência (nucleo/referencia.py)
ESCOLHAS_TEXTO = {"filete": ["filete", "penetracao"], "penetracao": ["filete", "penetracao"]}


def normas() -> list[str]:
    """Normas do içamento com o pacote completo no fim (o núcleo já o põe em icamento.NORMAS; aqui só garante)."""
    return list(I.NORMAS) + ([IC.PACOTE] if IC.PACOTE not in I.NORMAS else [])


def eh_pacote(norma: str) -> bool:
    return norma == IC.PACOTE


def _escolhas(chave: str, padrao) -> list[str] | None:
    """Opções de um campo de texto do olhal: as do núcleo (ESCOLHAS_OLHAL, se houver) ou as conhecidas."""
    return (getattr(IC, "ESCOLHAS_OLHAL", {}) or {}).get(chave) or ESCOLHAS_TEXTO.get(str(padrao))


def _rotulo(txt: str) -> QLabel:
    """Texto com quebra de linha (painéis do içamento: critérios, lingas, painel)."""
    lb = QLabel(txt)
    lb.setWordWrap(True)
    return lb


class _Caixa(QLabel):
    """Texto da caixa de marcar com quebra de linha (QCheckBox não quebra: texto longo cortava no painel estreito);
    clicar no texto marca/desmarca."""

    def __init__(self, txt: str, ck: QCheckBox):
        super().__init__(txt)
        self.setWordWrap(True)
        self.ck = ck

    def mousePressEvent(self, ev):
        if self.ck.isEnabled():
            self.ck.toggle()
        ev.accept()


class GrupoCriterios(QGroupBox):
    """Opções do pacote completo. Sinais: mudou (qualquer campo), referencia (botão "Ver critérios na Referência").
    opcoes() → dict para icamento_criterios.definir_opcoes / verificar."""
    mudou = Signal()
    referencia = Signal()

    def __init__(self, op: dict | None = None, olhais: list[str] | None = None, parent=None):
        super().__init__("Verificações", parent)          # título curto: QGroupBox não quebra e alargava o painel
        self._carregando = False
        self._geo = {}                                   # olhal → {campo: valor} (também dos olhais fora da lista)
        v = QVBoxLayout(self)
        v.setSpacing(4)
        v.addWidget(_rotulo(f"<b>{IC.PACOTE}</b> — marque uma, várias ou todas"))
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        self.ck_todas = QCheckBox()
        self.ck_todas.setTristate(True)
        self.ck_todas.setToolTip("Marca/desmarca todas: cada verificação marcada roda (uma só, várias ou todas)")
        self.ck_todas.clicked.connect(self._todas)
        g.addWidget(self.ck_todas, 0, 0, Qt.AlignTop)
        g.addWidget(_Caixa("<b>Todas</b>", self.ck_todas), 0, 1)
        self.ck_ver = {}
        for k, (chave, txt) in enumerate(IC.VERIFICACOES.items(), 1):
            ck = QCheckBox()
            ck.setToolTip(txt)
            ck.toggled.connect(self._marcou)
            self.ck_ver[chave] = ck
            g.addWidget(ck, k, 0, Qt.AlignTop)
            g.addWidget(_Caixa(txt, ck), k, 1)
        v.addLayout(g)
        f = QFormLayout()
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        from interface.esboco.paineis import _spin
        self.sp_corr = _spin(0.0, 10.0, " mm", 2, IC.PADRAO["corrosao_mm"])
        self.sp_corr.setToolTip("Sobre-espessura de corrosão descontada em cada face interna (perfis fechados)")
        self.sp_dist = _spin(0.0, 1e5, " mm", 0, IC.PADRAO["distancia_gc"])
        self.sp_dist.setToolTip("Barras a até esta distância de um olhal ativo usam γc = 1,15 (demais 1,00; "
                                "olhais e ligações 1,30)")
        for sp, txt in ((self.sp_corr, "Corrosão por face interna"), (self.sp_dist, "Distância do γc 1,15")):
            sp.valueChanged.connect(self._alterou)
            f.addRow(_rotulo(txt), sp)
        v.addLayout(f)
        v.addWidget(_rotulo("<b>Geometria dos olhais</b> (uma coluna por olhal)"))
        # campos nas linhas e olhais nas colunas: os rótulos dos campos (cabeçalho das linhas) ficam sempre à vista;
        # com muitos olhais no painel estreito só os olhais rolam para o lado
        self.tb_olhais = QTableWidget(len(IC.CAMPOS_OLHAL), 0)
        self.tb_olhais.setVerticalHeaderLabels([f"{r} ({u})" if u else r for _, r, u, _ in IC.CAMPOS_OLHAL])
        self.tb_olhais.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        vh = self.tb_olhais.verticalHeader()
        vh.setDefaultSectionSize(self.tb_olhais.fontMetrics().height() + 8)
        vh.setSectionResizeMode(QHeaderView.Fixed)
        self.tb_olhais.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tb_olhais.itemChanged.connect(self._celula)
        v.addWidget(self.tb_olhais)
        v.addWidget(_rotulo("<b>Critérios adotados</b>"))
        self.lb_criterios = _rotulo("")
        self.lb_criterios.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.lb_criterios)
        self.bt_ref = QPushButton("Ver critérios na Referência")
        self.bt_ref.setToolTip(f"Abre a Referência no tópico \"{TOPICO}\" (todos os parâmetros do pacote)")
        self.bt_ref.clicked.connect(lambda *_: self.referencia.emit())
        v.addWidget(self.bt_ref)
        self.carregar(op or IC.PADRAO)
        self.definir_olhais(olhais or [])

    # ---- verificações ------------------------------------------------------------------------------------------
    def _todas(self, *_):
        marcar = self.ck_todas.checkState() != Qt.Unchecked
        self._carregando = True
        for ck in self.ck_ver.values():
            ck.setChecked(marcar)
        self._carregando = False
        self._marcou()

    def _marcou(self, *_):
        if self._carregando:
            return
        n = sum(ck.isChecked() for ck in self.ck_ver.values())
        self.ck_todas.blockSignals(True)
        self.ck_todas.setCheckState(Qt.Checked if n == len(self.ck_ver) else Qt.Unchecked if not n
                                    else Qt.PartiallyChecked)
        self.ck_todas.blockSignals(False)
        self._alterou()

    def verificacoes(self) -> list[str]:
        return [k for k, ck in self.ck_ver.items() if ck.isChecked()]

    # ---- olhais ------------------------------------------------------------------------------------------------
    def _valor(self, nome: str, k: int):
        chave, _, _, padrao = IC.CAMPOS_OLHAL[k]
        return self._geo.get(nome, {}).get(chave, padrao)

    def olhais(self) -> list[str]:
        t = self.tb_olhais
        return [t.horizontalHeaderItem(c).data(Qt.UserRole) for c in range(t.columnCount())]

    def definir_olhais(self, nomes: list[str]):
        """Uma coluna por olhal (nome do nó), com os valores já digitados ou os padrões de CAMPOS_OLHAL."""
        nomes = [str(x) for x in nomes]
        if nomes == self.olhais():
            return
        t = self.tb_olhais
        t.blockSignals(True)
        for c in range(t.columnCount()):
            for k in range(t.rowCount()):
                t.removeCellWidget(k, c)
        t.setColumnCount(len(nomes))
        t.setHorizontalHeaderLabels([f"nó {x}" for x in nomes])
        for c, nome in enumerate(nomes):
            t.horizontalHeaderItem(c).setData(Qt.UserRole, nome)
            t.horizontalHeaderItem(c).setToolTip(f"Olhal no nó {nome}")
            for k, (chave, _, _, padrao) in enumerate(IC.CAMPOS_OLHAL):
                x = self._valor(nome, k)
                ops = _escolhas(chave, padrao) if isinstance(padrao, str) else None
                if ops:
                    cb = QComboBox()
                    cb.addItems(ops)
                    cb.setCurrentText(str(x))
                    cb.currentTextChanged.connect(lambda txt, n=nome, ch=chave: self._guardar(n, ch, txt))
                    t.setItem(k, c, QTableWidgetItem(""))
                    t.setCellWidget(k, c, cb)
                else:
                    t.setItem(k, c, QTableWidgetItem(str(x) if isinstance(x, str) else f"{float(x):g}"))
        t.blockSignals(False)
        t.resizeColumnsToContents()
        alt = t.horizontalHeader().sizeHint().height() + t.rowHeight(0) * t.rowCount()
        barra = t.horizontalScrollBar().sizeHint().height()     # se houver rolagem, a barra não cobre a última linha
        t.setFixedHeight(alt + barra + 2 * t.frameWidth() + 2)

    def _guardar(self, nome: str, chave: str, valor):
        self._geo.setdefault(nome, {})[chave] = valor
        self._alterou()

    def _celula(self, it: QTableWidgetItem):
        nome = self.tb_olhais.horizontalHeaderItem(it.column()).data(Qt.UserRole)
        chave, _, _, padrao = IC.CAMPOS_OLHAL[it.row()]
        txt = it.text().strip()
        if isinstance(padrao, str):
            self._guardar(nome, chave, txt)
            return
        try:
            x = float(txt.replace(",", "."))
        except ValueError:
            x = self._valor(nome, it.row())             # texto inválido: volta o valor anterior
            self.tb_olhais.blockSignals(True)
            it.setText(f"{float(x):g}")
            self.tb_olhais.blockSignals(False)
            return
        self._guardar(nome, chave, x)

    # ---- opções ------------------------------------------------------------------------------------------------
    def _alterou(self, *_):
        if self._carregando:
            return
        self._atualizar_criterios()
        self.mudou.emit()

    def _atualizar_criterios(self):
        lin = "".join(f"<tr><td valign=top><b>{html.escape(str(a))}</b></td><td>{html.escape(str(b))}</td></tr>"
                      for a, b in IC.criterios_tabela(self.opcoes()))
        self.lb_criterios.setText(f"<table cellspacing=0 cellpadding=2>{lin}</table>")

    def opcoes(self) -> dict:
        geo = {n: dict(self._geo.get(n, {})) for n in self.olhais()}
        for d in geo.values():
            for chave, _, _, padrao in IC.CAMPOS_OLHAL:
                d.setdefault(chave, padrao)
        return dict(IC.PADRAO, verificacoes=self.verificacoes(), corrosao_mm=self.sp_corr.value(),
                    distancia_gc=self.sp_dist.value(), olhais_geo=geo)

    def carregar(self, op: dict):
        self._carregando = True
        sel = set(op.get("verificacoes", IC.PADRAO["verificacoes"]))
        for k, ck in self.ck_ver.items():
            ck.setChecked(k in sel)
        for sp, x in ((self.sp_corr, op.get("corrosao_mm")), (self.sp_dist, op.get("distancia_gc"))):
            if x is not None:
                sp.setValue(float(x))
        self._geo = {str(n): dict(d) for n, d in (op.get("olhais_geo") or {}).items()}
        self._carregando = False
        nomes = self.olhais()
        self.tb_olhais.setColumnCount(0)
        self.definir_olhais(nomes)
        self._marcou()


# ---- resultado -----------------------------------------------------------------------------------------------
def tabelas_resultado(res: dict) -> list[tuple]:
    """Uma tabela (título, colunas, linhas) por verificação rodada, na ordem de VERIFICACOES."""
    ver = res.get("verificacoes", {})
    ordem = [k for k in IC.VERIFICACOES if k in ver] + [k for k in ver if k not in IC.VERIFICACOES]
    return [(ver[k]["titulo"], list(ver[k]["colunas"]), [list(x) for x in ver[k]["linhas"]]) for k in ordem]


def _situacao(v: dict) -> str:
    return IC.situacao(v)


def resumo(res: dict) -> list[str]:
    """Linhas do registro: UF máximo e situação de cada verificação, avisos e o resultado geral."""
    out = []
    for t in tabelas_resultado(res):
        x = next(v for v in res["verificacoes"].values() if v["titulo"] == t[0])
        nota = f" — {x['nota']}" if x.get("nota") else ""
        out.append(f"Içamento ({IC.PACOTE}): {x['titulo']}: UF máx = {float(x['razao_max']):.3f} — "
                   f"{_situacao(x)}{nota}")
    out += [f"Içamento: {a}" for a in res.get("avisos", [])]
    out.append(f"Içamento ({IC.PACOTE}): UF máx = {float(res.get('razao_max', 0.0)):.3f} — "
               f"{_situacao(res)}")
    return out


def abrir_referencia(pai, fonte_dados):
    """Referência no tópico do pacote, filha de pai (de dentro de um diálogo modal ela recebe os cliques)."""
    from interface.referencia_ui import JanelaReferencia
    jr = JanelaReferencia(pai, fonte_dados)
    jr.mostrar(TOPICO)
    jr.show()
    jr.raise_()
    return jr

