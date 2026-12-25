"""Painel de cargas e fixações (aba 5 Fixações e cargas; pedido de 17/dez, 18/dez: o botão Cargas ▾ — força no nó,
momento no nó, distribuída na barra, concentrada na barra — e o botão Fixação abrem ESTE painel já no tipo; ele
substituiu o PropertyManager antigo de força nos nós, distribuída e fixação). Padrão das ferramentas
(PainelFerramenta: ✓ / Recarregar / ✗) com o tipo, o padrão, a direção (ou os componentes Fx … Mz), o valor, como
repartir (por item, total repartido, pressão × área), o trecho da barra, a carga segundo a norma e, na fixação, o tipo
de apoio, os GDL e o atrito. ✓ aplica e fecha, Recarregar aplica e continua (seleção limpa), Ctrl+Z desfaz. Duplo
clique numa carga/fixação da árvore reabre o painel com ela (editar). A regra de cada tipo fica em
nucleo/carga_clique.py; a parte da vista em interface/janela/carga_clique_vista.py; os campos em
interface/janela/carga_clique_campos.py; os GRUPOS (23/dez: vários grupos, cada um com a sua configuração, e a
lista dos nós/barras de cada um) em interface/janela/carga_grupos_ui.py; a cor do padrão em carga_cor.py."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QGroupBox, QHBoxLayout, QMessageBox, QPushButton

from interface.janela.carga_clique_vista import CargaCliqueVistaMixin
from interface.janela.carga_cor import CargaCorMixin
from interface.janela.carga_grupos_ui import CargaGruposMixin, categoria
from nucleo import carga_clique as CC

TITULO = "Cargas e fixações"            # mensagens; o título do painel é "Fixação" ou "Cargas" (21/dez)
LIGADO = {"variavel": "trap", "trecho": "sim", "atrito": "sim", "chumbador": "sim"}  # → bool em nucleo/carga_clique


class CargaCliqueMixin(CargaGruposMixin, CargaCorMixin, CargaCliqueVistaMixin):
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
        from interface.dicas_campos_cargas import registrar
        from interface.recolher import todas
        registrar()                                                 # dicas dos campos novos (23/dez)
        self.pcc = PainelFerramenta()
        # direção "comp" (antes de 23/dez) = modo componentes; outra direção pelo código = modo alinhado a eixo
        self.pcc.apelidos.update({("direcao", CC.COMP): [("modo", "comp")], ("direcao", "*"): [("modo", "eixo")]})
        self.cb_cc_tipo = QComboBox()
        for k, t in CC.TIPOS.items():
            self.cb_cc_tipo.addItem(t, k)
        self.cb_cc_tipo.setToolTip("O que aplicar com o clique")
        self.cc_g_tipo = QGroupBox("Tipo")                         # como "Tipo de membro" no Membro estrutural
        QHBoxLayout(self.cc_g_tipo).addWidget(self.cb_cc_tipo)
        self.pcc.layout().insertWidget(1, self.cc_g_tipo)
        self.cc_norma = GrupoNorma()
        self.pcc.layout().insertWidget(self.pcc.layout().indexOf(self.pcc.grupo) + 1, self.cc_norma)
        self.cc_norma.mudou.connect(self._cc_norma_mudou)
        self.cb_cc_tipo.currentIndexChanged.connect(lambda *_: self._cc_trocar_tipo())
        self.pcc.ok.connect(lambda: self.cc_aplicar(False))
        self.pcc.recarregar.connect(lambda: self.cc_aplicar(True))
        self.pcc.cancelar.connect(self.cc_fechar)
        self.pcc.mudou.connect(self._cc_mudou)
        self._cc_gr_montar()                                        # caixa Grupos + itens do grupo (23/dez)
        todas(self.pcc)                                             # caixas recolhem pelo título, como no Membro
        self.cc_g_itens.setProperty("titulo_base", "Configurações")
        self.area_cc = rolagem(self.pcc)
        self._cc_par = {"padrao": "", "direcao": "Gravity", "valor": 1.0, "valor_fim": 1.0, "dist": 0.0,
                        "modo": "eixo", "sistema": "global", "plano": "", "sentido": "normal", "ang": 0.0,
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
        if editando is not None and editando[0] in ("grupo_carga", "grupo_fixacao"):   # grupo da árvore (23/dez)
            tipo = "apoio" if editando[0] == "grupo_fixacao" else tipo
            padrao = editando[1] if editando[0] == "grupo_carga" else padrao
        elif editando is not None:
            try:
                tipo, sel, par = E.ler(m, editando)
            except (ValueError, KeyError, IndexError) as e:
                QMessageBox.warning(self, TITULO, f"Não dá para editar este item no painel: {e}")
                return None
            self._cc_par.update(self._par_ui(par))
        if padrao:
            self._cc_par["padrao"] = padrao
        if not padrao and (not self._cc_par["padrao"] or self._cc_par["padrao"] not in m.padroes):
            atual = self.cb_combo.currentText()
            self._cc_par["padrao"] = atual if atual in m.padroes else next(iter(m.padroes), "CARGA")
        self.cc_tipo, self.cc_sel, self._cc_ini, self.cc_editando = tipo, list(sel), None, editando
        self.cc_gr_iniciar(tipo, editando)                          # grupos do modelo + o ativo (23/dez)
        self.cb_cc_tipo.setEnabled(editando is None)               # editando: o tipo é o do item
        self.cc_norma.tipo = None                                   # abrir: a caixa da norma volta desmarcada
        self._cc_carregar()
        self.pilha.setCurrentWidget(self.area_cc)
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        self._cc_mostrar_padrao()
        self.log(f"{TITULO} — {CC.TIPOS[self.cc_tipo]}{' (editar)' if editando else ''}: {self._cc_ajuda()}")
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

    # ---- campos (interface/janela/carga_clique_campos.py) --------------------------------------------------------
    def _cc_campos(self) -> list:
        from interface.janela.carga_clique_campos import campos
        return campos(self)

    def _cc_carregar(self):
        titulo = {"apoio": "Fixação", "sapata": "Sapata"}.get(self.cc_tipo, "Cargas")
        titulo += " — editar" if self.cc_editando else ""
        self._cc_carregando = True                                  # montar os campos não "suja" o grupo
        try:
            self.pcc.carregar(titulo, self._cc_ajuda()[0].upper() + self._cc_ajuda()[1:], self._cc_campos())
            novo = not (self.cc_gr_atual() or {}).get("orig")
            self.cc_norma.setVisible(self.cc_tipo in CC.NORMA and not self.cc_editando and novo)
            if self.cc_tipo in CC.NORMA and self.cc_tipo != self.cc_norma.tipo:
                self.cc_norma.preencher(self.cc_tipo)          # Recarregar não desmarca a norma escolhida
            self._cc_habilitar()
        finally:
            self._cc_carregando = False
        self._cc_texto_sel()

    def _cc_trocar_tipo(self):
        """Outro tipo: na mesma categoria o grupo ativo muda de tipo; Fixação ↔ Cargas: os grupos da outra."""
        novo = self.cb_cc_tipo.currentData()
        if novo == self.cc_tipo:
            return
        self._cc_guardar()
        self._cc_gr_salvar()
        if categoria(novo) != categoria(self.cc_tipo):
            if categoria(novo) != "sapata":
                self._cc_gr_carregar_cat(categoria(novo), self._cc_par.get("padrao"))
            ks = self._cc_gr_da_cat(categoria(novo))
            k = next((k for k in ks if not self.cc_grupos[k]["orig"] and not self.cc_grupos[k]["sel"]), None)
            if k is None:
                self.cc_grupos.append(self._cc_gr_novo_dict(novo, self._cc_par))
                k = len(self.cc_grupos) - 1
            self.cc_grupos[k]["tipo"] = novo
            self._cc_gr_ativar(k)
        else:
            if CC.alvo(novo) != CC.alvo(self.cc_tipo):
                self.cc_sel = []
            self.cc_tipo = novo
            self._cc_gr_salvar(sujo=True)
        self._cc_carregar()
        self.desenhar()

    def _cc_guardar(self):
        v = self.pcc.valores()
        if "fc" in v:                                               # f'c do painel vai para os dados do chumbador
            self._cc_par["chumb"] = {**(self._cc_par.get("chumb") or {}), "fc": float(v.pop("fc"))}
        self._cc_par.update(v)

    def _cc_habilitar(self):
        from interface.janela.carga_clique_campos import habilitar
        return habilitar(self)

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
        if self.cc_tipo is None:                                    # sinal atrasado de um campo do painel já fechado
            return
        self._cc_guardar()
        self._cc_gr_salvar(sujo=True)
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
        if par.get("modo") == "comp" and self.cc_tipo in CC.COMPONENTES:
            par["direcao"] = CC.COMP                                # componentes (nucleo/carga_direcoes)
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
        """✓ (continuar=False) aplica e fecha; Recarregar (True) aplica e deixa aberto, seleção limpa. Grava TODOS
        os grupos mudados (interface/janela/carga_grupos_ui)."""
        tipo = self.cc_tipo
        if not tipo:
            return False
        self._cc_guardar()
        self.marco()                                                # Ctrl+Z desfaz
        try:
            msgs = self.cc_gr_aplicar()
        except ValueError as e:
            if self.esb.historico:
                self.esb.historico.pop()
            self._atualizar_desfazer()
            if getattr(self, "cc_erro_hook", None):
                self.cc_erro_hook(str(e))
            else:
                QMessageBox.warning(self, TITULO, str(e))
            return False
        self._cc_cor_aplicar_pendentes()
        for msg in msgs:
            self.log(msg)
        self.destaque = None
        p = self.cc_parametros().get("padrao", "").strip().replace(" ", "_")
        self.editor.recarregar()
        self._modelo_mudou()
        if continuar:
            self.cc_sel, self.cc_editando = [], None
            self.cb_cc_tipo.setEnabled(True)
            self._cc_par["padrao"] = p or self._cc_par["padrao"]
            self.cc_gr_iniciar(tipo if categoria(tipo) == categoria(self.cc_tipo) else self.cc_tipo)
            self._cc_carregar()                                     # o padrão novo entra na lista
        else:
            self.cc_fechar(redesenhar=False)
        if categoria(tipo) == "carga" and p in self.proj.sap.padroes:
            self.cb_combo.setCurrentText(p)
            self.cb_vista.setCurrentText("Cargas")
        self.desenhar()
        return True
