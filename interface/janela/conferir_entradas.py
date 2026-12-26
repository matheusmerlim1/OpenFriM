"""Conferir entradas na interface (pedido de 17/dez): janela com o que parece errado nas entradas (nucleo/
conferir_entradas.py) — erros em vermelho, avisos em laranja; clicar numa linha destaca os nós/barras na vista e
centraliza neles; o botão "Corrigir…" da linha (ou o duplo clique) leva à aba e ao painel que resolvem o problema
(interface/janela/ir_para_correcao.py, 23/dez). Ao rodar a análise a conferência corre sozinha e só AVISA no log
(não impede: o que impede a análise continua no validar)."""
from __future__ import annotations

import numpy as np
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from interface.temporizador import depois
from nucleo import conferir_entradas as CE

COR = {"erro": "#c62828", "aviso": "#e65100"}
NOME_TIPO = {"apoio": "Apoio", "ligacao": "Ligação", "carga": "Carga", "caso": "Caso/combinação",
             "unidade": "Unidade", "geometria": "Geometria", "modelo": "Modelo", "material": "Material",
             "secao": "Perfil/chapa"}
COR_DESTAQUE = "#d500f9"
MAX_LOG = 6                                       # itens escritos no log ao rodar (o resto: botão Conferir entradas)
# lista longa (andaime de 17 mil barras: 27 mil itens): botão "Corrigir…" e altura pelo texto só nas linhas que
# aparecem (e nas que forem aparecendo ao rolar) — eram ~6 s criando 27 mil botões e medindo 27 mil linhas
LINHAS_DE_UMA_VEZ = 300


class DialogoConferir(QDialog):
    """Lista das conferências; clicar numa linha destaca e centraliza na vista."""

    def __init__(self, janela):
        super().__init__(janela)
        self.j = janela
        self.itens: list = []
        self.setWindowTitle("Conferir entradas")
        self.resize(760, 460)
        v = QVBoxLayout(self)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.tab = QTableWidget(0, 4)
        self.tab.setHorizontalHeaderLabels(["Nível", "Tipo", "O que foi encontrado", "Corrigir"])
        self.tab.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab.setWordWrap(True)
        self.tab.verticalHeader().setVisible(False)
        cab = self.tab.horizontalHeader()
        cab.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        cab.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        cab.setSectionResizeMode(2, QHeaderView.Stretch)
        cab.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        cab.sectionResized.connect(lambda *_: self._ajustar_linhas())
        self.tab.currentCellChanged.connect(lambda r, *_: self.escolher(r))
        self.tab.cellDoubleClicked.connect(lambda r, _c: self.corrigir(r))     # duplo clique = Corrigir…
        self.tab.verticalScrollBar().valueChanged.connect(lambda *_: self._ajustar_linhas())
        self._prontas: set = set()                # lista longa: linhas com botão e altura já feitos
        v.addWidget(self.tab, 1)
        h = QHBoxLayout()
        self.bt_de_novo = QPushButton("Conferir de novo")
        self.bt_de_novo.clicked.connect(self.atualizar)
        bt = QPushButton("Fechar")
        bt.clicked.connect(self.close)
        h.addWidget(self.bt_de_novo)
        h.addStretch(1)
        h.addWidget(bt)
        v.addLayout(h)

    def resizeEvent(self, ev):
        """Coluna do texto mudou de largura: as linhas crescem com o texto quebrado (nada cortado)."""
        super().resizeEvent(ev)
        depois(0, self, self._ajustar_linhas)       # filho da janela (r34): fechada antes, nada fica preso

    def showEvent(self, ev):
        super().showEvent(ev)
        depois(0, self, self._ajustar_linhas)

    def _longa(self) -> bool:
        return len(self.itens) > LINHAS_DE_UMA_VEZ

    def _ajustar_linhas(self):
        """Altura das linhas pelo texto quebrado: todas (lista curta, como sempre) ou, na lista longa, as que estão
        à vista — com o botão Corrigir… criado na hora."""
        if not self._longa():
            self.tab.resizeRowsToContents()
            return
        n = self.tab.rowCount()
        de = max(0, self.tab.rowAt(0))
        ate = self.tab.rowAt(max(0, self.tab.viewport().height() - 1))
        ate = min(n - 1, (de + 60 if ate < 0 else ate) + 20)
        for r in range(de, ate + 1):
            if r not in self._prontas:
                self._prontas.add(r)
                self.tab.setCellWidget(r, 3, self._botao_corrigir(r, self.itens[r]))
            self.tab.resizeRowToContents(r)

    def conferir(self) -> list:
        """Itens a listar (o Verificar modelo troca por nucleo.verificar_modelo)."""
        return CE.conferir(self.j.proj.sap) if self.j.proj else []

    def cabecalho(self) -> str:
        return (f"<b>Entradas do modelo: {CE.resumo(self.itens)}.</b> Erros (vermelho) invalidam a análise; "
                "avisos (laranja) merecem uma olhada. Clique numa linha para ver na vista.")

    def atualizar(self):
        self.itens = self.conferir()
        self.lb.setText(self.cabecalho())
        self.tab.blockSignals(True)
        self.tab.setRowCount(0)                   # botões das linhas de antes saem
        self.tab.setRowCount(len(self.itens))
        self._prontas = set()
        longa = self._longa()
        for r, x in enumerate(self.itens):
            for c, txt in enumerate(("Erro" if x["nivel"] == "erro" else "Aviso", NOME_TIPO.get(x["tipo"], x["tipo"]),
                                     x["texto"])):
                it = QTableWidgetItem(txt)
                if c == 0:
                    it.setForeground(QColor(COR[x["nivel"]]))
                it.setToolTip(x["texto"])
                self.tab.setItem(r, c, it)
            if not longa:
                self.tab.setCellWidget(r, 3, self._botao_corrigir(r, x))
        self.tab.blockSignals(False)
        self._ajustar_linhas()
        self.j.destaque = None
        self.j.desenhar()

    def escolher(self, r: int):
        if 0 <= r < len(self.itens):
            destacar(self.j, self.itens[r])

    def _botao_corrigir(self, r: int, x: dict) -> QPushButton:
        """Botão "Corrigir…" da linha: a dica diz para onde vai; sem destino fica desabilitado."""
        from interface.janela import ir_para_correcao as IR
        b = QPushButton("Corrigir…")
        onde = IR.destino(x)
        b.setEnabled(bool(onde))
        b.setToolTip(f"Ir para: {onde}" if onde else "Sem painel para corrigir este item: veja o texto.")
        b.clicked.connect(lambda _=False, r=r: self.corrigir(r))
        return b

    def corrigir(self, r: int, preencher=None) -> str | None:
        """Leva à aba/painel que corrige o item da linha r (a janela continua aberta para o próximo)."""
        if not 0 <= r < len(self.itens):
            return None
        from interface.janela import ir_para_correcao as IR
        self.tab.setCurrentCell(r, 2)
        return IR.ir_para(self.j, self.itens[r], preencher)


