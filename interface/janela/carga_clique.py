"""Painel de cargas e fixações (aba 4 Fixações e cargas; pedido de 17/dez, 18/dez: o botão Cargas ▾ — força no nó,
momento no nó, distribuída na barra, concentrada na barra — e o botão Fixação abrem ESTE painel já no tipo; ele
substituiu o PropertyManager antigo de força nos nós, distribuída e fixação). Padrão das ferramentas
(PainelFerramenta: ✓ / Recarregar / ✗) com o tipo, o padrão, a direção (ou os componentes Fx … Mz), o valor, como
repartir (por item, total repartido, pressão × área), o trecho da barra, a carga segundo a norma e, na fixação, o tipo
de apoio, os GDL e o atrito. ✓ aplica e fecha, Recarregar aplica e continua (seleção limpa), Ctrl+Z desfaz. Duplo
clique numa carga/fixação da árvore reabre o painel com ela (editar). A regra de cada tipo fica em
nucleo/carga_clique.py; a parte da vista em interface/janela/carga_clique_vista.py."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QMessageBox, QPushButton

from interface.janela.carga_clique_vista import CargaCliqueVistaMixin
from nucleo import carga_clique as CC
from nucleo.edicao.constantes import APOIOS

TITULO = "Cargas e fixações"            # mensagens; o título do painel é "Fixação" ou "Cargas" (21/dez)
SIM = {"": "Não", "sim": "Sim"}
LIGADO = {"variavel": "trap", "trecho": "sim", "atrito": "sim", "chumbador": "sim"}  # → bool em nucleo/carga_clique


class CargaCliqueMixin(CargaCliqueVistaMixin):
    """Painel de cargas e fixações: abrir (tipo, padrão ou item a editar), campos, aplicar. (parte de Janela)."""

    cc_tipo = None                                # tipo aberto (None = fechado)
    cc_editando = None                            # chave da árvore da carga/fixação sendo editada

    # ---- abrir / fechar ----------------------------------------------------------------------------------------
    def cc_ativo(self) -> bool:
        area = getattr(self, "area_cc", None)
        return self.cc_tipo is not None and area is not None and self.pilha.currentWidget() is area

    def _cc_montar(self):
        from interface.esboco.paineis import rolagem
        from interface.esboco.painel_ferramenta import PainelFerramenta
        from interface.janela.carga_clique_norma import GrupoNorma
        from interface.recolher import tornar_recolhivel
        self.pcc = PainelFerramenta()
        self.cb_cc_tipo = QComboBox()
        for k, t in CC.TIPOS.items():
            self.cb_cc_tipo.addItem(t, k)
        self.cb_cc_tipo.setToolTip("O que aplicar com o clique")
        self.pcc.layout().insertWidget(2, self.cb_cc_tipo)
        bt = QPushButton("Limpar seleção")
        bt.setToolTip("Tira todos os nós/barras da seleção (clicar de novo num item tira só ele)")
        bt.clicked.connect(lambda: self.cc_definir_selecao([]))
        self.pcc.lb_sel.parentWidget().layout().addWidget(bt)
        self.cc_norma = GrupoNorma()
        self.pcc.layout().insertWidget(self.pcc.layout().indexOf(self.pcc.grupo) + 1, self.cc_norma)
        tornar_recolhivel(self.cc_norma)
        self.cc_norma.mudou.connect(self._cc_norma_mudou)
        self.cb_cc_tipo.currentIndexChanged.connect(lambda *_: self._cc_trocar_tipo())
        self.pcc.ok.connect(lambda: self.cc_aplicar(False))
        self.pcc.recarregar.connect(lambda: self.cc_aplicar(True))
        self.pcc.cancelar.connect(self.cc_fechar)
        self.pcc.mudou.connect(self._cc_mudou)
        self.area_cc = rolagem(self.pcc)
        self._cc_par = {"padrao": "", "direcao": "Gravity", "valor": 1.0, "valor_fim": 1.0, "dist": 0.0,
                        "medida": "abs", "variavel": "", "apoio": "Engaste", "gdl": "U1 U2 U3", "reparte": "item",
                        "area": 1.0, "trecho": "", "a": 0.0, "b": 1000.0, "atrito": "", "mu": 0.3,
                        "chumbador": "", "chumb": None,
                        **{k: 0.0 for k in CC.COMPONENTES["no"]}}

    def abrir_carga_clique(self, tipo: str = "no", padrao: str | None = None, editando=None):
        """Abre o painel no tipo (fecha o PropertyManager/esboço que estiverem abertos) e mostra as cargas do padrão.
        editando = chave da árvore (("nodal", p, k), ("dist", p, k), ("pontual", p, k), ("fixacao", j)): o painel
        vem preenchido com ela e ✓ troca a antiga pela nova."""
        from nucleo import carga_clique_editar as E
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
            self._cc_montar()
        if self.pilha.indexOf(self.area_cc) < 0:
            self.pilha.addWidget(self.area_cc)
        m = self.proj.sap
        sel = []
        self._cc_par.update(reparte="item", trecho="", variavel="", atrito="", chumbador="")   # como painel novo
        if editando is not None:
            try:
                tipo, sel, par = E.ler(m, editando)
            except (ValueError, KeyError, IndexError) as e:
                QMessageBox.warning(self, TITULO, f"Não dá para editar este item no painel: {e}")
                return None
            self._cc_par.update({k: (LIGADO[k] if v else "") if k in LIGADO else v for k, v in par.items()})
        if padrao:
            self._cc_par["padrao"] = padrao
        if not padrao and (not self._cc_par["padrao"] or self._cc_par["padrao"] not in m.padroes):
            atual = self.cb_combo.currentText()
            self._cc_par["padrao"] = atual if atual in m.padroes else next(iter(m.padroes), "CARGA")
        self.cc_tipo, self.cc_sel, self._cc_ini, self.cc_editando = tipo, list(sel), None, editando
        self.cb_cc_tipo.blockSignals(True)
        self.cb_cc_tipo.setCurrentIndex(max(0, self.cb_cc_tipo.findData(tipo)))
        self.cb_cc_tipo.blockSignals(False)
        self.cb_cc_tipo.setEnabled(editando is None)               # editando: o tipo é o do item
        self.cc_norma.tipo = None                                   # abrir: a caixa da norma volta desmarcada
        self._cc_carregar()
        self.pilha.setCurrentWidget(self.area_cc)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        self._cc_mostrar_padrao()
        self.log(f"{TITULO} — {CC.TIPOS[tipo]}{' (editar)' if editando else ''}: {self._cc_ajuda()}")
        self.desenhar()
        return self.pcc

    def cc_fechar(self, redesenhar: bool = True):
        if self.cc_tipo is None:
            return
        self.cc_tipo, self.cc_sel, self._cc_ini, self.cc_editando, self._pm_sob = None, [], None, None, None
        self._cc_banda(None)
        self.pilha.setCurrentIndex(0)
        if redesenhar:
            self.desenhar()

    def _cc_ajuda(self) -> str:
        alvo = "nos NÓS" if CC.alvo(self.cc_tipo) == "nos" else "nas BARRAS"
        linha = " ou nas LINHAS (fixa as duas pontas)" if self.cc_tipo == "apoio" else ""
        return (f"clique {alvo}{linha} da vista (clicar de novo tira); Ctrl + arrastar = janela de seleção. A "
                "vista mostra a prévia. ✓ aplica e fecha, Recarregar aplica e continua, ✗ cancela, Ctrl+Z desfaz.")

    # ---- campos ------------------------------------------------------------------------------------------------
    def _cc_campos(self) -> list:
        t, p = self.cc_tipo, self._cc_par
        if t == "sapata":                                           # sapata sob o apoio (22/dez)
            from interface.janela import sapata_painel as SPP
            return SPP.campos(self)
        if t == "apoio":
            ops = {k: k for k in APOIOS if k != "Livre"}
            ops.update({"Livre": "Livre (tirar o apoio)", CC.APOIO_PERSONALIZADO: CC.APOIO_PERSONALIZADO})
            return [("apoio", "Tipo de apoio", "opcao", p["apoio"], ops),
                    ("gdl", "GDL presos (Personalizado)", "texto", p["gdl"], "ex.: U1 U2 U3 R3"),
                    ("atrito", "Deslizante com atrito", "opcao", p["atrito"], SIM),
                    ("mu", "Coeficiente de atrito μ", "num", p["mu"], (0.0, 2.0, "", 3)),
                    ("chumbador", "Base em concreto (chumbadores)", "marcar", p["chumbador"], "sim"),
                    ("fc", "Concreto f'c", "num", self._cc_fc(), (10.0, 120.0, " MPa", 1))]
        un = CC.UNIDADE[t]
        dirs = dict(CC.DIRECOES) if t != "momento" else {k: f"Eixo {v.split()[0].replace('Gravidade', '−Z')}"
                                                         for k, v in CC.DIRECOES.items() if k != "Gravity"}
        if t in CC.COMPONENTES:
            dirs[CC.COMP] = "Componentes (" + ", ".join(k.capitalize() for k in CC.COMPONENTES[t]) + ")"
        d = p["direcao"] if p["direcao"] in dirs else next(iter(dirs))
        campos = [("padrao", "Padrão de carga", "perfil", p["padrao"], list(self.proj.sap.padroes)),
                  ("direcao", "Direção" if t != "momento" else "Eixo do momento", "opcao", d, dirs),
                  ("valor", "Valor" if t != "dist" else "Valor (início)", "num", p["valor"], (-1e6, 1e6, f" {un}", 3))]
        for k in CC.COMPONENTES.get(t, ()):
            campos.append((k, k.capitalize(), "num", p[k], (-1e6, 1e6, " kN" if k[0] == "f" else " kN·m", 3)))
        if t == "dist":
            campos += [("variavel", "Variação", "opcao", p["variavel"], {"": "Uniforme", "trap": "Trapézio"}),
                       ("valor_fim", "Valor no fim", "num", p["valor_fim"], (-1e6, 1e6, f" {un}", 3)),
                       ("trecho", "Onde", "opcao", p["trecho"], {"": "Barra inteira", "sim": "Trecho (de / até)"}),
                       ("a", "De (a partir do nó I)", "num", p["a"], (0, 1e7, " mm", 1)),
                       ("b", "Até", "num", p["b"], (0, 1e7, " mm", 1))]
        if t == "ponto":
            campos += [("medida", "Distância medida em", "opcao", p["medida"],
                        {"abs": "mm a partir do nó I", "rel": "fração de L (0–1)"}),
                       ("dist", "Distância", "num", p["dist"], (0, 1e7, "", 3))]
        reps = {k: v for k, v in CC.REPARTE.items() if k != "pressao" or t == "dist"}
        campos.append(("reparte", "Aplicar", "opcao", p["reparte"] if p["reparte"] in reps else "item", reps))
        if t == "dist":
            campos.append(("area", "Área carregada", "num", p["area"], (0, 1e7, " m²", 3)))
        return campos

    def _cc_carregar(self):
        titulo = {"apoio": "Fixação", "sapata": "Sapata"}.get(self.cc_tipo, "Cargas")
        titulo += " — editar" if self.cc_editando else ""
        self.pcc.carregar(titulo, self._cc_ajuda()[0].upper() + self._cc_ajuda()[1:], self._cc_campos())
        self.cc_norma.setVisible(self.cc_tipo in CC.NORMA and not self.cc_editando)
        if self.cc_tipo in CC.NORMA and self.cc_tipo != self.cc_norma.tipo:
            self.cc_norma.preencher(self.cc_tipo)              # Recarregar não desmarca a norma escolhida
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
        v = self.pcc.valores()
        if "fc" in v:                                               # f'c do painel vai para os dados do chumbador
            self._cc_par["chumb"] = {**(self._cc_par.get("chumb") or {}), "fc": float(v.pop("fc"))}
        self._cc_par.update(v)

    def _cc_habilitar(self):
        """Liga/desliga e mostra/esconde os campos conforme as escolhas (componentes, trapézio, trecho, pressão,
        Personalizado, atrito, norma)."""
        if self.cc_tipo == "sapata":
            from interface.janela import sapata_painel as SPP
            return SPP.habilitar(self)
        c, v, f = self.pcc.campos, self.pcc.valores(), self.pcc.form
        norma = bool(self.cc_norma.id()) if self.cc_tipo in CC.NORMA else False
        comp = v.get("direcao") == CC.COMP
        for k in CC.COMPONENTES["no"]:
            if k in c:
                f.setRowVisible(c[k], comp and not norma)
        if "valor" in c:
            f.setRowVisible(c["valor"], not comp or norma)
            rep, un = v.get("reparte"), CC.UNIDADE[self.cc_tipo]
            c["valor"].setSuffix(" kN/m² (pressão)" if rep == "pressao" else
                                 f" {'kN' if self.cc_tipo == 'dist' else un} (total)" if rep == "total" else f" {un}")
        for k in ("valor", "variavel", "valor_fim", "trecho", "a", "b", "reparte", "area", "medida", "dist"):
            if k in c:
                c[k].setEnabled(not norma)
        if "valor_fim" in c:
            c["valor_fim"].setEnabled(not norma and v["variavel"] == "trap" and v.get("reparte") == "item")
            c["variavel"].setEnabled(not norma and v.get("reparte") == "item")
        if "trecho" in c:
            parte = v["trecho"] == "sim" and v.get("reparte") == "item"
            c["trecho"].setEnabled(not norma and v.get("reparte") == "item")
            for k in ("a", "b"):
                f.setRowVisible(c[k], parte)
            f.setRowVisible(c["area"], v.get("reparte") == "pressao")
        if "gdl" in c:
            c["gdl"].setEnabled(v["apoio"] == CC.APOIO_PERSONALIZADO)
            c["mu"].setEnabled(v["atrito"] == "sim")
            self._cc_chumb_mostrar(v["chumbador"] == "sim")
            f.setRowVisible(c["fc"], v["chumbador"] == "sim")
        if "padrao" in c and v["padrao"] in self.proj.sap.padroes:
            self._cc_mostrar_padrao()

    # ---- chumbador (base em concreto) no apoio ----------------------------------------------------------------
    def _cc_chumb_mostrar(self, ligado: bool):
        """Botão "Dados do chumbador…" e o resumo logo abaixo do f'c (só com "Base em concreto" marcada)."""
        from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
        from nucleo import chumbadores as CH
        if getattr(self, "w_cc_chumb", None) is None:
            self.w_cc_chumb = QWidget()
            lay = QVBoxLayout(self.w_cc_chumb)
            lay.setContentsMargins(0, 0, 0, 0)
            self.bt_cc_chumb = QPushButton("Dados do chumbador…")
            self.bt_cc_chumb.setToolTip("Tipo, arranjo, diâmetro, material, embutimento e concreto — vale para todos "
                                        "os nós selecionados; genérico (ACI 318-19) ou produto de catálogo "
                                        "(EN 1992-4 + ETA); a verificação sai na análise")
            self.bt_cc_chumb.clicked.connect(lambda *_: self.cc_chumb_editar())
            self.lb_cc_chumb = QLabel("")
            self.lb_cc_chumb.setWordWrap(True)
            lay.addWidget(self.bt_cc_chumb)
            lay.addWidget(self.lb_cc_chumb)
        if not ligado:
            self.pcc.usar_extra(None)
            return
        ch = CH.normalizar(self._cc_par.get("chumb"))
        self.lb_cc_chumb.setText(CH.texto(ch) + (" — automático" if ch["auto"] and ch["produto"] != "todos" else ""))
        self.pcc.usar_extra(self.w_cc_chumb, apos="fc")

    def cc_chumb_editar(self, executar: bool = True):
        """Abre a janela do chumbador; OK guarda os dados no painel (gravados no modelo com ✓ / Recarregar).
        executar=False devolve a janela sem abrir (testes)."""
        from interface.chumbador_ui import DialogoChumbador
        dlg = DialogoChumbador(self, self._cc_par.get("chumb"))
        if not executar:
            return dlg
        if dlg.exec():
            self.cc_chumb_definir(dlg.valores())
        return dlg

    def cc_chumb_definir(self, dados: dict):
        self._cc_par["chumb"] = dict(dados)
        if "fc" in self.pcc.campos:                                 # f'c da janela volta ao campo do painel
            self.pcc.definir("fc", self._cc_fc())
        self._cc_mudou()

    def _cc_fc(self) -> float:
        """f'c do concreto (MPa) dos dados do chumbador (padrão de nucleo/chumbadores_dados se ainda não há)."""
        from nucleo import chumbadores_dados as D
        return float((self._cc_par.get("chumb") or {}).get("fc") or D.PADRAO["fc"])

    def _cc_mudou(self):
        self._cc_guardar()
        self._cc_habilitar()
        self._cc_texto_sel()
        self.desenhar()

    def _cc_norma_mudou(self):
        """Carga da norma escolhida: a direção vai para a sugerida pela norma; os campos do valor desligam."""
        c = self.cc_norma.carga()
        if self.cc_norma.isChecked() and c is not None and "direcao" in self.pcc.campos:
            self.pcc.definir("direcao", c.direcao)
        self._cc_mudou()

    def cc_parametros(self) -> dict:
        """Parâmetros do painel no formato de nucleo/carga_clique (listas Sim/Não viram bool; norma = id + params)."""
        par = {**self._cc_par, **{k: v for k, v in self.pcc.valores().items() if k != "fc"}}
        for k, lig in LIGADO.items():
            par[k] = par.get(k) == lig
        if self.cc_tipo in CC.NORMA and getattr(self, "cc_norma", None) is not None and self.cc_norma.id():
            par["norma"], par["cn_par"] = self.cc_norma.id(), self.cc_norma.parametros()
        return par

    def _cc_mostrar_padrao(self):
        """A vista mostra as cargas que já existem no padrão escolhido (junto da prévia)."""
        p = self._cc_par.get("padrao")
        if self.cc_tipo not in ("apoio", "sapata") and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")

    # ---- aplicar -----------------------------------------------------------------------------------------------
    def cc_aplicar(self, continuar: bool = False) -> bool:
        """✓ (continuar=False) aplica e fecha; Recarregar (True) aplica e deixa aberto, seleção limpa."""
        tipo = self.cc_tipo
        if not tipo:
            return False
        self.marco()                                                # Ctrl+Z desfaz
        try:
            msg = CC.aplicar(self.proj.sap, self.cc_tipo, self.cc_sel, self.cc_parametros(), self.cc_editando)
        except ValueError as e:
            if self.esb.historico:
                self.esb.historico.pop()
            self._atualizar_desfazer()
            if getattr(self, "cc_erro_hook", None):
                self.cc_erro_hook(str(e))
            else:
                QMessageBox.warning(self, TITULO, str(e))
            return False
        self.log(msg)
        self.destaque = None
        p = self.cc_parametros().get("padrao", "").strip().replace(" ", "_")
        self.editor.recarregar()
        self._modelo_mudou()
        if continuar:
            self.cc_sel, self.cc_editando = [], None
            self.cb_cc_tipo.setEnabled(True)
            self._cc_par["padrao"] = p or self._cc_par["padrao"]
            self._cc_carregar()                                     # o padrão novo entra na lista
        else:
            self.cc_fechar(redesenhar=False)
        if tipo not in ("apoio", "sapata") and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")
        self.desenhar()
        return True
