"""opensees-interface — janela principal.

Abrir um modelo do SAP2000 (.$2k) → escolher combinação e análise → rodar no OpenSees (ou no solver interno) →
ver na vista 3D (deformada, esforços, razão AISC, modos de flambagem, rótulas plásticas) → clicar numa barra para
ver esforços por estação e a verificação → gerar a memória de cálculo (.docx).

uso: python -P -m interface.app [arquivo.$2k]
"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor
from PySide6.QtCore import QObject, QSettings, Qt, QThread, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QComboBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QHeaderView, QLabel, QMainWindow, QMessageBox, QPlainTextEdit, QSlider, QTableWidget,
                               QTableWidgetItem, QToolBar, QVBoxLayout, QWidget)

from nucleo import memoria
from nucleo.projeto import ANALISES, Projeto, definir_opensees, opensees_disponivel

VERSAO = "0.1.0"
VISTAS = ["Modelo (seções)", "Deformada", "Esforço P", "Esforço V2", "Esforço V3", "Esforço T", "Esforço M2",
          "Esforço M3", "Razão AISC", "Modo de flambagem"]


class Trabalho(QObject):
    """Roda uma função fora da tela (a janela não trava durante o OpenSees)."""
    terminou = Signal(object)
    falhou = Signal(str)
    progresso = Signal(str)

    def __init__(self, func, *args, **kw):
        super().__init__()
        self.func, self.args, self.kw = func, args, kw

    def executar(self):
        try:
            self.terminou.emit(self.func(*self.args, **self.kw))
        except Exception:  # noqa: BLE001 — qualquer erro vai para o log da janela
            self.falhou.emit(traceback.format_exc())


class Janela(QMainWindow):
    def __init__(self, arquivo: str | None = None, fora_da_tela: bool = False):
        super().__init__()
        self.setWindowTitle(f"opensees-interface {VERSAO}")
        self.resize(1400, 860)
        self.cfg = QSettings("opensees-interface", "opensees-interface")
        exe = self.cfg.value("opensees_exe", "")
        if exe and Path(exe).exists():
            definir_opensees(exe)
        self.proj: Projeto | None = None
        self.aisc: dict = {}
        self.figuras: list[tuple[str, str]] = []
        self.barra_sel: int | None = None
        self._threads = []
        self._sem_camera = True

        self.vista = QtInteractor(self, off_screen=fora_da_tela)
        self.setCentralWidget(self.vista.interactor)
        self.vista.set_background("white")
        if self.vista.iren is not None:                     # fora da tela (testes) não há interator
            self.vista.enable_element_picking(callback=self._clicou, mode="cell", show=False, show_message=False,
                                              left_clicking=True)
        self._barra_ferramentas()
        self._paineis()
        if arquivo:
            self.abrir(arquivo)
        if not opensees_disponivel():
            self.log("OpenSees.exe não encontrado — use 'Configurar OpenSees' (o programa não é distribuído junto; "
                     "baixe em opensees.berkeley.edu). Até lá dá para usar o solver interno (1ª/2ª ordem e flambagem).")

    # ---- montagem da tela --------------------------------------------------------------------------------------
    def _barra_ferramentas(self):
        tb = QToolBar("Principal")
        self.addToolBar(tb)
        for nome, func in [("Abrir .$2k", self._pedir_arquivo), ("Configurar OpenSees", self._pedir_exe)]:
            a = QAction(nome, self)
            a.triggered.connect(func)
            tb.addAction(a)
        tb.addSeparator()
        self.cb_combo = QComboBox()
        self.cb_analise = QComboBox()
        for k, v in ANALISES.items():
            self.cb_analise.addItem(v, k)
        self.cb_motor = QComboBox()
        self.cb_motor.addItem("OpenSees", "opensees")
        self.cb_motor.addItem("Solver interno", "interno")
        for rot, w in [("Combinação", self.cb_combo), ("Análise", self.cb_analise), ("Motor", self.cb_motor)]:
            tb.addWidget(QLabel(f" {rot}: "))
            tb.addWidget(w)
        self.ac_rodar = QAction("▶ Rodar", self)
        self.ac_rodar.triggered.connect(self.rodar)
        tb.addAction(self.ac_rodar)
        self.ac_aisc = QAction("Verificar AISC 360-16", self)
        self.ac_aisc.triggered.connect(self.verificar)
        tb.addAction(self.ac_aisc)
        tb.addSeparator()
        for nome, func in [("Salvar figura", self.salvar_figura), ("Gerar memória (.docx)", self.gerar_memoria)]:
            a = QAction(nome, self)
            a.triggered.connect(func)
            tb.addAction(a)
        self.cb_combo.currentIndexChanged.connect(lambda _: self.desenhar())
        self.cb_analise.currentIndexChanged.connect(lambda _: self._rodada_mudou())

    def _paineis(self):
        # exibição
        w = QWidget()
        f = QFormLayout(w)
        self.cb_vista = QComboBox()
        self.cb_vista.addItems(VISTAS)
        self.sp_escala = QDoubleSpinBox()
        self.sp_escala.setRange(0, 1e5)
        self.sp_escala.setValue(50)
        self.cb_modo = QComboBox()
        self.sl_passo = QSlider(Qt.Horizontal)
        self.lb_passo = QLabel("–")
        f.addRow("Vista", self.cb_vista)
        f.addRow("Escala da deformada", self.sp_escala)
        f.addRow("Modo", self.cb_modo)
        f.addRow("Passo", self.sl_passo)
        f.addRow("", self.lb_passo)
        self.lb_info = QLabel("Abra um modelo .$2k do SAP2000.")
        self.lb_info.setWordWrap(True)
        f.addRow(self.lb_info)
        for s in (self.cb_vista.currentIndexChanged, self.cb_modo.currentIndexChanged, self.sl_passo.valueChanged):
            s.connect(lambda _: self.desenhar())
        self.sp_escala.editingFinished.connect(self.desenhar)
        self._dock("Exibição", w, Qt.LeftDockWidgetArea)

        # barra selecionada
        w2 = QWidget()
        v = QVBoxLayout(w2)
        self.lb_barra = QLabel("Clique numa barra na vista 3D.")
        self.lb_barra.setWordWrap(True)
        self.tb_est = QTableWidget(0, 7)
        self.tb_est.setHorizontalHeaderLabels(["Estação (mm)", "P (kN)", "V2 (kN)", "V3 (kN)", "T (kN·m)",
                                               "M2 (kN·m)", "M3 (kN·m)"])
        self.tb_est.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        v.addWidget(self.lb_barra)
        v.addWidget(self.tb_est)
        self._dock("Barra selecionada", w2, Qt.RightDockWidgetArea)

        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        self._dock("Mensagens", self.txt_log, Qt.BottomDockWidgetArea)

    def _dock(self, titulo, w, area):
        d = QDockWidget(titulo, self)
        d.setWidget(w)
        self.addDockWidget(area, d)
        return d

    def log(self, txt: str):
        self.txt_log.appendPlainText(txt)

    # ---- arquivo -----------------------------------------------------------------------------------------------
    def _pedir_arquivo(self):
        arq, _ = QFileDialog.getOpenFileName(self, "Modelo do SAP2000", self.cfg.value("pasta", ""),
                                             "SAP2000 texto (*.$2k *.s2k)")
        if arq:
            self.abrir(arq)

    def _pedir_exe(self):
        arq, _ = QFileDialog.getOpenFileName(self, "OpenSees.exe", "", "OpenSees (OpenSees*.exe)")
        if arq:
            definir_opensees(arq)
            self.cfg.setValue("opensees_exe", arq)
            self.log(f"OpenSees: {arq}")

    def abrir(self, arquivo: str):
        try:
            self.proj = Projeto.abrir(arquivo)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Erro ao ler o modelo", str(e))
            return
        self.cfg.setValue("pasta", str(Path(arquivo).parent))
        self.aisc, self.figuras, self.barra_sel = {}, [], None
        self.cb_combo.blockSignals(True)
        self.cb_combo.clear()
        self.cb_combo.addItems(self.proj.combos)
        self.cb_combo.blockSignals(False)
        self.lb_info.setText(self.proj.resumo())
        self.log(self.proj.resumo())
        self.desenhar(resetar_camera=True)

    # ---- análise -----------------------------------------------------------------------------------------------
    def _em_segundo_plano(self, func, ao_terminar, *args, **kw):
        th = QThread(self)
        tr = Trabalho(func, *args, **kw)
        tr.moveToThread(th)
        th.started.connect(tr.executar)
        tr.terminou.connect(ao_terminar)
        tr.falhou.connect(lambda t: (self.log(t), QMessageBox.warning(self, "Erro", t.strip().splitlines()[-1])))
        for s in (tr.terminou, tr.falhou):
            s.connect(th.quit)
        th.finished.connect(lambda: (self._liberar(True), self._threads.remove((th, tr))))
        self._threads.append((th, tr))
        self._liberar(False)
        th.start()

    def _liberar(self, sim: bool):
        self.ac_rodar.setEnabled(sim)
        self.ac_aisc.setEnabled(sim)

    def rodar(self):
        if not self.proj:
            return
        c, a, m = self.cb_combo.currentText(), self.cb_analise.currentData(), self.cb_motor.currentData()
        self.log(f"Rodando {c} — {ANALISES[a]} ({self.cb_motor.currentText()})…")
        self._em_segundo_plano(self.proj.rodar, self._rodou, c, a, m)

    def _rodou(self, rod):
        txt = f"{rod.combo} — {ANALISES[rod.analise]}: {len(rod.passos)} passo(s), {rod.segundos:.1f} s"
        if rod.analise == "flamb":
            txt += "; λ = " + ", ".join(f"{l:.2f}" for l, _ in rod.modos)
        if rod.analise == "inel2":
            txt += f"; fator final {rod.final.fator_carga:.2f}; carga limite (20 %) {rod.fator_limite():.2f}"
        self.log(txt)
        vista = {"flamb": "Modo de flambagem", "inel2": "Deformada"}.get(rod.analise, "Deformada")
        self._rodada_mudou()
        self.cb_vista.setCurrentText(vista)
        self.desenhar()

    def verificar(self):
        if not self.proj:
            return
        m = self.cb_motor.currentData()
        self.log(f"Verificação AISC 360-16 — 1ª ordem em {len(self.proj.combos_aco())} combinações de resistência…")
        self._em_segundo_plano(self.proj.verificar_aisc, self._verificou, "1a", True, m)

    def _verificou(self, aisc):
        self.aisc = aisc
        pior = max(aisc.items(), key=lambda kv: kv[1]["razao"])
        n_falha = sum(r["razao"] > 1 for r in aisc.values())
        self.log(f"AISC: maior razão {pior[1]['razao']:.3f} na barra {pior[0]} ({pior[1]['secao']}, "
                 f"{pior[1]['combo']}, {pior[1]['eq']}); {n_falha} barra(s) acima de 1,0")
        self.cb_vista.setCurrentText("Razão AISC")
        self.desenhar()

    def rodada(self):
        if not self.proj:
            return None
        return self.proj.rodadas.get((self.cb_combo.currentText(), self.cb_analise.currentData()))

    def _rodada_mudou(self):
        rod = self.rodada()
        self.cb_modo.blockSignals(True)
        self.cb_modo.clear()
        for k, (lam, _) in enumerate(rod.modos if rod else []):
            self.cb_modo.addItem(f"{k + 1}: λ = {lam:.2f}")
        self.cb_modo.blockSignals(False)
        self.sl_passo.blockSignals(True)
        n = len(rod.passos) if rod else 1
        self.sl_passo.setRange(0, n - 1)
        ini = n - 1
        if rod and rod.analise == "inel2":              # abre na carga limite, não no colapso final
            lim = rod.fator_limite()
            ini = int(np.argmin([abs(r.fator_carga - lim) for r in rod.passos]))
        self.sl_passo.setValue(ini)
        self.sl_passo.blockSignals(False)
        self.desenhar()

    # ---- desenho -----------------------------------------------------------------------------------------------
    def desenhar(self, resetar_camera: bool = False, pl=None):
        if not self.proj:
            return
        pl = pl if pl is not None else self.vista
        cam = self.vista.camera_position
        pl.clear()
        combo = self.cb_combo.currentText() or self.proj.combos[0]
        g = self.proj.geometria(combo)
        pts = g["pontos"].copy()
        vista = self.cb_vista.currentText()
        rod = self.rodada()
        passo = self.sl_passo.value() if rod else -1
        escalares, titulo, cmap = None, "", "jet"
        if rod and len(rod.passos) > 1:
            self.lb_passo.setText(f"passo {passo + 1}/{len(rod.passos)} — fator {rod.passos[passo].fator_carga:.3f}")
        else:
            self.lb_passo.setText("–")

        if vista == "Modo de flambagem" and rod and rod.modos:
            k = max(self.cb_modo.currentIndex(), 0)
            lam, phi = rod.modos[k]
            d = np.array([np.r_[v[0], -v[2], v[1]] for v in phi])          # MASTAN → SAP (translações)
            tam = np.ptp(pts, axis=0).max()
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            pts = pts + d * 0.1 * tam
            titulo = f"Modo {k + 1}: fator de carga crítica = {lam:.2f}"   # a fonte do VTK não tem λ
        elif vista != "Modelo (seções)" and rod and rod.final.desloc is not None and vista != "Razão AISC":
            d = self.proj.deslocamentos_sap(rod, passo)[:, :3]
            pl.add_mesh(self._linhas(pts, g["elementos"]), color="lightgray", line_width=1)
            pts = pts + d * self.sp_escala.value()
            if vista.startswith("Esforço"):
                comp = vista.split()[-1]
                escalares = self.proj.momento_elementos(rod, comp, passo)
                titulo = f"|{comp}| ({'kN·m' if comp in ('T', 'M2', 'M3') else 'kN'})"
            else:
                escalares = np.linalg.norm(d[g["elementos"]].mean(axis=1), axis=1)
                titulo = "|δ| (mm)"
        if vista == "Razão AISC" and self.aisc:
            escalares = np.array([self.aisc.get(f, {}).get("razao", 0.0) for f in g["barra"]])
            titulo, cmap = "Razão AISC", ["#2e7d32", "#9ccc65", "#fdd835", "#fb8c00", "#c62828"]

        malha = self._linhas(pts, g["elementos"])
        malha.cell_data["barra"] = g["barra"]
        if vista == "Modelo (seções)" or escalares is None:
            nomes = sorted(set(g["secao"]))
            malha.cell_data["seção"] = np.array([nomes.index(s) for s in g["secao"]])
            pl.add_mesh(malha, scalars="seção", cmap="tab10", line_width=4, show_scalar_bar=False, pickable=True)
            pl.add_legend([[s, pv.LookupTable("tab10").map_value(nomes.index(s) / max(len(nomes) - 1, 1))[:3]]
                           for s in nomes][:12], bcolor="white", face="line", size=(0.18, 0.04 * len(nomes)))
        else:
            malha.cell_data[titulo] = escalares
            clim = (0, max(1.0, escalares.max())) if vista == "Razão AISC" else None
            pl.add_mesh(malha, scalars=titulo, cmap=cmap, line_width=5, clim=clim, pickable=True,
                        scalar_bar_args={"title": titulo, "vertical": True, "color": "black"})
        if g["apoios"]:
            pl.add_mesh(pv.PolyData(g["pontos"][g["apoios"]]), color="black", point_size=12,
                        render_points_as_spheres=True, pickable=False)
        if rod and rod.analise == "inel2" and rod.passos[passo].escoou is not None and vista != "Razão AISC":
            esc = rod.passos[passo].escoou
            locais = [pts[g["elementos"][e, k]] for e in range(len(esc)) for k in (0, 1) if esc[e, k]]
            if locais:
                pl.add_mesh(pv.PolyData(np.array(locais)), color="yellow", point_size=14,
                            render_points_as_spheres=True, pickable=False)
                titulo += f" — {len(locais)} seção(ões) escoada(s)"
        if self.barra_sel is not None:
            sel = np.where(g["barra"] == self.barra_sel)[0]
            pl.add_mesh(self._linhas(pts, g["elementos"][sel]), color="magenta", line_width=9, pickable=False)
        cab = (f"AISC 360-16 — envoltória das {len(self.proj.combos_aco())} combinações de resistência"
               if vista == "Razão AISC" and self.aisc else f"{combo} — {titulo or vista}")
        pl.add_text(cab, font_size=10, color="black")
        pl.add_axes()
        if resetar_camera or self._sem_camera:
            pl.view_isometric()
            pl.camera.zoom(1.4)
            self._sem_camera = False
        else:
            pl.camera_position = cam

    @staticmethod
    def _linhas(pts, elem) -> pv.PolyData:
        linhas = np.hstack([np.full((len(elem), 1), 2), elem]).ravel()
        return pv.PolyData(pts, lines=linhas)

    # ---- seleção -----------------------------------------------------------------------------------------------
    def _clicou(self, cel):
        if cel is None or "barra" not in cel.cell_data or not cel.n_cells:
            return
        self.selecionar(int(cel.cell_data["barra"][0]))

    def selecionar(self, frame: int):
        self.barra_sel = frame
        b = self.proj.sap.barras[frame]
        L = float(np.linalg.norm(self.proj.sap.juntas[b["j"]] - self.proj.sap.juntas[b["i"]]))
        txt = f"<b>Barra {frame}</b> — {b['secao']}, L = {L:.0f} mm, juntas {b['i']}→{b['j']}"
        if frame in self.aisc:
            r = self.aisc[frame]
            cor = "#c62828" if r["razao"] > 1 else "#2e7d32"
            txt += (f"<br>AISC 360-16 ({r['metodo']}): <b style='color:{cor}'>razão {r['razao']:.3f}</b> — "
                    f"{r['eq']}, {r['combo']}, x = {r['estacao']:.0f} mm")
        rod = self.rodada()
        self.tb_est.setRowCount(0)
        if rod and rod.final.esforcos is not None:
            txt += f"<br>Esforços: {rod.combo} — {ANALISES[rod.analise]}"
            lin = self.proj.esforcos_barra(rod, frame, self.sl_passo.value())
            self.tb_est.setRowCount(len(lin))
            for i, r in enumerate(lin):
                for j, k in enumerate(("Station", "P", "V2", "V3", "T", "M2", "M3")):
                    self.tb_est.setItem(i, j, QTableWidgetItem(f"{r[k]:.0f}" if j == 0 else f"{r[k]:.3f}"))
        self.lb_barra.setText(txt)
        self.desenhar()

    # ---- saída -------------------------------------------------------------------------------------------------
    def salvar_figura(self, arq: str | None = None, legenda: str | None = None) -> str | None:
        if not self.proj:
            return None
        pasta = self.proj.pasta_trabalho / "figuras"
        pasta.mkdir(parents=True, exist_ok=True)
        arq = arq or str(pasta / f"figura_{len(self.figuras) + 1:02d}.png")
        off = pv.Plotter(off_screen=True, window_size=(1600, 1000))
        off.set_background("white")
        self.desenhar(pl=off)
        if self.vista.iren is None:
            off.view_isometric()
            off.camera.zoom(1.4)
        off.screenshot(arq)
        off.close()
        legenda = legenda or f"{self.cb_combo.currentText()} — {self.cb_vista.currentText()}"
        self.figuras.append((arq, legenda))
        self.log(f"Figura salva: {arq}")
        return arq

    def gerar_memoria(self, saida: str | None = None):
        if not self.proj:
            return
        if not saida:
            saida, _ = QFileDialog.getSaveFileName(self, "Memória de cálculo",
                                                   str(self.proj.pasta_trabalho / "memoria.docx"), "Word (*.docx)")
        if saida:
            memoria.gerar(self.proj, saida, self.aisc, self.figuras)
            self.log(f"Memória gravada: {saida}")


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    j = Janela(sys.argv[1] if len(sys.argv) > 1 else None)
    j.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
