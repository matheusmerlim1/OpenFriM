"""Aba "Resultados" do painel lateral Modelo: dados dos nós (deslocamentos, reações, cargas nodais) e das barras
(perfil, cargas aplicadas na combinação, esforços máximos e razão da norma) da análise mostrada na vista."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QTabWidget, QVBoxLayout, QWidget

from nucleo.conversor_sap import expandir
from nucleo.normas.instavel import ROTULO
from interface.tabela_resultados import TabelaResultados

_Tab = TabelaResultados                                  # nome antigo da tabela (testes, 17/dez)

COL_NOS = ["Nó", "U1 (mm)", "U2 (mm)", "U3 (mm)", "|U| (mm)", "R1 (rad)", "R2 (rad)", "R3 (rad)",
           "F1 (kN)", "F2 (kN)", "F3 (kN)", "M1 (kN·m)", "M2 (kN·m)", "M3 (kN·m)", "Carga no nó (kN)"]
COL_BARRAS = ["Barra", "Perfil", "L (mm)", "Carga distribuída (kN)", "Carga pontual (kN)", "P (kN)", "V2 (kN)",
              "V3 (kN)", "T (kN·m)", "M2 (kN·m)", "M3 (kN·m)", "Razão"]


def _vetor(v, fator: float = 1.0) -> str:
    """Resultante (N) → 'X 1,20 / Z −3,40' em kN × fator (unidade escolhida), só componentes não nulas."""
    v = np.asarray(v, float) / 1e3 * fator
    if not np.any(np.abs(v) > 1e-6):
        return ""
    from interface.numero_tela import num
    return " / ".join(f"{e} {num(c, 2)}".replace("-", "−")
                      for e, c in zip("XYZ", v) if abs(c) > 1e-6)


def cargas_combinacao(m, combo: str) -> tuple[dict, dict, dict, list[str]]:
    """Cargas aplicadas da combinação (padrões × fatores), resultantes globais em N:
    (distribuídas por barra, pontuais por barra, nodais por nó (6), padrões com peso próprio)."""
    dist, pont, nos, pp = {}, {}, {}, []
    try:
        casos = expandir(m, combo)
    except (ValueError, KeyError):
        casos = []
    for nome, f in casos:
        p = m.padroes.get(nome)
        if p is None:
            continue
        if p.peso_proprio:
            pp.append(f"{nome} × {f:g}")
        for c in p.barras:
            tot = sum((qa + qb) / 2 * (b - a) for a, b, qa, qb in c.trechos)
            dist[c.barra] = dist.get(c.barra, np.zeros(3)) + f * tot * np.asarray(c.direcao, float)
        for c in p.pontos:
            pont[c.barra] = pont.get(c.barra, np.zeros(3)) + f * c.P * np.asarray(c.direcao, float)
        for j, v in p.nos:
            nos[j] = nos.get(j, np.zeros(6)) + f * np.asarray(v, float)
    return dist, pont, nos, pp


def _normas(lin: list, a: int, destino: int) -> None:
    """lin[k][destino] = ‖lin[k][a:a+3]‖ de todas as linhas numa conta (tempo-58: np.linalg.norm linha a linha era
    ~1/4 do painel no andaime); norm(axis=1) dá os mesmos bits que a de cada vetor (teste)."""
    if lin:
        n = np.linalg.norm(np.array([x[a:a + 3] for x in lin], float), axis=1).tolist()
        for x, v in zip(lin, n):
            x[destino] = v


def _comprimentos(m, lin: list) -> None:
    """Coluna L (mm, arredondada) de cada barra das linhas, numa conta (como _normas)."""
    if lin:
        J, B = m.juntas, m.barras
        d = np.array([J[B[x[0]]["j"]] for x in lin], float) - np.array([J[B[x[0]]["i"]] for x in lin], float)
        for x, v in zip(lin, np.linalg.norm(d, axis=1).tolist()):
            x[2] = round(v)


def _grande(proj) -> bool:
    """Modelo grande (o mesmo limite das abas pesadas do editor)."""
    from interface.editor import LINHAS_GRANDE, linhas_modelo
    return linhas_modelo(proj.sap) > LINHAS_GRANDE


def _chave(proj, rod, passo, aisc, titulo, opc, so) -> tuple:
    """O que define o conteúdo das tabelas: mesma chave = mesmas linhas (a rodada, o passo e a verificação são
    objetos novos a cada análise; o modelo alterado limpa o painel)."""
    from nucleo.grafico import UNIDADES
    un = tuple(opc.unidade(g) for g in UNIDADES) if opc is not None else None
    return (proj, proj.sap, rod, aisc or None), (passo, titulo, un, so)


def _mesma(a, b) -> bool:
    """Chaves iguais: os objetos são os mesmos (is) e os valores, iguais."""
    return a is not None and b is not None and all(x is y for x, y in zip(a[0], b[0])) and a[1] == b[1]


class PainelResultados(QWidget):
    """Tabelas de nós e barras da rodada atual. Clique numa linha → seleciona a barra/nó na vista."""
    barra_escolhida = Signal(int)
    no_escolhido = Signal(int)
    barra_detalhe = Signal(int)                        # duplo clique: passo a passo da verificação

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        self.lb = QLabel("Rode a análise (F5) para ver os resultados por nó e por barra.")
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        h = QHBoxLayout()
        self.ck_carregadas = QCheckBox("Só barras/nós com carga ou apoio")
        self.ck_carregadas.toggled.connect(lambda _: self.atualizar(*self._ult) if self._ult else None)
        h.addWidget(self.ck_carregadas)
        h.addStretch(1)
        v.addLayout(h)
        self.sub = QTabWidget()
        self.t_nos = TabelaResultados(COL_NOS)
        self.t_barras = TabelaResultados(COL_BARRAS)
        self.sub.addTab(self.t_barras, "Barras (perfis)")
        self.sub.addTab(self.t_nos, "Nós (pontos)")
        v.addWidget(self.sub, 1)
        self.t_barras.cellClicked.connect(lambda i, _: self._clicou(self.t_barras, i, self.barra_escolhida))
        self.t_barras.cellDoubleClicked.connect(lambda i, _: self._clicou(self.t_barras, i, self.barra_detalhe))
        self.t_nos.cellClicked.connect(lambda i, _: self._clicou(self.t_nos, i, self.no_escolhido))
        self._ult = None
        self._chave = None                             # o que está nas tabelas (não refaz igual)
        self._pendente = False                         # modelo grande com o painel fora da tela: preencher ao mostrar

    @staticmethod
    def _clicou(t, i, sinal):
        it = t.item(i, 0)
        if it is not None:
            try:
                sinal.emit(int(it.data(Qt.DisplayRole)))
            except (TypeError, ValueError):
                pass

    def limpar(self, msg: str = "Rode a análise (F5) para ver os resultados por nó e por barra."):
        self._ult = None
        self._chave, self._pendente = None, False
        self.lb.setText(msg)
        self.t_nos.setRowCount(0)
        self.t_barras.setRowCount(0)

    def atualizar(self, proj, rod, passo: int = -1, aisc: dict | None = None, titulo: str = "", opc=None,
                  forcar: bool = False):
        """Preenche as duas tabelas com a rodada (None → limpa). opc: unidades escolhidas (OpcoesGrafico). Modelo
        grande com o painel fora da tela: fica para quando aparecer (forcar=True preenche já)."""
        from nucleo.grafico import UNIDADES
        from nucleo.unidades import converter_tabela, texto_unidades
        if proj is None or rod is None or rod.final.esforcos is None:
            self.limpar()
            return
        opc = opc if opc is not None else (self._ult[5] if self._ult else None)
        self._ult = (proj, rod, passo, aisc, titulo, opc)
        if opc is not self.t_nos.opc:                         # casas decimais das Opções do gráfico (UX A12)
            self.t_nos.opc = self.t_barras.opc = opc
            self.t_nos.viewport().update()
            self.t_barras.viewport().update()
        chave = _chave(proj, rod, passo, aisc, titulo, opc, self.ck_carregadas.isChecked())
        if _mesma(chave, self._chave):                       # rodada 3 de tempo (17/dez): depois de rodar o painel era
            self._pendente = False                     # refeito 3× igual (~2,7 s cada no andaime de 17 000 barras)
            return
        # modelo grande: só quando a aba aparece (como as abas pesadas do editor)
        if not forcar and not self.isVisible() and _grande(proj):
            self._pendente = True
            self.lb.setText(titulo or f"<b>{rod.combo}</b>")
            return
        self._chave, self._pendente = chave, False
        ff = UNIDADES["forca"][opc.unidade("forca")] if opc is not None else 1.0
        m = proj.sap
        dist, pont, cnos, pp = cargas_combinacao(m, rod.combo)
        so = self.ck_carregadas.isChecked()

        des = {r["Joint"]: r for r in proj.deslocamentos_juntas(rod, passo)}
        rea = {r["Joint"]: r for r in proj.reacoes(rod, passo)}
        lin = []
        for j in sorted(m.juntas):
            d = des.get(j)
            if d is None:
                continue
            r = rea.get(j)
            carga = _vetor(cnos[j][:3], ff) if j in cnos else ""
            if so and r is None and not carga:
                continue
            u = [d["U1"], d["U2"], d["U3"]]
            reac = [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")] if r else [""] * 6
            lin.append([j, *u, 0.0, d["R1"], d["R2"], d["R3"], *reac, carga])
        _normas(lin, 1, 4)                                    # |U| de todas numa conta (tempo-58)
        _, cols, lin = converter_tabela(("", COL_NOS, lin), opc)
        self.t_nos.setHorizontalHeaderLabels(cols)
        self.t_nos.preencher(lin)

        env = {f: e for (f, _), e in proj.envoltoria_leitura(rod, passo).items()}   # guardada (tempo-58)
        aisc = aisc or {}
        lin = []
        for f in sorted(m.barras):
            b = m.barras[f]
            qd = _vetor(dist[f], ff) if f in dist else ""           # sem carga: "" (o _vetor de zero), sem numpy
            qp = _vetor(pont[f], ff) if f in pont else ""
            if so and not qd and not qp:
                continue
            e = env.get(f, {})
            raz = (aisc[f]["razao"] if not aisc[f].get("erro") else ROTULO) if f in aisc else ""
            lin.append([f, b["secao"], 0, qd, qp, *[e.get(k, 0.0) for k in ("P", "V2", "V3", "T", "M2", "M3")],
                        raz])
        _comprimentos(m, lin)
        ir = COL_BARRAS.index("Razão")
        _, cols, lin = converter_tabela(("", COL_BARRAS, lin), opc)
        self.t_barras.setHorizontalHeaderLabels(cols)
        self.t_barras.preencher(lin, destaque=lambda i, j: j == ir and (lin[i][ir] == ROTULO
                                                                         or isinstance(lin[i][ir], float)
                                                                         and lin[i][ir] > 1))
        txt = titulo or f"<b>{rod.combo}</b>"
        txt += (f" — {self.t_barras.rowCount()} barra(s), {self.t_nos.rowCount()} nó(s). Esforços = máximo absoluto "
                f"ao longo da barra; cargas = resultante global da combinação (X/Y/Z). Unidades: "
                f"{texto_unidades(opc) if opc is not None else 'kN, kN·m, mm'}.")
        if pp:
            txt += " Peso próprio incluído: " + ", ".join(pp) + "."
        self.lb.setText(txt)

    def preencher_pendente(self):
        """Preenche já o que ficou para quando a aba aparecesse (print da janela sem mostrá-la, exportar)."""
        if self._pendente and self._ult:
            self._pendente = False
            self._chave = None
            self.atualizar(*self._ult, forcar=True)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.preencher_pendente()

    def selecionar_barra(self, f: int):
        self._sel(self.t_barras, f)

    @staticmethod
    def _sel(t, valor):
        """Seleciona e mostra a linha cuja 1ª célula é `valor`. Tabela sobre modelo de dados: procura nas linhas
        guardadas (r30: andaime de 18 000 barras, ~0,16 → ~0,01 s por clique; era uma célula de cada vez)."""
        mod = getattr(t, "modelo", None)
        if mod is not None and hasattr(mod, "linhas") and hasattr(mod, "ordem"):
            from interface.tabela_resultados import valor_celula
            origs = [k for k, ln in enumerate(mod.linhas) if ln and valor_celula(ln[0]) == valor]
            if origs:                                        # a 1ª na ordem da tela, como antes
                i = min(mod.ordem.index(k) for k in origs)
                t.blockSignals(True)
                t.selectRow(i)
                t.blockSignals(False)
                t.scrollToItem(t.item(i, 0))
            return
        for i in range(t.rowCount()):
            it = t.item(i, 0)
            if it is not None and it.data(Qt.DisplayRole) == valor:
                t.blockSignals(True)
                t.selectRow(i)
                t.blockSignals(False)
                t.scrollToItem(it)
                return
