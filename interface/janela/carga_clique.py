"""Carga por clique (aba 4 Fixações e cargas, pedido de 17/dez): painel no padrão das ferramentas (PainelFerramenta:
✓ / Recarregar / ✗) com o tipo (força no nó, momento no nó, distribuída na barra, concentrada na barra a uma
distância, apoio), o padrão, a direção e o valor; o clique nos nós/barras da vista põe/tira da seleção, Ctrl +
arrastar abre uma janela de seleção, e a vista mostra ANTES de confirmar as setas com o valor (ou o símbolo do
apoio). ✓ aplica e fecha, Recarregar aplica e continua (seleção limpa), Ctrl+Z desfaz. A regra de cada tipo fica
em nucleo/carga_clique.py."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QComboBox, QMessageBox, QRubberBand

from nucleo import carga_clique as CC
from nucleo.edicao.constantes import APOIOS

COR_SEL = "#ff6d00"
COR_PREVIA = "#2e7d32"
ARRASTO_MIN = 5                                   # px: menos que isso é clique, não janela de seleção


class CargaCliqueMixin:
    """Carga por clique: painel, seleção por clique/janela, prévia e aplicação. (parte de Janela)."""

    cc_tipo = None                                # tipo aberto (None = fechado)

    # ---- abrir / fechar ----------------------------------------------------------------------------------------
    def cc_ativo(self) -> bool:
        area = getattr(self, "area_cc", None)
        return self.cc_tipo is not None and area is not None and self.pilha.currentWidget() is area

    def abrir_carga_clique(self, tipo: str = "no"):
        """Abre o painel (fecha o PropertyManager/esboço que estiverem abertos) e mostra as cargas do padrão."""
        from interface.esboco.paineis import rolagem
        from interface.esboco.painel_ferramenta import PainelFerramenta
        if not self.proj:
            self.novo()
        if self.pm_ativo:
            self.fechar_pm(redesenhar=False)
        if self.esb.ativo:
            self.esb.sair(True)
        if self.esb.ferr_solda:
            self.esb.fechar_solda()
        self.voltar_ao_modelo()
        if getattr(self, "pcc", None) is None:
            self.pcc = PainelFerramenta()
            self.cb_cc_tipo = QComboBox()
            for k, t in CC.TIPOS.items():
                self.cb_cc_tipo.addItem(t, k)
            self.cb_cc_tipo.setToolTip("O que aplicar com o clique")
            self.pcc.layout().insertWidget(2, self.cb_cc_tipo)
            self.cb_cc_tipo.currentIndexChanged.connect(lambda *_: self._cc_trocar_tipo())
            self.pcc.ok.connect(lambda: self.cc_aplicar(False))
            self.pcc.recarregar.connect(lambda: self.cc_aplicar(True))
            self.pcc.cancelar.connect(self.cc_fechar)
            self.pcc.mudou.connect(self._cc_mudou)
            self.area_cc = rolagem(self.pcc)
            self._cc_par = {"padrao": "", "direcao": "Gravity", "valor": 1.0, "valor_fim": 1.0, "dist": 0.0,
                            "medida": "abs", "variavel": "", "apoio": "Engaste", "gdl": "U1 U2 U3"}
        if self.pilha.indexOf(self.area_cc) < 0:
            self.pilha.addWidget(self.area_cc)
        m = self.proj.sap
        if not self._cc_par["padrao"] or self._cc_par["padrao"] not in m.padroes:
            atual = self.cb_combo.currentText()
            self._cc_par["padrao"] = atual if atual in m.padroes else next(iter(m.padroes), "CARGA")
        self.cc_tipo, self.cc_sel, self._cc_ini = tipo, [], None
        self.cb_cc_tipo.blockSignals(True)
        self.cb_cc_tipo.setCurrentIndex(max(0, self.cb_cc_tipo.findData(tipo)))
        self.cb_cc_tipo.blockSignals(False)
        self._cc_carregar()
        self.pilha.setCurrentWidget(self.area_cc)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        self._cc_mostrar_padrao()
        self.log(f"Carga por clique — {CC.TIPOS[tipo]}: {self._cc_ajuda()}")
        self.desenhar()
        return self.pcc

    def cc_fechar(self, redesenhar: bool = True):
        if self.cc_tipo is None:
            return
        self.cc_tipo, self.cc_sel, self._cc_ini = None, [], None
        self._cc_banda(None)
        self.pilha.setCurrentIndex(0)
        if redesenhar:
            self.desenhar()

    def _cc_ajuda(self) -> str:
        alvo = "NÓS" if CC.alvo(self.cc_tipo) == "nos" else "BARRAS"
        return (f"clique nos {alvo} da vista (clicar de novo tira); Ctrl + arrastar = janela de seleção. A vista mostra "
                "a prévia com o valor. ✓ aplica e fecha, Recarregar aplica e continua, ✗ cancela, Ctrl+Z desfaz.")

    # ---- campos ------------------------------------------------------------------------------------------------
    def _cc_campos(self) -> list:
        t, p = self.cc_tipo, self._cc_par
        if t == "apoio":
            ops = {k: k for k in APOIOS if k != "Livre"}
            ops.update({"Livre": "Livre (tirar o apoio)", CC.APOIO_PERSONALIZADO: CC.APOIO_PERSONALIZADO})
            return [("apoio", "Tipo de apoio", "opcao", p["apoio"], ops),
                    ("gdl", "GDL presos (Personalizado)", "texto", p["gdl"], "ex.: U1 U2 U3 R3")]
        un = CC.UNIDADE[t]
        dirs = dict(CC.DIRECOES) if t != "momento" else {k: f"Eixo {v.split()[0].replace('Gravidade', '−Z')}"
                                                         for k, v in CC.DIRECOES.items() if k != "Gravity"}
        d = p["direcao"] if p["direcao"] in dirs else next(iter(dirs))
        campos = [("padrao", "Padrão de carga", "perfil", p["padrao"], list(self.proj.sap.padroes)),
                  ("direcao", "Direção" if t != "momento" else "Eixo do momento", "opcao", d, dirs),
                  ("valor", "Valor" if t != "dist" else "Valor (início)", "num", p["valor"], (-1e6, 1e6, f" {un}", 3))]
        if t == "dist":
            campos += [("variavel", "Variação", "opcao", p["variavel"], {"": "Uniforme", "trap": "Trapézio"}),
                       ("valor_fim", "Valor no fim", "num", p["valor_fim"], (-1e6, 1e6, f" {un}", 3))]
        if t == "ponto":
            campos += [("medida", "Distância medida em", "opcao", p["medida"],
                        {"abs": "mm a partir do nó I", "rel": "fração de L (0–1)"}),
                       ("dist", "Distância", "num", p["dist"], (0, 1e7, "", 3))]
        return campos

    def _cc_carregar(self):
        self.pcc.carregar("Carga por clique", self._cc_ajuda()[0].upper() + self._cc_ajuda()[1:], self._cc_campos())
        self._cc_habilitar()
        self._cc_texto_sel()

    def _cc_trocar_tipo(self):
        novo = self.cb_cc_tipo.currentData()
        if novo == self.cc_tipo:
            return
        self._cc_guardar()
        if CC.alvo(novo) != CC.alvo(self.cc_tipo):
            self.cc_sel = []
        self.cc_tipo = novo
        self._cc_carregar()
        self.desenhar()

    def _cc_guardar(self):
        self._cc_par.update(self.pcc.valores())

    def _cc_habilitar(self):
        c = self.pcc.campos
        if "valor_fim" in c:
            c["valor_fim"].setEnabled(c["variavel"].currentData() == "trap")
        if "gdl" in c:
            c["gdl"].setEnabled(c["apoio"].currentData() == CC.APOIO_PERSONALIZADO)
        if "padrao" in c and self.pcc.valores()["padrao"] in self.proj.sap.padroes:
            self._cc_mostrar_padrao()

    def _cc_mudou(self):
        self._cc_guardar()
        self._cc_habilitar()
        self._cc_texto_sel()
        self.desenhar()

    def cc_parametros(self) -> dict:
        """Parâmetros do painel no formato de nucleo/carga_clique (variavel vira bool)."""
        par = {**self._cc_par, **self.pcc.valores()}
        par["variavel"] = par.get("variavel") == "trap"
        return par

    def _cc_mostrar_padrao(self):
        """A vista mostra as cargas que já existem no padrão escolhido (junto da prévia)."""
        p = self._cc_par.get("padrao")
        if self.cc_tipo != "apoio" and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")

    # ---- seleção -----------------------------------------------------------------------------------------------
    def cc_definir_selecao(self, ents):
        self.cc_sel = list(dict.fromkeys(e for e in ents if e is not None))
        self._cc_texto_sel()
        self.desenhar()

    def cc_alternar(self, ent):
        """Clique na vista: entra na seleção; se já estava, sai."""
        if ent is None:
            return
        self.cc_definir_selecao([e for e in self.cc_sel if e != ent] if ent in self.cc_sel else self.cc_sel + [ent])

    def _cc_texto_sel(self):
        from interface.esboco.paineis import acender_recarregar
        nome = "nó(s)" if CC.alvo(self.cc_tipo) == "nos" else "barra(s)"
        ids = ", ".join(map(str, self.cc_sel[:12])) + ("…" if len(self.cc_sel) > 12 else "")
        txt = f"<b>{len(self.cc_sel)} {nome}</b>" + (f": {ids}" if ids else " — clique na vista")
        try:
            av = CC.avisos_parametros(self.cc_tipo, self.cc_parametros())
        except ValueError as e:
            av = [str(e)]
        if av:
            txt += "<br><span style='color:#e65100'>⚠ " + "<br>⚠ ".join(av) + "</span>"
        self.pcc.definir_sel(txt)
        acender_recarregar(self.pcc.bt_recarregar, bool(self.cc_sel))

    def _cc_tela(self) -> dict:
        ren, out = self.vista.renderer, {}
        for j, p in self.proj.sap.juntas.items():
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            out[j] = np.array(ren.GetDisplayPoint()[:2])
        return out

    def cc_na_caixa(self, x0, y0, x1, y1) -> list:
        """Nós dentro da janela (pixels da vista) ou barras com as duas pontas dentro."""
        lo, hi = np.minimum([x0, y0], [x1, y1]), np.maximum([x0, y0], [x1, y1])
        tela = self._cc_tela()
        dentro = {j for j, q in tela.items() if np.all(q >= lo) and np.all(q <= hi)}
        if CC.alvo(self.cc_tipo) == "nos":
            return [j for j in self.proj.sap.juntas if j in dentro]
        return [f for f, b in self.proj.sap.barras.items() if b["i"] in dentro and b["j"] in dentro]

    # ---- mouse (chamado por interface/janela/mouse.py) ----------------------------------------------------------
    def cc_apertou(self, x, y, ctrl: bool) -> bool:
        """Botão esquerdo apertou. True = a vista não deve girar (Ctrl: começa a janela de seleção)."""
        self._cc_ini = (x, y, ctrl)
        return ctrl

    def cc_moveu(self, x, y):
        if self._cc_ini and self._cc_ini[2]:
            self._cc_banda((self._cc_ini[0], self._cc_ini[1], x, y))

    def cc_soltou(self, x, y):
        """Soltou: sem arrastar = clique (põe/tira); Ctrl + arrastar = tudo o que está na janela entra."""
        ini, self._cc_ini = self._cc_ini, None
        self._cc_banda(None)
        if ini is None:
            return
        x0, y0, ctrl = ini
        if max(abs(x - x0), abs(y - y0)) < ARRASTO_MIN:
            self.cc_alternar(self.entidade_na_tela(x, y, CC.alvo(self.cc_tipo)))
        elif ctrl:
            self.cc_definir_selecao(self.cc_sel + self.cc_na_caixa(x0, y0, x, y))

    def _cc_banda(self, caixa):
        """Retângulo da janela de seleção sobre a vista (coordenadas do VTK: origem embaixo, pixels físicos)."""
        w = self.vista.interactor
        if caixa is None:
            if getattr(self, "_cc_rb", None) is not None:
                self._cc_rb.hide()
            return
        if getattr(self, "_cc_rb", None) is None:
            self._cc_rb = QRubberBand(QRubberBand.Rectangle, w)
        r = w.devicePixelRatioF() or 1.0
        x0, y0, x1, y1 = caixa
        h = w.height()
        self._cc_rb.setGeometry(QRect(int(min(x0, x1) / r), int(h - max(y0, y1) / r),
                                      max(1, int(abs(x1 - x0) / r)), max(1, int(abs(y1 - y0) / r))))
        self._cc_rb.show()

    # ---- aplicar -----------------------------------------------------------------------------------------------
    def cc_aplicar(self, continuar: bool = False) -> bool:
        """✓ (continuar=False) aplica e fecha; Recarregar (True) aplica e deixa aberto, seleção limpa."""
        tipo = self.cc_tipo
        if not tipo:
            return False
        self.marco()                                                # Ctrl+Z desfaz
        try:
            msg = CC.aplicar(self.proj.sap, self.cc_tipo, self.cc_sel, self.cc_parametros())
        except ValueError as e:
            if self.esb.historico:
                self.esb.historico.pop()
            self._atualizar_desfazer()
            if getattr(self, "cc_erro_hook", None):
                self.cc_erro_hook(str(e))
            else:
                QMessageBox.warning(self, "Carga por clique", str(e))
            return False
        self.log(msg)
        p = self.cc_parametros().get("padrao", "").strip().replace(" ", "_")
        self.editor.recarregar()
        self._modelo_mudou()
        if continuar:
            self.cc_sel = []
            self._cc_par["padrao"] = p or self._cc_par["padrao"]
            self._cc_carregar()                                     # o padrão novo entra na lista
        else:
            self.cc_fechar(redesenhar=False)
        if tipo != "apoio" and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")
        self.desenhar()
        return True

    # ---- vista -------------------------------------------------------------------------------------------------
    def cc_desenhar(self, pl):
        """Seleção (laranja) e prévia (verde, com o valor) do Carga por clique; realce do Conferir entradas."""
        from interface.janela.conferir_entradas import desenhar_destaque
        desenhar_destaque(self, pl)
        if not self.cc_ativo():
            return
        import pyvista as pv
        m, tam = self.proj.sap, self._tam()
        sel = [e for e in self.cc_sel if e in (m.juntas if CC.alvo(self.cc_tipo) == "nos" else m.barras)]
        if sel and CC.alvo(self.cc_tipo) == "nos":
            pl.add_mesh(pv.PolyData(np.array([m.juntas[j] for j in sel], float)), color=COR_SEL, point_size=16,
                        render_points_as_spheres=True, pickable=False)
        elif sel:
            pts = np.array([[m.juntas[m.barras[f][k]] for k in ("i", "j")] for f in sel], float).reshape(-1, 3)
            pl.add_mesh(self._linhas(pts, np.arange(len(pts)).reshape(-1, 2)), color=COR_SEL, line_width=8,
                        pickable=False)
        try:
            pr = CC.previa(m, self.cc_tipo, sel, self.cc_parametros(), tam)
        except ValueError:
            pr = []
        if not pr:
            return
        if self.cc_tipo == "apoio":
            from interface.simbolos_apoio import desenhar_sap
            s, desce = self._tam_apoio({x["no"] for x in pr})
            desenhar_sap(pl, [(x["restricao"], x["ponto"] - [0, 0, desce]) for x in pr if any(x["restricao"])], s,
                         cor=COR_PREVIA, nome="previa_cc_apoio", largura=3.0)
            return
        caudas = np.array([x["ponto"] for x in pr])
        vetores = np.array([x["vetor"] for x in pr])
        self._setas(pl, caudas, vetores, COR_PREVIA, 0.018 * tam)
        if self.cc_tipo == "momento":                               # seta dupla = momento (regra da mão direita)
            self._setas(pl, caudas, vetores * 0.82, COR_PREVIA, 0.018 * tam)
        if self.cc_tipo == "dist":
            for f in {x["barra"] for x in pr}:
                pts = np.array([x["ponto"] for x in pr if x["barra"] == f])
                pl.add_mesh(pv.lines_from_points(pts), color=COR_PREVIA, line_width=3, pickable=False)
        rot = [(x["ponto"], x["texto"]) for x in pr if x["texto"]]
        if rot:
            self._rotulos(pl, np.array([p for p, _ in rot]), [t for _, t in rot], cor=COR_PREVIA)
