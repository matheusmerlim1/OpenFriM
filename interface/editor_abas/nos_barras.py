"""Abas Nós e Barras do editor do modelo: tabelas só de consulta à direita; novo nó, nova barra por coordenadas,
dividir, remover e liberações/molas no painel de edição da esquerda (interface/editor_abas/edicao.py, 22/dez)."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCompleter, QGridLayout, QGroupBox, QLabel, QLineEdit,
    QSpinBox, QVBoxLayout, QWidget)
from nucleo import modelador as M
from interface.editor_abas.constantes import ROTULAS
from interface.editor_abas.util import ComboPreguicoso, botao, fmt, num


class NosBarrasMixin:
    """Abas Nós e Barras do editor do modelo. (parte de EditorModelo)."""

    def _aba_nos(self):
        w = QWidget()
        v = QVBoxLayout(w)
        from interface.editor_abas.tabela_modelo import TabelaModelo   # 17 000 nós: texto só ao mostrar (tempo 3)
        um = lambda x: fmt(x, 1)  # noqa: E731
        self.t_nos = TabelaModelo(["Nó", "X (mm)", "Y (mm)", "Z (mm)", "Apoio"], formatos={1: um, 2: um, 3: um},
                                  consulta=True)
        self.t_nos.horizontalHeader().setStretchLastSection(False)
        v.addWidget(self.t_nos)
        self._consulta(v, "Nós", [self.t_nos])
        f = self._form("Nós")
        caixa = QGroupBox("Novo nó")
        g = QGridLayout(caixa)
        self.e_xyz = [QLineEdit("0") for _ in range(3)]
        for c, (rot, e) in enumerate(zip("XYZ", self.e_xyz)):
            g.addWidget(QLabel(f"{rot} (mm)"), 0, c)
            g.addWidget(e, 1, c)
        g.addWidget(botao("Adicionar nó", self._novo_no), 2, 0, 1, 3)
        f.addWidget(caixa)
        bt = botao("Remover os nós selecionados", self._remover_nos)
        bt.setToolTip("Remove os nós selecionados na tabela Nós (à direita) e as barras ligadas a eles")
        f.addWidget(bt)
        self._aba(w, "Nós")

    def _carregar_nos(self):
        linhas = []
        nomes = {}                                          # restrição → (nome, opções): 1 busca por tipo de apoio
        for j, p in sorted(self.m.juntas.items()):
            r = tuple(self.m.restricoes.get(j, (False,) * 6))
            if r not in nomes:
                nome = next((k for k, v in M.APOIOS.items() if v == r), None)
                if nome is None:                            # restrição própria (ex.: garfo): mostra os graus presos
                    nome = "Restrito: " + " ".join(g for g, x in zip(("U1", "U2", "U3", "R1", "R2", "R3"), r) if x)
                nomes[r] = (nome, list(M.APOIOS) + ([nome] if nome not in M.APOIOS else []))
            linhas.append([j, p[0], p[1], p[2], nomes[r][0]])               # X, Y, Z formatados só ao mostrar
        self.t_nos.preencher(linhas)

    def _apoio(self, j, nome):
        if nome in M.APOIOS:
            M.definir_apoio(self.m, j, M.APOIOS[nome])
            self._editou()

    def _novo_no(self):
        try:
            M.adicionar_no(self.m, *(num(e.text()) for e in self.e_xyz))
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _remover_nos(self):
        for i in self.t_nos.linhas_selecionadas():
            M.remover_no(self.m, int(self.t_nos.texto(i, 0)))
        self._editou(True)

    # ---- barras ------------------------------------------------------------------------------------------------
    def _aba_barras(self):
        w = QWidget()
        v = QVBoxLayout(w)
        from interface.editor_abas.tabela_modelo import TabelaModelo   # 17 000 barras: texto só ao mostrar
        self.t_barras = TabelaModelo(["Barra", "Nó I", "Nó J", "Seção", "Rótula início", "Rótula fim",
                                      "Inserção", "L (mm)", "Liberações / molas"],
                                     formatos={7: lambda L: fmt(L, 0), 8: self._texto_molas}, consulta=True)
        self.t_barras.itemSelectionChanged.connect(self._barra_sel)
        v.addWidget(self.t_barras)
        self._consulta(v, "Barras", [self.t_barras])
        f = self._form("Barras")
        caixa = self.cx_barra_nova = QGroupBox("Nova barra por coordenadas")
        caixa.setToolTip("Início e fim em X, Y, Z (mm) e a seção; cria os nós que faltarem")
        g = QGridLayout(caixa)
        self.e_p1 = [QLineEdit("0") for _ in range(3)]
        self.e_p2 = [QLineEdit("0") for _ in range(3)]
        for es in (self.e_p1, self.e_p2):                # "X, Y, Z" colado num campo: espalha nos três (19/dez)
            for e in es:
                e.setToolTip("mm — vírgula ou ponto decimal; cole \"X, Y, Z\" ou \"X; Y; Z\" num campo só")
                e.editingFinished.connect(lambda es=es: self._colar_ponto(es))
        for c, rot in enumerate("XYZ"):
            g.addWidget(QLabel(f"{rot} (mm)"), 0, c + 1)
        g.addWidget(QLabel("Início"), 1, 0)
        g.addWidget(QLabel("Fim"), 2, 0)
        for c in range(3):
            g.addWidget(self.e_p1[c], 1, c + 1)
            g.addWidget(self.e_p2[c], 2, c + 1)
        self.cb_secao_nova = ComboPreguicoso()            # digitar parte do nome filtra (ex. "W200"); lista ao usar
        self.cb_secao_nova.completer().setFilterMode(Qt.MatchContains)
        self.cb_secao_nova.completer().setCompletionMode(QCompleter.PopupCompletion)
        g.addWidget(QLabel("Seção"), 3, 0)
        g.addWidget(self.cb_secao_nova, 3, 1, 1, 3)
        g.addWidget(botao("Adicionar barra", self._nova_barra), 4, 0, 1, 4)
        f.addWidget(caixa)
        caixa = QGroupBox("Barras selecionadas na tabela")
        g = QGridLayout(caixa)
        bt = botao("Aplicar a seção acima", lambda: self.aplicar_perfil())
        bt.setToolTip("Dá às barras selecionadas na tabela Barras a seção escolhida em \"Nova barra por coordenadas\"")
        g.addWidget(bt, 0, 0, 1, 3)
        g.addWidget(botao("Remover", self._remover_barras), 1, 0, 1, 3)
        self.sp_partes = QSpinBox()
        self.sp_partes.setRange(2, 50)
        g.addWidget(botao("Dividir em", self._dividir), 2, 0)
        g.addWidget(self.sp_partes, 2, 1)
        g.addWidget(QLabel("partes"), 2, 2)
        bt = self.bt_linga = botao("Converter em linga…", lambda: self.linga_barras("converter"))
        bt.setToolTip("Transforma as barras selecionadas em linga: elemento só de tração (cabo de aço, corrente ou "
                      "cinta), sem perfil — tipo, Ø, WLL e EA no diálogo (Ctrl+Z desfaz)")
        g.addWidget(bt, 3, 0, 1, 3)
        bt = self.bt_linga_volta = botao("Voltar a barra comum", lambda: self.linga_barras("desfazer"))
        bt.setToolTip("Linga selecionada volta a ser barra com perfil (trabalha à compressão de novo)")
        g.addWidget(bt, 4, 0, 1, 3)
        f.addWidget(caixa)
        from interface.editor_abas.molas_barra import CaixaMolas
        self.cx_molas = CaixaMolas()
        f.addWidget(self.cx_molas)
        bt = botao("Aplicar liberações e molas", lambda: self.aplicar_molas())
        bt.setToolTip("Grava na(s) barra(s) selecionada(s) as liberações marcadas e a rigidez k digitada (Ctrl+Z "
                      "desfaz)")
        f.addWidget(bt)
        self._aba(w, "Barras")

    def _carregar_barras(self):
        secoes = list(self.m.secoes)
        linhas = []                                      # só texto: a tabela é de consulta (edição à esquerda)
        rot_i, rot_j = {}, {}                            # rótula → nome (o 1º que bate, como o next() de antes)
        for k, v in ROTULAS.items():
            rot_i.setdefault(tuple(x + "I" for x in v), k)
            rot_j.setdefault(tuple(x + "J" for x in v), k)
        for f, b in sorted(self.m.barras.items()):
            L = float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
            ri = rot_i.get(tuple(b["rel_i"]), "—")
            rj = rot_j.get(tuple(b["rel_j"]), "—")
            ins = next((k for k, v in M.INSERCAO.items() if v == b.get("cardinal", 10)), str(b.get("cardinal")))
            linhas.append([f, b["i"], b["j"], b["secao"], ri, rj, ins, L, f])   # L e molas formatados só ao mostrar
        self.t_barras.preencher(linhas)
        atual = self.cb_secao_nova.currentText()

        def lista(cb, secoes=secoes):                    # primeiro as do modelo, depois o catálogo AISC inteiro
            cb.addItems(secoes)
            if secoes:
                cb.insertSeparator(len(secoes))
            cb.addItems([p for p in sorted(M.catalogo(), key=self._ordem_perfil) if p not in secoes])
        self.cb_secao_nova.adiar(lista, atual if atual else (secoes[0] if secoes else "W150X29.8"))

    def _barra_campo(self, f, campo, valor):
        """Um campo de uma barra (seção, rótula início/fim, inserção), com Ctrl+Z."""
        self._marco_desfazer()
        if self._definir_campo_barra(f, campo, valor):
            self._editou()

    def _definir_campo_barra(self, f, campo, valor) -> bool:
        b = self.m.barras[f]
        if campo == "secao":
            b["secao"] = valor
        elif campo == "cardinal":
            if valor not in M.INSERCAO:
                return False
            b["cardinal"] = M.INSERCAO[valor]
        elif campo == "rel_i":
            M.definir_rotulas(self.m, f, tuple(x + "I" for x in ROTULAS[valor]), b["rel_j"])
        else:
            M.definir_rotulas(self.m, f, b["rel_i"], tuple(x + "J" for x in ROTULAS[valor]))
        return True

    def _barra_sel(self):
        sel = self.t_barras.linhas_selecionadas()
        if sel:
            self._mostrar_molas([int(self.t_barras.texto(i, 0)) for i in sel])
        if len(sel) == 1:
            self.barra_escolhida.emit(int(self.t_barras.texto(sel[0], 0)))

    def selecionar_barra(self, f):
        if self.m is not None and f in self.m.barras and hasattr(self, "cx_molas"):
            self._mostrar_molas([f])
        if self._edicao and self._edicao[0] == "Barras" and self.m is not None and f in self.m.barras \
                and not self.edicao_alterada():
            self._preencher_painel("Barras", ("barras", [f]))   # painel Barras aberto: barra clicada na vista
        if "Barras" in getattr(self, "_pendentes", {}):     # aba ainda não preenchida (modelo grande)
            return
        for i in range(self.t_barras.rowCount()):
            if self.t_barras.texto(i, 0) == str(f):
                self.t_barras.blockSignals(True)
                self.t_barras.selectRow(i)
                self.t_barras.blockSignals(False)
                break

    def _colar_ponto(self, es) -> bool:
        """Um dos campos X/Y/Z com as três coordenadas ("1000, 0, 2500", "1000;0;2500", colado de planilha) → uma
        em cada campo. Número só (mesmo com vírgula decimal) fica como está."""
        from nucleo.unidades_texto import ponto_mm
        for e in es:
            t = e.text().strip()
            if not (any(c in t for c in ";\t ") or t.count(",") >= 2):
                continue
            try:
                p = ponto_mm(t)
            except ValueError:
                continue
            for w, v in zip(es, p):
                w.setText(fmt(v, 3))
            return True
        return False

    def _nova_barra(self):
        self._colar_ponto(self.e_p1)
        self._colar_ponto(self.e_p2)
        try:
            sec = self.cb_secao_nova.currentText().strip()
            if sec not in self.m.secoes:
                cat = {k.upper(): k for k in M.catalogo()}
                if sec.upper() not in cat:
                    raise ValueError(f"perfil '{sec}' não existe no modelo nem no catálogo AISC")
                sec = cat[sec.upper()]
                mat = "A36" if "A36" in self.m.materiais else next(iter(self.m.materiais))
                self.m.secoes[sec] = M.secao_catalogo(sec, mat)
                self.cb_secao_nova.setCurrentText(sec)
            p1, p2 = ([num(e.text()) for e in es] for es in (self.e_p1, self.e_p2))
            if np.allclose(p1, p2):
                raise ValueError("início e fim são o mesmo ponto")
            self._marco_desfazer()                       # Ctrl+Z tira a barra (e os nós novos)
            i = M.adicionar_no(self.m, *p1)
            j = M.adicionar_no(self.m, *p2)
            M.adicionar_barra(self.m, i, j, sec)
            for a, b in zip(self.e_p1, self.e_p2):      # próxima barra começa onde esta acabou
                a.setText(b.text())
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def aplicar_perfil(self, barras=None, secao: str | None = None) -> int:
        """Perfil escolhido em "Seção" (do modelo ou do catálogo) → todas as barras selecionadas na tabela."""
        sec = (secao or self.cb_secao_nova.currentText()).strip()
        if sec not in self.m.secoes:
            cat = {k.upper(): k for k in M.catalogo()}
            if sec.upper() not in cat:
                self._erro(f"perfil '{sec}' não existe no modelo nem no catálogo")
                return 0
            sec = cat[sec.upper()]
            self.m.secoes[sec] = M.secao_catalogo(sec, "A36" if "A36" in self.m.materiais else next(iter(self.m.materiais)))
        fs = barras if barras is not None else [int(self.t_barras.texto(i, 0)) for i in self.t_barras.linhas_selecionadas()]
        for f in fs:
            self.m.barras[f]["secao"] = sec
        self._editou(True)
        return len(fs)

    def _remover_barras(self):
        """Barra de andaime/treliça/torre sai como tubo da feature (continua fora quando ela for refeita); as outras
        são apagadas."""
        from nucleo.trelica3d import remover_tubos
        remover_tubos(self.m, [int(self.t_barras.texto(i, 0)) for i in self.t_barras.linhas_selecionadas()])
        self._editou(True)

    def linga_barras(self, modo: str, escolher=None) -> list[int]:
        """Converter em linga / voltar a barra comum as barras selecionadas na tabela (mesmo caminho do menu da
        árvore: diálogo, Ctrl+Z, árvore e vista atualizadas). escolher(diálogo) → bool: testes."""
        from interface import lingas_ui as LU
        jan = self._janela_principal()
        ed = getattr(self, "_edicao", None)                    # painel Barras da esquerda aberto: as dele
        if ed and ed[0] == "Barras" and ed[1] and ed[1][0] == "barras":
            fs = list(ed[1][1])
        else:
            fs = [int(self.t_barras.texto(i, 0)) for i in self.t_barras.linhas_selecionadas()]
        if jan is None or not fs:
            if jan is not None:
                jan.log("Linga: selecione as barras na tabela Barras (ou clique nelas na vista) antes.")
            return []
        if modo == "converter":
            return LU.converter(jan, ("barras", fs), escolher)
        return LU.desfazer(jan, ("barras", fs))

    def _dividir(self):
        for i in self.t_barras.linhas_selecionadas():
            M.dividir_barra(self.m, int(self.t_barras.texto(i, 0)), self.sp_partes.value())
        self._editou(True)

    # ---- liberações e molas (Partial Fixity) ---------------------------------------------------------------------
    def _janela_principal(self):
        """A janela do programa (dona da pilha de desfazer e das unidades); None no editor solto (testes)."""
        w = self.parentWidget()
        while w is not None and not hasattr(w, "marco"):
            w = w.parentWidget()
        return w

    def _opc_unidades(self):
        return getattr(self._janela_principal(), "grafico", None)

    def _marco_desfazer(self):
        jan = self._janela_principal()
        if jan is not None:
            jan.marco()

    def _texto_molas(self, f) -> str:
        from nucleo.molas_unidades import texto_barra
        b = self.m.barras.get(f) if self.m is not None else None
        return texto_barra(b, self._opc_unidades(), lambda x: fmt(x, 4)) if b else "—"

    def _mostrar_molas(self, fs):
        self.cx_molas.unidades(self._opc_unidades())
        self._molas_barras = [f for f in fs if f in self.m.barras]
        if not self._molas_barras:
            return self.cx_molas.mostrar(None)
        n = len(self._molas_barras)
        self.cx_molas.mostrar(self.m.barras[self._molas_barras[0]],
                              f"Barra {self._molas_barras[0]}" if n == 1 else
                              f"{n} barras selecionadas (mostra a {self._molas_barras[0]}; Aplicar grava em todas)")

    def unidades_mudaram(self):
        """Caixa "Unidades" da janela mudou: k na unidade nova (grade e coluna da tabela)."""
        if hasattr(self, "cx_molas"):
            self.cx_molas.unidades(self._opc_unidades())
            self.t_barras.viewport().update()

    def aplicar_molas(self, barras=None) -> int:
        """Liberações e molas da grade → barras (as dadas, as selecionadas na tabela ou a mostrada). Ctrl+Z desfaz."""
        fs = barras if barras is not None else (
            [int(self.t_barras.texto(i, 0)) for i in self.t_barras.linhas_selecionadas()]
            or list(getattr(self, "_molas_barras", [])))
        fs = [f for f in fs if f in self.m.barras]
        if not fs:
            self._erro("selecione uma barra (tabela ou vista) para aplicar as liberações")
            return 0
        self.cx_molas.unidades(self._opc_unidades())
        try:
            ri, rj, molas = self.cx_molas.ler()
        except ValueError as e:
            self._erro(e)
            return 0
        self._marco_desfazer()
        for f in fs:
            M.definir_rotulas(self.m, f, ri, rj, molas=molas)
        self._editou(True)
        self._mostrar_molas(fs)
        jan = self._janela_principal()
        if jan is not None and getattr(jan, "barra_sel", None) in fs:
            jan.selecionar(jan.barra_sel)                   # painel da barra selecionada com as molas novas
        return len(fs)
