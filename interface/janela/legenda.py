"""Legenda de cores (arrastável) e alternância entre linhas e perfis."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from interface.icones import icone
from nucleo.grafico import MARCAS_FATOR


class LegendaMixin:
    """Legenda de cores (arrastável) e alternância entre linhas e perfis. (parte de Janela)."""

    def _legenda(self, pl, ator, vista, titulo, est, tam, fs, lo, hi, limite, minmax):
        """Barra de cores com fundo, título em 2 linhas (resultado + grandeza/unidade), máx./mín. do resultado e
        o limite (fy, esforço de escoamento, flecha admissível) marcado na barra quando cai dentro da escala.
        Na vista principal pode ser arrastada e redimensionada com o mouse; a posição fica salva."""
        og = self.grafico
        if est.maxmin and not (pl is not self.vista and getattr(self, "_limpa_fig", False)):
            self._maxmin(pl, ator, og)
        cor = est.cor_legenda or self._cores()["texto"]          # legenda: cor própria (os valores no modelo: cor_texto)
        lut = ator.mapper.lookup_table
        # rótulos com vírgula (o printf do VTK só faz ponto): as marcas são anotações da tabela de cores
        n = (min(est.n_cores, 10) if est.n_cores else 6)
        notas = {float(v): og.texto(v) for v in np.linspace(lo, hi, n + 1)}
        if est.modo == "fator":                                  # marcas do SAP: 0; 0,5; 0,7; 0,9; 1,0
            notas = {float(v): og.texto(v) for v in MARCAS_FATOR}
            limite = None
        if limite and lo <= limite <= hi:
            nl = self.NOME_LIMITE.get(vista, "fy" if vista.startswith("Tensão") else "escoamento")
            perto = min(notas, key=lambda v: abs(v - limite))
            if abs(perto - limite) < 0.04 * (hi - lo):
                notas.pop(perto)
            notas[float(limite)] = f"{nl} = {og.texto(limite)}"
        try:
            lut.annotations = notas
        except Exception:  # noqa: BLE001 — só visual
            notas = {}
        nome = vista.replace("Tensão de ", "").replace("Deformada", "Deslocamento").replace("Esforço ", "Esforço ")
        un = titulo[titulo.rfind("(") + 1:-1] if titulo.endswith(")") and "(" in titulo else ""
        larg, alt = tam
        pos = self._pos_legenda()
        x, y, w, h = pos if pos else (1 - larg - 0.12, 0.5 - alt / 2, larg + 0.06, alt)
        tit_leg = nome + "\n(" + un + ")" if un else nome
        self._legenda_dados = {"titulo": tit_leg, "lo": float(lo), "hi": float(hi), "mapa": est.mapa,
                               "n_cores": int(est.n_cores), "notas": {float(k): v for k, v in notas.items()},
                               "minmax": (float(minmax[0]), float(minmax[1])), "acima": est.modo == "fator",
                               "maxmin_txt": "Máx.: " + og.texto(minmax[1]) + "\nMín.: " + og.texto(minmax[0])}
        if pl is not self.vista and getattr(self, "_limpa_fig", False):
            return
        if not self.ck_legenda.isChecked():                  # só o modelo colorido (e os valores, se ligados)
            self._legenda_info = None
            if pl is self.vista:
                self._soltar_legenda()
            return
        if pl is self.vista:
            self._titulo_legenda_atual = tit_leg
        elif getattr(self, "_titulo_legenda_fig", None) is not None:   # imagem gerada: título da legenda editado
            tit_leg = self._titulo_legenda_fig
        barra = pl.add_scalar_bar(title=tit_leg, mapper=ator.mapper, vertical=True,
                                  interactive=False, color=cor, font_family=est.fonte.lower(), title_font_size=fs,
                                  label_font_size=max(fs - 2, 4), width=w, height=h, position_x=x, position_y=y,
                                  n_labels=0, outline=False, fill=False, fmt=og.fmt_printf())
        if barra is None:
            return
        if est.modo == "fator":
            try:
                barra.SetDrawAboveRangeSwatch(True)             # > 1: acima do limite (cor própria)
                barra.SetAboveRangeAnnotation("> 1")
            except Exception:  # noqa: BLE001
                pass
        try:
            barra.SetDrawAnnotations(True)
            barra.SetAnnotationTextScaling(False)
            barra.SetFixedAnnotationLeaderLineColor(True)
            barra.SetTextPositionToPrecedeScalarBar()       # anotações (os valores) ficam à direita da barra
            pa = barra.GetAnnotationTextProperty()
            pa.SetColor(pv.Color(cor).float_rgb)
            pa.SetFontFamilyAsString(est.fonte)
            pa.SetFontSize(max(fs - 2, 4))
            pa.SetBold(False)
            pa.SetItalic(False)
            pa.SetShadow(False)
            barra.SetAnnotationLeaderPadding(4)
            barra.SetVerticalTitleSeparation(6)
            barra.SetBarRatio(est.razao_barra() if hasattr(est, "razao_barra") else 0.25)
            barra.SetDrawBackground(True)
            barra.GetBackgroundProperty().SetColor(pv.Color(self._cores().get("rotulo_fundo", "white")).float_rgb)
            barra.GetBackgroundProperty().SetOpacity(0.6)
            barra.SetPosition(x, y)
            barra.SetPosition2(w, h)
        except Exception:  # noqa: BLE001
            pass
        self._legenda_info = ("Máx.: " + og.texto(minmax[1]) + "\nMín.: " + og.texto(minmax[0]), barra)
        pl.add_text(self._legenda_info[0], position=(max(x + 0.45 * w, 0.0), max(y - 0.075, 0.0)), viewport=True,
                    font_size=max(fs - 6, 7), color=cor, font=est.fonte.lower(), name="legenda_maxmin")
        if pl is self.vista:
            self._legenda_arrastavel(pl, barra)

    def _pos_legenda(self):
        v = self.cfg.value("grafico/legenda_pos", "")
        try:
            x, y, w, h = (float(t) for t in str(v).split(";"))
        except ValueError:
            return None
        if not (0 <= x <= 0.98 and 0 <= y <= 0.98 and 0.02 <= w <= 1 and 0.05 <= h <= 1):
            return None
        return x, y, w, h

    def _legenda_arrastavel(self, pl, barra, interactor=None):
        """vtkScalarBarWidget: clicar e arrastar move; arrastar a borda redimensiona (SOLIDWORKS)."""
        from vtkmodules.vtkInteractionWidgets import vtkScalarBarWidget   # não 'import vtk' (abertura lenta)
        self._soltar_legenda()
        if interactor is None:
            iren = getattr(pl, "iren", None)
            interactor = getattr(iren, "interactor", None) if iren is not None else None
        if interactor is None or barra is None:                # vista fora da tela (testes, imagens): sem mouse
            return
        w = vtkScalarBarWidget()
        w.SetInteractor(interactor)
        w.SetScalarBarActor(barra)
        w.SetRepositionable(True)
        w.SetResizable(True)
        w.SetCurrentRenderer(pl.renderer)
        rep = w.GetScalarBarRepresentation()
        rep.SetPosition(*barra.GetPosition())
        rep.SetPosition2(*barra.GetPosition2())
        rep.SetShowBorderToActive()                  # contorno só com o mouse em cima (como o SW)

        def soltou(*_):
            p1, p2 = rep.GetPosition(), rep.GetPosition2()
            self.mover_legenda(p1[0], p1[1], p2[0], p2[1], redesenhar=False)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self, self.desenhar)         # fora do callback do widget (ele é desligado no redesenho)

        w.AddObserver("EndInteractionEvent", soltou)
        w.On()
        self._w_legenda = w

    def _soltar_legenda(self):
        from interface.janela import legenda_caixa
        legenda_caixa.soltar(self)                        # legendas de caixa (perfis, faixas da razão) também
        w = getattr(self, "_w_legenda", None)
        if w is not None:
            try:
                w.Off()
            except Exception:  # noqa: BLE001
                pass
        self._w_legenda = None

    def mover_legenda(self, x=None, y=None, w=None, h=None, redesenhar=True):
        """Posição da legenda (fração da vista, canto inferior esquerdo + largura/altura); None = posição padrão."""
        if x is None:
            self.cfg.remove("grafico/legenda_pos")
            from interface.janela import legenda_caixa
            legenda_caixa.esquecer(self.cfg)                # "legenda padrão" vale para as caixas também
        else:
            x, y = min(max(x, 0.0), 0.95), min(max(y, 0.0), 0.95)
            w, h = min(max(w, 0.03), 1.0), min(max(h, 0.08), 1.0)
            self.cfg.setValue("grafico/legenda_pos", f"{x:.4f};{y:.4f};{w:.4f};{h:.4f}")
        if redesenhar:
            self.desenhar()

    def _ligar_alternancia_perfis(self):
        """Botões Estrutura / Resultados: perfis ↔ linhas, sincronizados com as caixas da Exibição e gravados."""
        for ac, ck, chave, nome in ((self.ac_perfis, self.ck_perfis, "vista/perfis", "Estrutura"),
                                    (self.ac_perfis_res, self.ck_perfis_res, "vista/perfis_res", "Resultados")):
            ac.setCheckable(True)

            def sinc(on, ac=ac, ck=ck, chave=chave, nome=nome):
                ac.blockSignals(True)
                ac.setChecked(on)
                ac.blockSignals(False)
                ac.setText(f"{nome}: {'perfis' if on else 'linhas'}")
                ac.setIcon(icone(("estr_" if nome == "Estrutura" else "res_") + ("perfil" if on else "linha")))
                if ck.isChecked() != on:
                    ck.setChecked(on)
                self.cfg.setValue(chave, "1" if on else "0")
            ac.toggled.connect(sinc)
            ck.toggled.connect(sinc)
            sinc(ck.isChecked())

    def _perfis_visiveis(self) -> bool:
        """Os perfis 3D estão na vista? Com resultado à mostra vale a escolha dos resultados; senão, a da estrutura."""
        vista = self.cb_vista.currentText()
        if self.rodada() is not None and not vista.startswith(("Modelo", "Cargas")):
            return self.ck_perfis_res.isChecked()
        return self.ck_perfis.isChecked()
