"""Predefinições do relatório (21/dez): o usuário salva as escolhas de conteúdo, seções, verificações, figuras e
formatação com um nome, ou como padrão (abre assim da próxima vez). Gravadas nas configurações da janela (QSettings,
interface/config_janela) em JSON; a identificação (título, autor…) não entra."""
from __future__ import annotations

import json

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QInputDialog, QLabel, QPushButton

CHAVE = "relatorio/predefinicoes"
CHAVE_PADRAO = "relatorio/padrao"
ORIGINAL = "Memória aprovada (original)"
PADRAO_USUARIO = "Meu padrão"


def _ler(cfg, chave: str, vazio):
    if cfg is None:
        return vazio
    try:
        v = json.loads(cfg.value(chave, "") or "null")
    except (TypeError, ValueError):
        return vazio
    return v if isinstance(v, type(vazio)) else vazio


def todas(cfg) -> dict:
    """{nome: opções} das predefinições com nome."""
    return _ler(cfg, CHAVE, {})


def padrao(cfg) -> dict | None:
    """Opções salvas como padrão (ou None)."""
    return _ler(cfg, CHAVE_PADRAO, {}) or None


def salvar(cfg, nome: str, opcoes: dict):
    d = todas(cfg)
    d[nome] = opcoes
    cfg.setValue(CHAVE, json.dumps(d, ensure_ascii=False))


def excluir(cfg, nome: str):
    d = todas(cfg)
    d.pop(nome, None)
    cfg.setValue(CHAVE, json.dumps(d, ensure_ascii=False))


def salvar_padrao(cfg, opcoes: dict | None):
    cfg.setValue(CHAVE_PADRAO, json.dumps(opcoes or {}, ensure_ascii=False))


class BarraPredef:
    """Linha "Predefinição: [lista] Salvar… Salvar como padrão Excluir" do diálogo do relatório."""

    def __init__(self, dlg, cfg):
        self.dlg, self.cfg = dlg, cfg
        self.lay = QHBoxLayout()
        self.lay.addWidget(QLabel("Predefinição:"))
        self.cb = QComboBox()
        self.lay.addWidget(self.cb, 1)
        self.bt = {}
        for t, f in (("Salvar…", self.salvar_como), ("Salvar como padrão", self.como_padrao),
                     ("Excluir", self.excluir)):
            self.bt[t] = QPushButton(t)
            self.bt[t].clicked.connect(lambda *_, f=f: f())
            self.bt[t].setEnabled(cfg is not None)
            self.lay.addWidget(self.bt[t])
        self.recarregar()
        self.cb.activated.connect(lambda _: self.aplicar(self.cb.currentText()))

    def recarregar(self, atual: str | None = None):
        self.cb.blockSignals(True)
        self.cb.clear()
        self.cb.addItem(ORIGINAL)
        if padrao(self.cfg):
            self.cb.addItem(PADRAO_USUARIO)
        self.cb.addItems(sorted(todas(self.cfg)))
        if atual and self.cb.findText(atual) >= 0:
            self.cb.setCurrentText(atual)
        self.cb.blockSignals(False)
        self.bt["Excluir"].setEnabled(self.cfg is not None and self.cb.count() > 1)

    def aplicar(self, nome: str):
        """Aplica a predefinição escolhida aos controles do diálogo."""
        if nome == ORIGINAL:
            self.dlg.aplicar_opcoes(None)
        elif nome == PADRAO_USUARIO:
            self.dlg.aplicar_opcoes(padrao(self.cfg))
        elif nome in todas(self.cfg):
            self.dlg.aplicar_opcoes(todas(self.cfg)[nome])

    def salvar_como(self, nome: str | None = None):
        if self.cfg is None:
            return
        if nome is None:
            nome, ok = QInputDialog.getText(self.dlg, "Salvar predefinição", "Nome da predefinição:")
            if not ok:
                return
        nome = (nome or "").strip()
        if not nome or nome in (ORIGINAL, PADRAO_USUARIO):
            return
        salvar(self.cfg, nome, self.dlg.opcoes())
        self.recarregar(nome)

    def como_padrao(self):
        if self.cfg is not None:
            salvar_padrao(self.cfg, self.dlg.opcoes())
            self.recarregar(PADRAO_USUARIO)

    def excluir(self):
        nome = self.cb.currentText()
        if self.cfg is None:
            return
        if nome == PADRAO_USUARIO:
            salvar_padrao(self.cfg, None)
        elif nome != ORIGINAL:
            excluir(self.cfg, nome)
        self.recarregar()
