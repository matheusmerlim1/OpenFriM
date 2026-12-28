"""Linga (elemento próprio, nucleo/lingas.py) na interface: campos da linga (tipo, diâmetro/largura, WLL, MBL; EA e
peso por metro típicos, só leitura, com "editar") — no painel do içamento, no diálogo antigo do içamento e no de
converter barras —, o grupo "Lingas" da árvore com o menu (editar, voltar a barra comum, excluir; "Converter em
linga" nos membros) e o desenho na vista 3D (cabo fino; frouxa = tracejado cinza depois da análise)."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QVBoxLayout)

from interface.icamento_criterios_ui import _rotulo
from nucleo import lingas as LG

COR = "#6d4c41"                 # cabo (marrom), como o do pau de carga
COR_FROUXA = "#9e9e9e"
DICA_EA = ("EA típico pelo tipo e pela dimensão (valor de referência: cabo de aço 0,5·π·d²/4 × 100 GPa; corrente "
           "≈ 85·d² kN; cinta de poliéster WLL·g/3 %). Marque \"editar\" para usar o do fabricante.")
DICA_PESO = ("Peso por metro típico pelo tipo e pela dimensão (valor de referência: cabo de aço ≈ 0,0040·d² kg/m; "
             "corrente grau 80 ≈ 0,022·d² kg/m; cinta de poliéster ≈ 0,008 kg/m por mm de largura). Entra no peso "
             "próprio; no modelo de içamento só é informado. Marque \"editar\" para usar o do fabricante (0 = sem "
             "peso).")


def _spin(a, b, suf, casas, v) -> QDoubleSpinBox:
    s = QDoubleSpinBox(decimals=casas, minimum=a, maximum=b, value=v)
    s.setSuffix(suf)
    s.setKeyboardTracking(False)
    return s


class GrupoLinga(QGroupBox):
    """Campos do elemento linga. Sinal mudou ao mexer em qualquer campo."""
    mudou = Signal()

    def __init__(self, titulo: str = "Lingas (elemento só de tração)", parent=None):
        super().__init__(titulo, parent)
        f = QFormLayout(self)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.cb_tipo = QComboBox()
        for k, t in LG.TIPOS.items():
            self.cb_tipo.addItem(t["nome"], k)
        self.cb_tipo.setToolTip("Tipo da linga: define o EA e o peso típicos (a linga nunca trabalha à compressão)")
        self.lb_d = _rotulo("Diâmetro")
        self.sp_d = _spin(1.0, 500.0, " mm", 1, 40.0)
        self.sp_wll = _spin(0.0, 5000.0, " t", 2, 0.0)
        self.sp_wll.setToolTip("Carga de trabalho (WLL/CMT) da linga; 0 = não informada")
        self.sp_mbl = _spin(0.0, 1e6, " kN", 1, 0.0)
        self.sp_mbl.setToolTip("Carga mínima de ruptura (MBL) do certificado; 0 = não informada")
        self.lb_ea = _rotulo("")
        self.lb_ea.setToolTip(DICA_EA)
        self.ck_ea = QCheckBox("editar")
        self.ck_ea.setToolTip(DICA_EA)
        self.sp_ea = _spin(1.0, 1e9, " kN", 0, 1000.0)
        self.sp_ea.setVisible(False)
        self.lb_peso = _rotulo("")
        self.lb_peso.setToolTip(DICA_PESO)
        self.ck_peso = QCheckBox("editar")
        self.ck_peso.setToolTip(DICA_PESO)
        self.sp_peso = _spin(0.0, 1e4, " kg/m", 3, 0.0)
        self.sp_peso.setVisible(False)
        f.addRow(_rotulo("Tipo de linga"), self.cb_tipo)
        f.addRow(self.lb_d, self.sp_d)
        f.addRow(_rotulo("WLL / CMT"), self.sp_wll)
        f.addRow(_rotulo("MBL (opcional)"), self.sp_mbl)
        f.addRow(_rotulo("EA (rigidez axial)"), self.lb_ea)
        f.addRow(self.ck_ea, self.sp_ea)
        f.addRow(_rotulo("Peso por metro"), self.lb_peso)
        f.addRow(self.ck_peso, self.sp_peso)
        self.cb_tipo.currentIndexChanged.connect(self._mexeu)
        for w in (self.sp_d, self.sp_wll, self.sp_mbl, self.sp_ea, self.sp_peso):
            w.valueChanged.connect(self._mexeu)
        self.ck_ea.toggled.connect(self._mexeu)
        self.ck_peso.toggled.connect(self._mexeu)
        self._mexeu()

    def _mexeu(self, *_):
        d = self.dados()
        self.lb_d.setText(LG.TIPOS[d["tipo"]]["dim"])
        self.sp_ea.setVisible(self.ck_ea.isChecked())
        tip = LG.ea_tipico(d)
        if not self.ck_ea.isChecked():
            self.sp_ea.blockSignals(True)
            self.sp_ea.setValue(tip / 1e3)
            self.sp_ea.blockSignals(False)
        txt = f"{LG.ea(d) / 1e3:,.0f} kN".replace(",", ".")
        self.lb_ea.setText(txt + ("" if self.ck_ea.isChecked() else " (típico)"))
        self.sp_peso.setVisible(self.ck_peso.isChecked())
        if not self.ck_peso.isChecked():
            self.sp_peso.blockSignals(True)
            self.sp_peso.setValue(LG.peso_tipico(d))
            self.sp_peso.blockSignals(False)
        txt = f"{d['peso']:.3g} kg/m".replace(".", ",")
        self.lb_peso.setText(txt + ("" if self.ck_peso.isChecked() else " (típico)"))
        self.mudou.emit()

    def dados(self) -> dict:
        """Dados da linga; peso = o editado ou o típico do tipo e da dimensão."""
        d = {"tipo": self.cb_tipo.currentData(), "d": self.sp_d.value(), "wll": self.sp_wll.value(),
             "mbl": self.sp_mbl.value(), "EA": self.sp_ea.value() * 1e3 if self.ck_ea.isChecked() else 0.0}
        d["peso"] = self.sp_peso.value() if self.ck_peso.isChecked() else LG.peso_tipico(d)
        return LG.normalizar(d)

    def carregar(self, dados: dict | None):
        """Sem a chave "peso" (linga nova, esboço antigo): o típico; com ela (até 0, arquivo antigo): o gravado, em
        "editar" se não é o típico."""
        d = LG.normalizar(dados)
        tem_peso = (dados or {}).get("peso") is not None
        ws = (self.cb_tipo, self.sp_d, self.sp_wll, self.sp_mbl, self.sp_ea, self.ck_ea, self.sp_peso, self.ck_peso)
        for w in ws:
            w.blockSignals(True)
        self.cb_tipo.setCurrentIndex(max(0, self.cb_tipo.findData(d["tipo"])))
        self.sp_d.setValue(d["d"])
        self.sp_wll.setValue(d["wll"])
        self.sp_mbl.setValue(d["mbl"])
        self.ck_ea.setChecked(bool(d["EA"]))
        self.sp_ea.setValue((d["EA"] or LG.ea_tipico(d)) / 1e3)
        tip = LG.peso_tipico(d)
        editado = tem_peso and abs(d["peso"] - tip) > 1e-6 * max(tip, 1.0)
        self.ck_peso.setChecked(editado)
        self.sp_peso.setValue(d["peso"] if editado else tip)
        for w in ws:
            w.blockSignals(False)
        self._mexeu()


class DialogoLinga(QDialog):
    """Converter barras em linga / editar lingas (os mesmos campos do painel do içamento)."""

    def __init__(self, pai, dados: dict | None, n: int, editando: bool):
        super().__init__(pai)
        self.setWindowTitle("Editar linga" if editando else "Converter em linga")
        v = QVBoxLayout(self)
        v.addWidget(_rotulo(f"{n} barra(s). A linga não usa perfil: só trabalha à tração (comprimida, fica frouxa "
                            "e sem esforço); pontas sem momento."))
        self.grupo = GrupoLinga("Linga")
        self.grupo.carregar(dados)
        v.addWidget(self.grupo)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)


# ---- árvore -------------------------------------------------------------------------------------------------------
def itens_arvore(arv, m):
    """Grupo "Lingas — N" na árvore (um item por linga)."""
    fs = LG.lingas(m)
    if not fs:
        return None
    from interface.icones import icone
    pai = arv._item(arv, f"Lingas — {len(fs)}", ("grupo_lingas",))
    pai.setIcon(0, icone("cabo", 16))
    pai.setToolTip(0, "Lingas (elemento só de tração, sem perfil). Duplo clique: editar todas.")
    for f in fs:
        it = arv._item(pai, f"{m.nome_barra(f)} — {LG.texto(m.barras[f]['linga'])}", ("linga", f))
        it.setIcon(0, icone("cabo", 14))
        it.setToolTip(0, "Duplo clique: editar. Botão direito: voltar a barra comum ou excluir.")
    pai.setExpanded(True)
    return pai


def menu(arv, mn, ch) -> bool:
    """Botão direito: True se o item é de linga (o resto do menu não entra)."""
    if ch[0] == "membro":
        mn.addAction("Converter em linga…", lambda: arv.acao.emit("linga_converter", ch))
        return False
    if ch[0] not in ("linga", "grupo_lingas"):
        return False
    mn.addAction("Editar linga…", lambda: arv.editar.emit(ch))
    mn.addAction("Voltar a barra comum (perfil)", lambda: arv.acao.emit("linga_desfazer", ch))
    if ch[0] == "linga":
        mn.addAction("Excluir linga (Del)", lambda: arv.excluir.emit(ch))
    return True


def _barras(j, ch) -> list[int]:
    m = j.proj.sap
    if ch[0] == "linga":
        return [ch[1]] if ch[1] in m.barras else []
    if ch[0] == "barras":                                  # painel Barras da esquerda: linhas da tabela (22/dez)
        return [f for f in ch[1] if f in m.barras]
    if ch[0] == "grupo_lingas":
        return LG.lingas(m)
    if ch[0] == "membro":
        from nucleo.arvore_modelo import grupos_membros
        return list(grupos_membros(m).get(tuple(ch[1:]), []))
    return []


def _recarregar(j):
    j.arvore.carregar(j.proj.sap)
    if getattr(j, "editor", None) is not None:
        j.editor.recarregar()
    j._modelo_mudou()


def converter(j, ch, escolher=None) -> list[int]:
    """Converte (ou edita) as barras do item em linga com os dados do diálogo. escolher(diálogo) → bool: testes."""
    fs = _barras(j, ch)
    if not fs:
        return []
    m = j.proj.sap
    b0 = m.barras[fs[0]]
    if b0.get("linga"):
        dados = b0["linga"]
    elif m.secoes.get(b0["secao"], {}).get("Shape") == "Circle":   # barra redonda: o diâmetro dela, EA típico
        dados = dict(LG.dados_da_secao(m, b0["secao"]), EA=0.0)
        dados.pop("peso", None)                                      # (e o peso por metro típico)
    else:
        dados = None
    d = DialogoLinga(j, dados, len(fs), bool(b0.get("linga")))
    ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
    if not ok:
        return []
    j.marco()
    novos = d.grupo.dados()
    for f in fs:
        LG.definir(m, f, novos)
    pk = f"{novos['peso']:.3g}".replace(".", ",")
    j.log(f"Linga: {len(fs)} barra(s) — {LG.texto(novos)}, EA = {LG.ea(novos) / 1e3:.0f} kN, {pk} kg/m, só tração "
          "(Ctrl+Z desfaz).")
    _recarregar(j)
    return fs


def desfazer(j, ch) -> list[int]:
    fs = _barras(j, ch)
    if not fs:
        return []
    j.marco()
    secs = {LG.desfazer(j.proj.sap, f) for f in fs}
    j.log(f"Linga → barra comum: {len(fs)} barra(s) com o perfil {', '.join(sorted(secs))} (trabalha à compressão "
          "de novo; Ctrl+Z desfaz).")
    _recarregar(j)
    return fs


def excluir(j, ch) -> list[int]:
    from nucleo.arvore_modelo import excluir_barras
    fs = _barras(j, ch)
    if not fs:
        return []
    j.marco()
    excluir_barras(j.proj.sap, fs)
    j.log(f"Linga(s) excluída(s): {len(fs)} (Ctrl+Z desfaz).")
    _recarregar(j)
    return fs


def acao(j, acao_: str, ch) -> bool:
    """Ações do menu da árvore; True se era de linga."""
    if acao_ == "linga_converter":
        converter(j, ch)
    elif acao_ == "linga_desfazer":
        desfazer(j, ch)
    else:
        return False
    return True


# ---- vista 3D -----------------------------------------------------------------------------------------------------
def frouxas(proj, rod) -> set[int]:
    """Lingas sem esforço na rodada (frouxas)."""
    if rod is None or rod.analise == "flamb" or rod.final.esforcos is None:
        return set()
    from nucleo.lingas_res import forcas
    try:
        return {x["linga"] for x in forcas(proj, [rod]) if x["frouxa"]}
    except Exception:  # noqa: BLE001 — só visual
        return set()


def _tracejado(a, b, n: int = 12) -> np.ndarray:
    """Segmentos alternados (tracejado) de a a b: pontos em pares."""
    t = np.linspace(0.0, 1.0, 2 * n + 1)
    pts = [a + (b - a) * x for x in t]
    return np.array([p for k in range(n) for p in (pts[2 * k], pts[2 * k + 1])])


def desenhar(j, pl, rod=None) -> int:
    """Lingas como cabo fino (marrom); frouxas na rodada mostrada: tracejado cinza. Devolve o nº de lingas."""
    import pyvista as pv
    m = j.proj.sap
    from interface.janela.versao_modelo import memo_modelo         # tempo-57: por versão do modelo (~1,7 ms)
    fs = memo_modelo(j, "lingas", m, lambda: [f for f in LG.lingas(m)
                                              if m.barras[f]["i"] in m.juntas and m.barras[f]["j"] in m.juntas])
    if not fs:
        return 0
    sem = frouxas(j.proj, rod)
    esticadas = [f for f in fs if f not in sem]
    if esticadas:
        P = np.array([m.juntas[m.barras[f][e]] for f in esticadas for e in ("i", "j")], float)
        cel = np.hstack([[2, 2 * k, 2 * k + 1] for k in range(len(esticadas))])
        pl.add_mesh(pv.PolyData(P, lines=cel), color=COR, line_width=2.5, pickable=False, name="lingas")
    tr = [_tracejado(np.asarray(m.juntas[m.barras[f]["i"]], float), np.asarray(m.juntas[m.barras[f]["j"]], float))
          for f in fs if f in sem]
    if tr:
        P = np.vstack(tr)
        cel = np.hstack([[2, 2 * k, 2 * k + 1] for k in range(len(P) // 2)])
        pl.add_mesh(pv.PolyData(P, lines=cel), color=COR_FROUXA, line_width=2.5, pickable=False,
                    name="lingas_frouxas")
    return len(fs)
