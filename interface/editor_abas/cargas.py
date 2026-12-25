"""Aba Cargas (padrões e cargas) do editor do modelo: tabelas só de consulta à direita; padrões, cargas por clique,
colar do Excel e remover no painel de edição da esquerda (interface/editor_abas/edicao.py, 22/dez). Duplo clique
numa carga nodal/distribuída abre o painel de cargas com ela (interface/janela/carga_clique.py)."""
from __future__ import annotations
import re
import numpy as np
from PySide6.QtWidgets import QGridLayout, QGroupBox, QLabel, QLineEdit, QMessageBox, QVBoxLayout, QWidget
from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao
from interface.editor_abas.constantes import DIRS
from interface.editor_abas.tabela_modelo import TabelaModelo
from interface.editor_abas.util import Tabela, botao, fmt, num

_KN = lambda v: fmt(v / 1e3)          # noqa: E731 — N → kN (formatado só quando a célula aparece)
_KNM = lambda v: fmt(v / 1e6)         # noqa: E731 — N·mm → kN·m
_MM = lambda v: fmt(v, 1)             # noqa: E731


class CargasEditorMixin:
    """Aba Cargas (padrões e cargas) do editor do modelo. (parte de EditorModelo)."""

    # ---- cargas ------------------------------------------------------------------------------------------------
    def _aba_cargas(self):
        w = QWidget()
        v = QVBoxLayout(w)
        lb = QLabel("Padrões de carga (peso próprio × : 1 no padrão de carga permanente; Tipo = Design Type do "
                    "SAP2000, com que a aba Norma gera as combinações).")
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.t_pad = Tabela(["Padrão", "Peso próprio ×", "Tipo"], consulta=True)
        self.t_pad.setMaximumHeight(120)
        v.addWidget(self.t_pad)
        v.addWidget(QLabel("Cargas nodais (eixos globais; gravidade = −Z)"))
        self.t_cn = TabelaModelo(["Padrão", "Nó", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)", "Mz (kN·m)"],
                                 formatos={2: _KN, 3: _KN, 4: _KN, 5: _KNM, 6: _KNM, 7: _KNM}, consulta=True)
        v.addWidget(self.t_cn)
        v.addWidget(QLabel("Cargas distribuídas nas barras (a/b a partir do nó I)"))
        self.t_cd = TabelaModelo(["Padrão", "Barra", "Direção", "q início (kN/m)", "q fim (kN/m)", "a (mm)", "b (mm)"],
                                 formatos={3: fmt, 4: fmt, 5: _MM, 6: _MM}, consulta=True)
        v.addWidget(self.t_cd)
        self._cn_chaves, self._cd_chaves = [], []        # linha → chave da árvore ("nodal"/"dist", padrão, índice…)
        self._consulta(v, "Cargas", [self.t_pad, self.t_cn, self.t_cd])
        f = self._form("Cargas")
        g = QGroupBox("Padrões de carga")
        gl = QGridLayout(g)
        self.e_pad = QLineEdit("LIVE")
        gl.addWidget(self.e_pad, 0, 0)
        gl.addWidget(botao("Novo padrão", self._novo_padrao), 0, 1)
        bt = botao("Remover o padrão selecionado", self._remover_padrao)
        bt.setToolTip("Remove o padrão selecionado na tabela de padrões (à direita), se não estiver em combinação")
        gl.addWidget(bt, 1, 0, 1, 2)
        f.addWidget(g)
        for t, titulo, tipo, rot in ((self.t_cn, "Cargas nodais", "no", "Força no nó… (painel de cargas)"),
                                     (self.t_cd, "Cargas distribuídas", "dist", "Distribuída na barra…")):
            g = QGroupBox(titulo)
            gl = QGridLayout(g)
            bt = botao(rot, lambda _=False, t=t, tipo=tipo: self._nova_carga_painel(t, tipo))
            bt.setToolTip("Abre o painel de cargas: clique nos nós/barras da vista, direção e valor")
            gl.addWidget(bt, 0, 0, 1, 2)
            bt = botao("Colar do Excel", lambda _=False, t=t: self.colar(t))
            bt.setToolTip("Linhas copiadas do Excel, colunas na ordem da tabela à direita (tabulação ou ';')")
            gl.addWidget(bt, 1, 0)
            bt = botao("Remover selecionadas", lambda _=False, t=t: self._remover_linhas(t))
            bt.setToolTip("Remove as cargas selecionadas nesta tabela (à direita)")
            gl.addWidget(bt, 1, 1)
            f.addWidget(g)
        self._aba(w, "Cargas")

    def _nova_carga_painel(self, t, tipo: str):
        """Carga nova pelo painel de cargas da janela; editor solto (sem janela): linha zerada, como antes."""
        jan = self._janela_principal()
        if jan is not None and hasattr(jan, "abrir_carga_clique"):
            return jan.abrir_carga_clique(tipo)
        return self._nova_linha_carga(t)

    def _carregar_cargas(self):
        self.t_pad.preencher([[p.nome, fmt(p.peso_proprio), M.tipo_padrao(p)] for p in self.m.padroes.values()])
        cn, cd = [], []
        self._cn_chaves, self._cd_chaves = [], []
        for p in self.m.padroes.values():
            for k, (j, F) in enumerate(p.nos):    # números crus: a tabela formata só o que aparece (TabelaModelo)
                cn.append([p.nome, j, *F[:6]])
                self._cn_chaves.append(("nodal", p.nome, k))
            for k, c in enumerate(p.barras):
                d = M.direcao_nome(c.direcao)
                for t, (a, b, qa, qb) in enumerate(c.trechos):
                    cd.append([p.nome, c.barra, d, qa, qb, a, b])
                    self._cd_chaves.append(("dist", p.nome, k) + ((t,) if t else ()))
        self.t_cn.preencher(cn)
        self.t_cd.preencher(cd)

    def _cargas_editadas(self):
        """As tabelas são a fonte: refaz as cargas de todos os padrões a partir delas."""
        try:
            nos = {p: [] for p in self.m.padroes}
            barras = {p: [] for p in self.m.padroes}
            for i in range(self.t_cn.rowCount()):
                j = int(num(self.t_cn.texto(i, 1)))
                if j not in self.m.juntas:
                    raise ValueError(f"carga nodal: nó {j} não existe")
                F = [num(self.t_cn.texto(i, k)) * 1e3 for k in (2, 3, 4)] + \
                    [num(self.t_cn.texto(i, k)) * 1e6 for k in (5, 6, 7)]
                nos[self.t_cn.texto(i, 0)].append((j, np.array(F)))
            for i in range(self.t_cd.rowCount()):
                f = int(num(self.t_cd.texto(i, 1)))
                if f not in self.m.barras:
                    raise ValueError(f"carga distribuída: barra {f} não existe")
                b = self.m.barras[f]
                L = float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
                a = num(self.t_cd.texto(i, 5))
                bb = num(self.t_cd.texto(i, 6)) if self.t_cd.texto(i, 6).strip() else L
                qa = num(self.t_cd.texto(i, 3))
                qb = num(self.t_cd.texto(i, 4)) if self.t_cd.texto(i, 4).strip() else qa
                if not 0 <= a < bb <= L + 1e-6:
                    raise ValueError(f"carga distribuída na barra {f}: trecho {a}–{bb} fora de 0–{L:.0f} mm")
                barras[self.t_cd.texto(i, 0)].append(CargaBarra(f, DIRECOES[self.t_cd.texto(i, 2)],
                                                                [(a, bb, qa, qb)]))
        except Exception as e:  # noqa: BLE001
            return self._erro(e)
        for p in self.m.padroes.values():
            p.nos, p.barras = nos[p.nome], barras[p.nome]
        self._editou()

    def _nova_linha_carga(self, t):
        if not self.m.padroes:
            return
        pad = next(iter(self.m.padroes))
        if t is self.t_cn:
            j = next(iter(sorted(self.m.juntas)), None)
            if j is None:
                return self._erro("crie um nó antes")
            self.m.padroes[pad].nos.append((j, np.zeros(6)))
        else:
            f = next(iter(sorted(self.m.barras)), None)
            if f is None:
                return self._erro("crie uma barra antes")
            M.carga_distribuida(self.m, pad, f, "Gravity", 0.0)
        self._editou(True)

    def colar(self, t, texto: str | None = None) -> int:
        """Linhas copiadas do Excel (colunas na ordem da tabela, separadas por tabulação ou ';') → cargas novas."""
        from PySide6.QtWidgets import QApplication
        texto = QApplication.clipboard().text() if texto is None else texto
        novas = []
        try:
            for n, ln in enumerate(l for l in texto.splitlines() if l.strip()):
                c = [x.strip() for x in re.split(r"	|;", ln)]
                if c[0] not in self.m.padroes:
                    if n == 0:                                 # cabeçalho copiado junto
                        continue
                    raise ValueError(f"linha {n + 1}: padrão '{c[0]}' não existe (crie em Padrões de carga)")
                if t is self.t_cn:
                    j = int(num(c[1]))
                    if j not in self.m.juntas:
                        raise ValueError(f"linha {n + 1}: nó {j} não existe")
                    F = [num(x) for x in (c[2:8] + [""] * 6)[:6]]
                    novas.append(lambda c0=c[0], j=j, F=F: self.m.padroes[c0].nos.append(
                        (j, np.array([v * 1e3 for v in F[:3]] + [v * 1e6 for v in F[3:]]))))
                else:
                    f = int(num(c[1]))
                    if f not in self.m.barras:
                        raise ValueError(f"linha {n + 1}: barra {f} não existe")
                    d = c[2] if c[2] in DIRS else "Gravity"
                    qa = num(c[3])
                    qb = num(c[4]) if len(c) > 4 and c[4] else qa
                    a = num(c[5]) if len(c) > 5 and c[5] else 0.0
                    b = num(c[6]) if len(c) > 6 and c[6] else None
                    novas.append(lambda c0=c[0], f=f, d=d, qa=qa, qb=qb, a=a, b=b:
                                 M.carga_distribuida(self.m, c0, f, d, qa, qb, a, b))
        except Exception as e:  # noqa: BLE001
            self._erro(e)
            return 0
        try:
            for fn in novas:
                fn()
        except Exception as e:  # noqa: BLE001
            self._erro(e)
        self._editou(True)
        return len(novas)

    def _remover_linhas(self, t):
        for i in reversed(t.linhas_selecionadas()):
            t.removeRow(i)
        self._cargas_editadas()
        self.recarregar()

    def _novo_padrao(self):
        """Cria o padrão e o deixa ESCOLHIDO no painel (25/dez: Peso próprio e Tipo, logo acima do botão, continuavam
        editando o padrão anterior — o DEAD virava Live e o padrão novo ficava sem tipo). Alteração pendente do padrão
        anterior é gravada antes da troca."""
        nm = self.e_pad.text().strip().replace(" ", "_")
        if not nm:
            return
        aberto = bool(self._edicao) and self._edicao[0] == "Cargas"
        if aberto and self.edicao_alterada() and not self.aplicar_edicao(False):
            return
        if nm not in self.m.padroes:
            self._marco_desfazer()
            self.m.padroes[nm] = Padrao(nm)
            self._editou(True)
        if aberto:
            self._preencher_painel("Cargas", ("padrao", nm))

    def _remover_padrao(self):
        for i in self.t_pad.linhas_selecionadas():
            nm = self.t_pad.texto(i, 0)
            usado = [c for c, d in self.m.combos.items() if any(k == nm for k, _ in d["casos"])]
            if usado:
                QMessageBox.information(self, "Padrões", f"'{nm}' está nas combinações {', '.join(usado)}.")
                continue
            self.m.padroes.pop(nm)
        self._editou(True)
