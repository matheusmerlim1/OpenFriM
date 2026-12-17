"""Aba Cargas (padrões e cargas) do editor do modelo."""
from __future__ import annotations
import re
import numpy as np
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QMessageBox, QVBoxLayout, QWidget
from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao
from interface.editor_abas.constantes import DIRS
from interface.editor_abas.tabela_modelo import TabelaModelo
from interface.editor_abas.util import ComboAdiado, Tabela, botao, combo, fmt, num

_KN = lambda v: fmt(v / 1e3)          # noqa: E731 — N → kN (formatado só quando a célula aparece)
_KNM = lambda v: fmt(v / 1e6)         # noqa: E731 — N·mm → kN·m
_MM = lambda v: fmt(v, 1)             # noqa: E731


class CargasEditorMixin:
    """Aba Cargas (padrões e cargas) do editor do modelo. (parte de EditorModelo)."""

    # ---- cargas ------------------------------------------------------------------------------------------------
    def _aba_cargas(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("Padrões de carga (multiplicador do peso próprio: 1 no padrão de carga permanente). "
                           "Tipo = Design Type do SAP2000 (Dead, Live, Wind…): é com ele que a aba Norma gera as "
                           "combinações de cada norma."))
        self.t_pad = Tabela(["Padrão", "Peso próprio ×", "Tipo"], so_leitura=(0,))
        self.t_pad.cellChanged.connect(self._pad_editado)
        self.t_pad.setMaximumHeight(120)
        v.addWidget(self.t_pad)
        h = QHBoxLayout()
        self.e_pad = QLineEdit("LIVE")
        h.addWidget(self.e_pad)
        h.addWidget(botao("Novo padrão", self._novo_padrao))
        h.addWidget(botao("Remover selecionado", self._remover_padrao))
        v.addLayout(h)
        v.addWidget(QLabel("Cargas nodais (eixos globais; gravidade = −Z)"))
        self.t_cn = TabelaModelo(["Padrão", "Nó", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)", "Mz (kN·m)"],
                                 formatos={2: _KN, 3: _KN, 4: _KN, 5: _KNM, 6: _KNM, 7: _KNM})
        self.t_cn.cellChanged.connect(lambda *_: self._cargas_editadas())
        v.addWidget(self.t_cn)
        h = QHBoxLayout()
        h.addWidget(botao("Nova carga nodal", lambda: self._nova_linha_carga(self.t_cn)))
        h.addWidget(botao("Colar do Excel", lambda: self.colar(self.t_cn)))
        h.addWidget(botao("Remover", lambda: self._remover_linhas(self.t_cn)))
        v.addLayout(h)
        v.addWidget(QLabel("Cargas distribuídas nas barras (Gravity = para baixo; a/b a partir do nó I; b vazio = L)"))
        self.t_cd = TabelaModelo(["Padrão", "Barra", "Direção", "q início (kN/m)", "q fim (kN/m)", "a (mm)", "b (mm)"],
                                 formatos={3: fmt, 4: fmt, 5: _MM, 6: _MM})
        self.t_cd.cellChanged.connect(lambda *_: self._cargas_editadas())
        v.addWidget(self.t_cd)
        h = QHBoxLayout()
        h.addWidget(botao("Nova carga distribuída", lambda: self._nova_linha_carga(self.t_cd)))
        h.addWidget(botao("Colar do Excel", lambda: self.colar(self.t_cd)))
        h.addWidget(botao("Remover", lambda: self._remover_linhas(self.t_cd)))
        v.addLayout(h)
        self._aba(w, "Cargas")

    def _combo_pad(self, atual):
        """Caixa do padrão da carga — adiada (Tabela.preencher): modelo com 100 000 cargas nodais criava 100 000
        caixas ao abrir (~15 min, 17/dez)."""
        return ComboAdiado(list(self.m.padroes), atual, lambda _: self._cargas_editadas())

    def _carregar_cargas(self):
        from nucleo.normas.combinacoes import TIPOS_SAP
        self.t_pad.preencher([[p.nome, fmt(p.peso_proprio),
                               combo(TIPOS_SAP, M.tipo_padrao(p), lambda t, nm=p.nome: self._tipo_padrao(nm, t))]
                              for p in self.m.padroes.values()])
        cn, cd = [], []
        for p in self.m.padroes.values():
            for j, F in p.nos:                     # números crus: a tabela formata só o que aparece (TabelaModelo)
                cn.append([self._combo_pad(p.nome), j, *F[:6]])
            for c in p.barras:
                for a, b, qa, qb in c.trechos:
                    cd.append([self._combo_pad(p.nome), c.barra,
                               ComboAdiado(DIRS, M.direcao_nome(c.direcao), lambda _: self._cargas_editadas()),
                               qa, qb, a, b])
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
                    raise ValueError(f"linha {n + 1}: padrão '{c[0]}' não existe (crie na tabela de padrões)")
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

    def _pad_editado(self, i, k):
        try:
            self.m.padroes[self.t_pad.texto(i, 0)].peso_proprio = num(self.t_pad.texto(i, 1))
            self._editou()
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _tipo_padrao(self, nm, tipo):
        self.m.padroes[nm].tipo = tipo
        self._editou()

    def _novo_padrao(self):
        nm = self.e_pad.text().strip().replace(" ", "_")
        if nm and nm not in self.m.padroes:
            self.m.padroes[nm] = Padrao(nm)
            self._editou(True)

    def _remover_padrao(self):
        for i in self.t_pad.linhas_selecionadas():
            nm = self.t_pad.texto(i, 0)
            usado = [c for c, d in self.m.combos.items() if any(k == nm for k, _ in d["casos"])]
            if usado:
                QMessageBox.information(self, "Padrões", f"'{nm}' está nas combinações {', '.join(usado)}.")
                continue
            self.m.padroes.pop(nm)
        self._editou(True)