def destacar(j, item: dict):
    """Destaca os nós/barras do item na vista e leva o centro da vista até eles (a câmera só desliza)."""
    m = j.proj.sap
    nos = tuple(n for n in item["nos"] if n in m.juntas)
    barras = tuple(f for f in item["barras"] if f in m.barras)
    j.destaque = ("conferir", nos, barras) if nos or barras else None
    pts = [m.juntas[n] for n in nos] + [m.juntas[m.barras[f][k]] for f in barras for k in ("i", "j")]
    if pts:
        c = np.mean(np.array(pts, float), axis=0)
        cam = j.vista.camera
        fp, pos = np.array(cam.focal_point, float), np.array(cam.position, float)
        cam.focal_point = tuple(c)
        cam.position = tuple(pos + (c - fp))
    j.desenhar()


def desenhar_destaque(j, pl):
    """Realce do item escolhido no Conferir entradas (magenta: barras grossas e nós grandes). Só na tela e no print
    da janela: a figura do relatório/memória (plotter próprio com _tema_render) não o leva (r43 — saía nelas)."""
    d = j.destaque
    if not d or d[0] != "conferir":
        return
    if pl is not getattr(j, "vista", None) and getattr(j, "_tema_render", None) is not None:
        return
    import pyvista as pv
    m = j.proj.sap
    barras = [f for f in d[2] if f in m.barras]
    nos = [n for n in d[1] if n in m.juntas]
    if barras:
        pts = np.array([[m.juntas[m.barras[f][k]] for k in ("i", "j")] for f in barras], float).reshape(-1, 3)
        pl.add_mesh(j._linhas(pts, np.arange(len(pts)).reshape(-1, 2)), color=COR_DESTAQUE, line_width=9,
                    pickable=False)
    if nos:
        pl.add_mesh(pv.PolyData(np.array([m.juntas[n] for n in nos], float)), color=COR_DESTAQUE, point_size=18,
                    render_points_as_spheres=True, pickable=False)


def abrir_conferir(j) -> DialogoConferir | None:
    """Botão "Conferir entradas" (aba 5): abre (ou reaproveita) a janela e confere de novo."""
    if not j.proj:
        return None
    d = getattr(j, "dlg_conferir", None)
    if d is None:
        d = j.dlg_conferir = DialogoConferir(j)
    d.atualizar()
    d.show()
    d.raise_()
    j.log(f"Conferir entradas: {CE.resumo(d.itens)}.")
    return d


def avisar_ao_rodar(j, itens: list | None = None) -> list:
    """Chamado ao rodar a análise: escreve no log o resumo e os primeiros itens; não impede a análise. itens = os já
    conferidos (o Rodar passa os do Verificar modelo, que inclui os do Conferir entradas)."""
    try:
        itens = CE.conferir(j.proj.sap) if itens is None else itens
    except Exception:  # noqa: BLE001 — a conferência nunca impede a análise
        from nucleo import registro_erros as R
        R.anotar("conferir entradas ao rodar")
        return []
    if itens:
        j.log(f"⚠ Conferir entradas: {CE.resumo(itens)} — a análise roda assim mesmo; veja tudo em aba 5 › "
              "Conferir entradas:")
        for x in itens[:MAX_LOG]:
            j.log(f"   {'ERRO' if x['nivel'] == 'erro' else 'aviso'}: {x['texto']}")
        if len(itens) > MAX_LOG:
            j.log(f"   … e mais {len(itens) - MAX_LOG}.")
    _avisar_referencias(j)
    return itens


def _avisar_referencias(j) -> None:
    """Itens com erro de referência (excluiu sem quebrar): a análise roda com o que está no modelo e ignora a
    referência que falta (nucleo.dependencias)."""
    try:
        from nucleo import dependencias as D
        errs = D.erros(j.proj.sap)
    except Exception:  # noqa: BLE001 — nunca impede a análise
        return
    if errs:
        j.log(f"⚠ {len(errs)} item(ns) com erro de referência — a análise roda com o que é válido e ignora o que "
              "falta (corrija pelo ícone vermelho da árvore):")
        for x in errs[:MAX_LOG]:
            j.log(f"   {x['msg']}")

