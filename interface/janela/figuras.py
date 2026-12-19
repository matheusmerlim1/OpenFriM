"""Print da janela, figura da vista e figura de utilização."""
from __future__ import annotations
from pathlib import Path
import pyvista as pv
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QLabel, QMessageBox
from interface.janela import legenda_faixa as LF
from nucleo.normas import norma_do_modelo


class FigurasMixin:
    """Print da janela, figura da vista e figura de utilização. (parte de Janela)."""

    # ---- imagens -----------------------------------------------------------------------------------------------
    def _pasta_figuras(self, criar: bool = True) -> Path:
        """Pasta das figuras do projeto; criar=False só para sugerir o nome no diálogo (sem criar pasta nenhuma)."""
        pasta = self.proj.pasta_trabalho / "figuras"
        if criar:
            pasta.mkdir(parents=True, exist_ok=True)
        return pasta

    def trabalho_ao_lado(self) -> bool:
        """Pasta de trabalho ao lado do arquivo do projeto (escolha do usuário; padrão: pasta local do programa)."""
        return self.cfg.value("trabalho/ao_lado", "0") == "1"

    def definir_trabalho_ao_lado(self, on: bool):
        """⚙ › Pasta de trabalho ao lado do arquivo: grava a escolha e muda a pasta do projeto aberto."""
        from nucleo import pasta_trabalho as PT
        self.cfg.setValue("trabalho/ao_lado", "1" if on else "0")
        PT.AO_LADO = bool(on)
        if self.proj:
            self.proj.pasta_trabalho = PT.padrao(self.proj.arquivo)

    def barra_estado(self, estado: str | None, editando: str = "", cor: str = "#1565c0"):
        """Barra de status do SOLIDWORKS (embaixo, à direita): estado do esboço e o que está sendo editado."""
        if not hasattr(self, "_sb_estado"):
            self._sb_estado, self._sb_edit = QLabel(), QLabel()
            for w in (self._sb_estado, self._sb_edit):
                w.setContentsMargins(10, 0, 10, 0)
                self.statusBar().addPermanentWidget(w)
        self._sb_estado.setVisible(estado is not None)
        self._sb_edit.setVisible(estado is not None)
        if estado is not None:
            self._sb_estado.setText(estado)
            self._sb_estado.setStyleSheet(f"color: {cor}; font-weight: 600;")
            self._sb_edit.setText(editando)

    def print_janela(self, arq: str | None = None) -> str | None:
        """Print da janela inteira (painéis + vista 3D), como aparece na tela."""
        if arq is None:
            sug = str(self._pasta_figuras(criar=False) / "janela.png") if self.proj else "janela.png"
            arq, _ = QFileDialog.getSaveFileName(self, "Print da janela", sug, "PNG (*.png)")
            if not arq:
                return None
        from PySide6.QtGui import QImage, QPainter
        ed = getattr(self, "editor", None)
        if ed is not None and ed.isVisibleTo(self):           # janela fora da tela (--print): a aba atual adiada
            ed._carregar_pendente(forcar=True)                # do editor sairia vazia no print
        rp = getattr(self, "res_painel", None)
        if rp is not None and rp.isVisibleTo(self):           # e a aba Resultados adiada (modelo grande)
            rp.preencher_pendente()
        QApplication.processEvents()
        img = self.grab().toImage()
        if self.proj:                                     # a vista OpenGL não sai no grab(): renderiza e cola no lugar
            from PySide6.QtCore import QPoint, QRect
            vi = self.vista.interactor                    # só o retângulo da vista (a alça do painel fica à vista)
            r = QRect(vi.mapTo(self, QPoint(0, 0)), vi.size())
            esc = img.width() / max(self.width(), 1)
            import tempfile                                # temporário do sistema: nada na pasta do usuário
            fd, tmp = tempfile.mkstemp(suffix=".png", prefix="openfrim_vista_")
            import os
            os.close(fd)
            off = pv.Plotter(off_screen=True, window_size=(int(r.width() * esc), int(r.height() * esc)))
            from interface import fundo_vista as FV            # print da janela: o fundo escolhido (preto…)
            FV.pintar(off, self.cfg, self.tema)
            self.desenhar(pl=off)
            self._mesma_camera(off)
            self._faixa_fig = LF.separar(off)             # legendas numa faixa, fora do modelo
            off.screenshot(tmp)
            off.close()
            pin = QPainter(img)
            pin.drawImage(int(r.x() * esc), int(r.y() * esc), QImage(tmp))
            pin.end()
            Path(tmp).unlink(missing_ok=True)
        img.save(arq)
        self.log(f"Print da janela: {arq}")
        return arq

    def titulos_figura(self) -> tuple[str, str, str]:
        """(título da vista sem a deformação, texto da deformação, título da legenda) — o que a imagem levaria."""
        cab = getattr(self, "_cab_atual", "") or ""
        dfm = getattr(self, "_txt_deformacao", "") or ""
        if dfm and f" — {dfm}; " in cab:
            cab = cab.replace(f" — {dfm}; ", " — ", 1)
        elif dfm and f" — {dfm}" in cab:
            cab = cab.replace(f" — {dfm}", "", 1)
        return cab, dfm, (getattr(self, "_titulo_legenda_atual", "") or "").replace("\n", " ")

    def salvar_figura(self, arq: str | None = None, legenda: str | None = None, perguntar: bool = False,
                      tamanho=(2000, 1250), titulos: tuple | None = None) -> str | None:
        """Só a vista 3D, renderizada de novo em alta resolução (mesma câmera, mesmos rótulos). titulos = (título da
        imagem, título da legenda) — None = os da tela; perguntar abre o diálogo para editá-los."""
        if not self.proj:
            return None
        if perguntar:
            if titulos is None:                           # título da imagem e da legenda, editáveis (09/dez)
                from interface.titulo_figura import DialogoTituloFigura
                d = DialogoTituloFigura(self, *self.titulos_figura())
                if d.exec() != QDialog.Accepted:
                    return None
                titulos = d.titulos()
            arq, _ = QFileDialog.getSaveFileName(self, "Imagem da vista", str(self._pasta_figuras(criar=False) /
                                                 f"figura_{len(self.figuras) + 1:02d}.png"), "PNG (*.png)")
            if not arq:
                return None
        arq = arq or str(self._pasta_figuras() / f"figura_{len(self.figuras) + 1:02d}.png")
        off = pv.Plotter(off_screen=True, window_size=tamanho)
        off.set_background("white")
        self._tema_render = "claro"                       # figura de relatório: sempre fundo branco e texto preto
        self._titulo_fig, self._titulo_legenda_fig = titulos if titulos else (None, None)
        try:
            self.desenhar(pl=off)
        finally:
            self._tema_render = None
            self._titulo_fig = self._titulo_legenda_fig = None
        self._mesma_camera(off)
        self._faixa_fig = LF.separar(off)                 # legendas numa faixa, fora do modelo
        off.screenshot(arq)
        off.close()
        legenda = legenda or f"{self.cb_combo.currentText()} — {self.cb_vista.currentText()}"
        self.figuras.append((arq, legenda))
        self.log(f"Figura salva: {arq}")
        return arq

    def barras_na_tela(self) -> list:
        """Barras cujo meio aparece na vista 3D agora (para escolher o detalhe: aproxima a vista e pega a região)."""
        m = self.proj.sap
        ren = self.vista.renderer
        w, h = ren.GetSize()
        out = []
        for f, b in m.barras.items():
            q = (m.juntas[b["i"]] + m.juntas[b["j"]]) / 2
            ren.SetWorldPoint(*q, 1.0)
            ren.WorldToDisplay()
            x, y, _ = ren.GetDisplayPoint()
            if 0 <= x <= w and 0 <= y <= h:
                out.append(f)
        return out

    def _escolher_vistas_fig(self):
        """Diálogo das vistas (geral + detalhes: grupo, região da tela, retângulo…) → lista de vistas ou None."""
        from interface.figura_ui import DialogoFigura
        d = DialogoFigura(self, self.proj.sap, {f: r["razao"] for f, r in self.aisc.items()},
                          getattr(self, "_fontes_fig", None), self.barras_na_tela, self.barra_sel)
        if not d.exec():
            return None
        self._fontes_fig = d.fontes()                     # lembra os detalhes para a próxima figura
        return d.vistas()

    def _opcoes_fig(self, vistas) -> dict:
        """Edições guardadas da figura (editor). Se as vistas mudaram, as que se referem a uma vista ('v0:…') saem."""
        ass, op = getattr(self, "_op_fig", (None, {}))
        if ass == _assinatura(vistas):
            return op
        return {k: ({c: x for c, x in v.items() if not c.startswith("v")} if isinstance(v, dict) else
                    [c for c in v if not str(c).startswith("v")] if isinstance(v, list) else v) for k, v in op.items()}

    def figura_utilizacao(self, arq: str | None = None, mostrar: bool = False, vistas=None,
                          escolher: bool = False) -> str | None:
        """Saída dos resultados como nas memórias: planta com U por barra (nucleo.figura_razao); vai para o relatório.
        escolher: abre antes o diálogo das vistas; mostrar: abre o editor da figura (interface.figura_editor), que
        regrava a figura com as edições ao clicar em "Usar no relatório" e as guarda para a próxima vez."""
        from nucleo.figura_razao import figura_utilizacao
        if not self.proj:
            return None
        if not self.aisc:
            QMessageBox.information(self, "Figura de utilização", "Verifique pela norma primeiro (F6).")
            return None
        if escolher and vistas is None:
            vistas = self._escolher_vistas_fig()
            if vistas is None:
                return None
        from nucleo.figura_razao import plano_automatico, vistas_padrao
        razoes = {f: r["razao"] for f, r in self.aisc.items()}
        if vistas is None:                                # resolvidas aqui: as edições guardadas ficam ligadas a elas
            vistas = vistas_padrao(self.proj.sap, razoes, plano_automatico(self.proj.sap))
        pior = next(iter(self.aisc.values()))
        dados = {"m": self.proj.sap, "razoes": razoes, "vistas": vistas,
                 "norma": pior.get("norma") or norma_do_modelo(self.proj.sap), "metodo": pior.get("metodo", "ASD"),
                 "combos": self.proj.combos_aco()}
        arq = arq or str(self._pasta_figuras() / "utilizacao.png")
        leg = f"Índice de utilização por barra ({dados['norma']}, {dados['metodo']}) — envoltória das combinações."

        def gravar(op, vs):
            figura_utilizacao(dados["m"], dados["razoes"], arq, vistas=vs, norma=dados["norma"],
                              metodo=dados["metodo"], combos=dados["combos"], opcoes=op)
            self._op_fig = (_assinatura(vs), op)
            self.figuras = [f for f in self.figuras if f[0] != arq] + [(arq, leg)]
            self.log(f"Figura de utilização: {arq}")
            return arq
        gravar(self._opcoes_fig(vistas), vistas)
        if mostrar:
            from interface.figura_editor import EditorFigura
            d = EditorFigura(self, dados, self._opcoes_fig(vistas), ao_usar=gravar,
                             escolher_vistas=self._escolher_vistas_fig)
            d.show()
            self._dlg_fig = d
        return arq

    def _mesma_camera(self, off):
        if self.vista.iren is None and self._camera != "esboco":
            self.camera(self._camera, off)
        else:
            off.camera_position = self.vista.camera_position
            off.camera.parallel_projection = self.vista.camera.parallel_projection
            off.camera.parallel_scale = self.vista.camera.parallel_scale


def _assinatura(vistas) -> str:
    """Identifica um conjunto de vistas (título, barras, plano), para saber se as edições guardadas ainda valem."""
    return repr([(v.get("titulo"), sorted(map(str, v["barras"])) if v.get("barras") is not None else None,
                  v.get("plano")) for v in vistas])
