"""Opção "Cinta (só tração)" do PropertyManager do Link (16/dez): fixação (fator de modo M), rigidez axial EA e
fator de segurança 7:1 — a cinta recomendada sai nos resultados (nucleo/cintas.py, tabela em nucleo/cintas_tabela.py)."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QLabel, QWidget
from nucleo import cintas as CI
from nucleo import cintas_tabela as TB
from interface.estudo_pm.textos import _spin, fmt
from interface.tema import ajuda as ajuda_tema

DICA_CINTA = ("Cinta (só tração): o link vira uma cinta de elevação entre os dois pontos — só trabalha esticada. "
              "Comprimida, fica frouxa (sem força) e a análise repete até estabilizar, como os cabos. Nos resultados "
              "(tabela Cintas, Ctrl+T) aparecem a tração máxima, o comprimento, o ângulo com a vertical e a cinta "
              f"comercial recomendada ({TB.NORMA}, poliéster com olhais, FS {TB.FATOR_SEGURANCA}:1).")


class CintaPMMixin:
    """Grupo da cinta dentro do grupo "Tipo de link". (parte de PainelPM)."""

    def _montar_cinta(self, layout):
        self.ck_cinta = QCheckBox("Cinta (só tração)")
        self.ck_cinta.setToolTip(DICA_CINTA)
        layout.addWidget(self.ck_cinta)
        self.w_cinta = QWidget()
        f = QFormLayout(self.w_cinta)
        f.setContentsMargins(18, 0, 0, 0)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)          # painel estreito: o campo desce, o texto não corta
        self.cb_cinta_fix = QComboBox()
        for chave, (txt, M) in TB.FIXACOES.items():
            self.cb_cinta_fix.addItem(f"{txt} (M = {fmt(M, 1)})", chave)
        # o nome da fixação inteiro, sem cortar — largura mínima = o maior texto (não "AdjustToContents": o
        # PropertyManager inteiro usa listas que não alargam o painel; test_pm_largura confere)
        self.cb_cinta_fix.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cb_cinta_fix.setMinimumContentsLength(8)
        fm = self.cb_cinta_fix.fontMetrics()
        self.cb_cinta_fix.setMinimumWidth(max(fm.horizontalAdvance(self.cb_cinta_fix.itemText(k))
                                              for k in range(self.cb_cinta_fix.count())) + 44)
        self.cb_cinta_fix.setToolTip("Fator de modo M: a capacidade da cinta em uso vertical × M. Enforcada (laço em "
                                     "volta do perfil) M = 0,8; reta com manilha ou olhal M = 1,0. WLL necessária = "
                                     "T / M.")
        self.sp_cinta_ea = _spin("kN", 1.0, 1e7, 0)
        self.sp_cinta_ea.setValue(TB.EA_PADRAO / 1e3)
        self.sp_cinta_ea.setToolTip(TB.EXPLICACAO_EA)
        self.lb_cinta = QLabel(f"Fator de segurança {TB.FATOR_SEGURANCA}:1 ({TB.NORMA}). A cinta recomendada (cor e "
                               "capacidade) sai nos resultados.")
        self.lb_cinta.setWordWrap(True)
        ajuda_tema(self.lb_cinta)
        f.addRow("Fixação", self.cb_cinta_fix)
        f.addRow("Rigidez axial EA", self.sp_cinta_ea)
        f.addRow(self.lb_cinta)
        layout.addWidget(self.w_cinta)
        self.w_cinta.setVisible(False)
        self.ck_cinta.toggled.connect(self._cinta_mudou)

    def _cinta_mudou(self, sim: bool):
        """Cinta: os GDL não valem (só axial, só tração) — ficam desabilitados."""
        self.w_cinta.setVisible(sim)
        self.cb_link.setEnabled(not sim)
        for ck in self.ck_link:
            ck.setEnabled(not sim)
        self.apoio_mudou.emit()

    def _cinta_preencher(self, lk: dict | None):
        """Abrir o painel: sem link (novo) = cinta desmarcada com os padrões; editando = os dados da cinta."""
        c = (lk or {}).get("cinta")
        self.ck_cinta.setChecked(bool(c))
        self._cinta_mudou(bool(c))
        k = self.cb_cinta_fix.findData((c or {}).get("fixacao", TB.FIXACAO_PADRAO))
        self.cb_cinta_fix.setCurrentIndex(max(k, 0))
        self.sp_cinta_ea.setValue(float((c or {}).get("EA", TB.EA_PADRAO)) / 1e3)

    def cinta_dados(self) -> dict | None:
        """{"fixacao", "EA" (N)} se a opção cinta está marcada; senão None."""
        if not self.ck_cinta.isChecked():
            return None
        return {"fixacao": self.cb_cinta_fix.currentData(), "EA": self.sp_cinta_ea.value() * 1e3}

    def aplicar_cinta(self, m) -> str:
        """Cria (ou refaz, editando) os links-cinta dos pares escolhidos. ValueError antes de mexer no modelo."""
        from nucleo import modelador as M
        c = self.cinta_dados()
        if self.editando and len(self.sel) != 2:
            raise ValueError("Um link liga exatamente dois nós.")
        pares = self.pares_link()
        for a, b in pares:
            if np.linalg.norm(np.asarray(m.juntas[b], float) - np.asarray(m.juntas[a], float)) < M.LINK_NULO:
                raise ValueError(f"Cinta entre os nós {a} e {b}: os dois estão no mesmo lugar — a cinta liga pontos "
                                 "afastados.")
        prop = CI.prop_cinta(m)
        if self.editando:
            M.remover_link(m, self.editando[1])
        ks = M.ligar_nos(m, self.sel, prop, "pares" if self.editando or self.rb_pares.isChecked() else "ao primeiro")
        for k in ks:
            CI.definir(m, k, c["fixacao"], c["EA"])
        return (f"Link-cinta (só tração, {TB.FIXACOES[c['fixacao']][0].lower()}, EA = {fmt(c['EA'] / 1e3, 0)} kN): "
                f"{len(ks)} — " + ", ".join(f"nós {m.links[k]['i']}–{m.links[k]['j']}" for k in ks))
