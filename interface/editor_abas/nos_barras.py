"""Abas Nós e Barras do editor do modelo."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCompleter, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QSpinBox, QVBoxLayout, QWidget)
from nucleo import modelador as M
from interface.editor_abas.constantes import ROTULAS
from interface.editor_abas.util import ComboAdiado, ComboPreguicoso, botao, fmt, num


class NosBarrasMixin:
    """Abas Nós e Barras do editor do modelo. (parte de EditorModelo)."""

    def _aba_nos(self):
        w = QWidget()
        v = QVBoxLayout(w)
        from interface.editor_abas.tabela_modelo import TabelaModelo   # 17 000 nós: texto só ao mostrar (tempo 3)
        um = lambda x: fmt(x, 1)  # noqa: E731
        self.t_nos = TabelaModelo(["Nó", "X (mm)", "Y (mm)", "Z (mm)", "Apoio"], so_leitura=(0,),
                                  formatos={1: um, 2: um, 3: um})
        self.t_nos.horizontalHeader().setStretchLastSection(False)
        self.t_nos.cellChanged.connect(self._nos_editados)
        v.addWidget(self.t_nos)
        g = QHBoxLayout()
        self.e_xyz = [QLineEdit("0") for _ in range(3)]
        for rot, e in zip("XYZ", self.e_xyz):
            g.addWidget(QLabel(rot))
            g.addWidget(e)
        g.addWidget(botao("Adicionar nó", self._novo_no))
        v.addLayout(g)
        v.addWidget(botao("Remover nós selecionados (e as barras ligadas)", self._remover_nos))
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
            nome, opcoes = nomes[r]
            c = ComboAdiado(list(opcoes), nome, lambda t, j=j: self._apoio(j, t))
            linhas.append([j, p[0], p[1], p[2], c])                       # X, Y, Z formatados só ao mostrar
        self.t_nos.preencher(linhas)

    def _nos_editados(self, i, k):
        try:
            j = int(self.t_nos.texto(i, 0))
            self.m.juntas[j][k - 1] = num(self.t_nos.texto(i, k))
            self._editou()
        except Exception as e:  # noqa: BLE001
            self._erro(e)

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
                                      "Inserção", "L (mm)", "Liberações / molas"], so_leitura=(0, 7, 8),
                                     formatos={7: lambda L: fmt(L, 0), 8: self._texto_molas})
        self.t_barras.cellChanged.connect(self._barras_editadas)
        self.t_barras.itemSelectionChanged.connect(self._barra_sel)
        v.addWidget(self.t_barras)
        caixa = self.cx_barra_nova = QGroupBox("Nova barra por coordenadas (cria os nós que faltarem)")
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
        g.addWidget(self.cb_secao_nova, 3, 1, 1, 2)
        g.addWidget(botao("Adicionar barra", self._nova_barra), 3, 3)
        v.addWidget(caixa)
        h = QHBoxLayout()
        self.sp_partes = QSpinBox()
        self.sp_partes.setRange(2, 50)
        h.addWidget(botao("Aplicar perfil às selecionadas", lambda: self.aplicar_perfil()))
        h.addWidget(botao("Remover selecionadas", self._remover_barras))
        h.addWidget(botao("Dividir selecionadas em", self._dividir))
        h.addWidget(self.sp_partes)
        h.addWidget(QLabel("partes"))
        v.addLayout(h)
        from interface.editor_abas.molas_barra import CaixaMolas
        self.cx_molas = CaixaMolas()
        v.addWidget(self.cx_molas)
        bt = botao("Aplicar liberações e molas às selecionadas", lambda: self.aplicar_molas())
        bt.setToolTip("Grava na(s) barra(s) selecionada(s) as liberações marcadas e a rigidez k digitada (Ctrl+Z "
                      "desfaz)")
        v.addWidget(bt)
        self._aba(w, "Barras")

    def _carregar_barras(self):
        secoes = list(self.m.secoes)
        linhas = []
        rot_i, rot_j = {}, {}                            # rótula → nome (o 1º que bate, como o next() de antes)
        for k, v in ROTULAS.items():
            rot_i.setdefault(tuple(x + "I" for x in v), k)
            rot_j.setdefault(tuple(x + "J" for x in v), k)
        for f, b in sorted(self.m.barras.items()):
            L = float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
            ri = rot_i.get(tuple(b["rel_i"]), "—")
            rj = rot_j.get(tuple(b["rel_j"]), "—")
            cs = ComboAdiado(secoes, b["secao"], lambda t, f=f: self._barra_campo(f, "secao", t))
            ci = ComboAdiado(ROTULAS, ri, lambda t, f=f: self._barra_campo(f, "rel_i", t))
            cj = ComboAdiado(ROTULAS, rj, lambda t, f=f: self._barra_campo(f, "rel_j", t))
            ins = next((k for k, v in M.INSERCAO.items() if v == b.get("cardinal", 10)), str(b.get("cardinal")))
            cins = ComboAdiado(list(M.INSERCAO) + ([ins] if ins not in M.INSERCAO else []), ins,
                         lambda t, f=f: self._barra_campo(f, "cardinal", t))
            linhas.append([f, b["i"], b["j"], cs, ci, cj, cins, L, f])       # L e molas formatados só ao mostrar
        self.t_barras.preencher(linhas)
        atual = self.cb_secao_nova.currentText()

        def lista(cb, secoes=secoes):                    # primeiro as do modelo, depois o catálogo AISC inteiro
            cb.addItems(secoes)
            if secoes:
                cb.insertSeparator(len(secoes))
            cb.addItems([p for p in sorted(M.catalogo(), key=self._ordem_perfil) if p not in secoes])
        self.cb_secao_nova.adiar(lista, atual if atual else (secoes[0] if secoes else "W150X29.8"))

    def _barra_campo(self, f, campo, valor):
        self._marco_desfazer()
        b = self.m.barras[f]
        if campo == "secao":
            b["secao"] = valor
        elif campo == "cardinal":
            if valor not in M.INSERCAO:
                return
            b["cardinal"] = M.INSERCAO[valor]
        elif campo == "rel_i":
            M.definir_rotulas(self.m, f, tuple(x + "I" for x in ROTULAS[valor]), b["rel_j"])
        else:
            M.definir_rotulas(self.m, f, b["rel_i"], tuple(x + "J" for x in ROTULAS[valor]))
        self._editou()

    def _barras_editadas(self, i, k):
        try:
            f = int(self.t_barras.texto(i, 0))
            n = int(num(self.t_barras.texto(i, k)))
            if n not in self.m.juntas:
                raise ValueError(f"nó {n} não existe")
            self.m.barras[f]["i" if k == 1 else "j"] = n
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _barra_sel(self):
        sel = self.t_barras.linhas_selecionadas()
        if sel:
            self._mostrar_molas([int(self.t_barras.texto(i, 0)) for i in sel])
        if len(sel) == 1:
            self.barra_escolhida.emit(int(self.t_barras.texto(sel[0], 0)))

    def selecionar_barra(self, f):
        if self.m is not None and f in self.m.barras and hasattr(self, "cx_molas"):
            self._mostrar_molas([f])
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
