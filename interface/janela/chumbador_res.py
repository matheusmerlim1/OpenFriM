"""Botão "Analisar chumbador" da aba 7 Resultados (pedido de 21/dez): mostra, para cada apoio com base em concreto
(painel Fixação › Base em concreto (chumbadores)), se o chumbador escolhido — ou o mínimo achado pelo automático —
atende (genérico: ACI 318-19 Cap. 17; produto de catálogo: EN 1992-4 com os dados do ETA) com as reações da
análise: chumbador, combinação que governa, Nua/Vua, razão, a verificação que governa e ATENDE / NÃO ATENDE.
Produto só com cargas de catálogo: carga admissível do fabricante (dito no texto do chumbador); automático entre
todos os produtos: o texto diz qual foi escolhido (nucleo/chumbadores_auto).
A conta fica em nucleo/chumbadores.py; aqui só a janela."""
from __future__ import annotations

from PySide6.QtGui import QAction, QBrush, QColor
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLabel, QMessageBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

TITULO = "Analisar chumbador"
COLUNAS = ["Apoio", "Chumbador", "Combinação", "Nua (kN)", "Vua (kN)", "Razão", "Governa", "Situação", "Observação"]
VERDE, VERMELHO = QColor("#c8e6c9"), QColor("#ffcdd2")


def acao_chumbador(j, c) -> QAction:
    """Ação do botão da aba 7 Resultados (c = criador de ações do CommandManager: c(ícone, nome, função, dica))."""
    j.ac_chumbador = c("chumbador", "Analisar chumbador", lambda: analisar_chumbador(j),
                       "Chumbadores dos apoios em concreto (genérico: ACI 318-19 Cap. 17; produto com ETA: "
                       "EN 1992-4; produto de catálogo: carga admissível do fabricante) com as reações da "
                       "análise: o escolhido (ou o mínimo do automático) atende ou não, razão e a verificação que "
                       "governa")
    return j.ac_chumbador


def linhas(res: list[dict]) -> list[list]:
    """Linhas da janela (uma por apoio) a partir de nucleo.chumbadores.resultados()."""
    from nucleo import chumbadores as CH
    from nucleo import chumbadores_dados as D
    out = []
    for r in res:
        auto = (" (automático entre todos os produtos: mínimo que passa)" if r["ch"].get("origem") == D.TODOS else
                " (automático: mínimo que passa)" if r["ch"].get("auto") else "")
        if r["ch"].get("ligacao") in ("ressalto", "laje") and r["ch"].get("n_auto"):
            auto += " (quantidade automática: a menor que passa)"
        out.append([r["nome"], r["texto"] + auto, r["combo"], round(r["Nua"] / 1e3, 2), round(r["Vua"] / 1e3, 2),
                    round(r["razao"], 3), CH.rotulo_governa(r).split(" (")[0],
                    "ATENDE" if r["razao"] <= 1.0 else "NÃO ATENDE", "; ".join(r["avisos"]) or "–"])
    return out


def analisar_chumbador(j, executar: bool = True):
    """Abre a janela do resultado (executar=False devolve a janela sem abrir, ou a mensagem quando não dá)."""
    from nucleo import chumbadores as CH
    proj = j.proj
    m = proj.sap if proj else None
    if m is None or not any(k in m.restricoes for k in getattr(m, "chumbadores", {})):
        msg = ("Nenhum apoio com chumbador. Na aba 5 Fixações e cargas › Fixação, marque \"Base em concreto "
               "(chumbadores)\", informe o f'c do concreto e escolha o chumbador (ou deixe automático).")
        return _aviso(j, msg, executar)
    try:
        res = CH.resultados(proj)
    except ValueError as e:
        return _aviso(j, f"Dados do chumbador inválidos: {e}", executar)
    if not res:
        return _aviso(j, "Rode a análise (aba 6) para ter as reações nos apoios.", executar)
    for t in CH.linhas_log(proj):
        j.log(t)
    dlg = _janela(j, linhas(res))
    if executar:
        dlg.exec()
    return dlg


def _aviso(j, msg: str, executar: bool):
    j.log(f"{TITULO}: {msg}")
    if executar:
        QMessageBox.information(j, TITULO, msg)
    return msg


def _janela(j, lin: list[list]) -> QDialog:
    dlg = QDialog(j)
    dlg.setWindowTitle(TITULO + " — ACI 318-19 Cap. 17 (genérico) / EN 1992-4 + ETA / carga admissível do "
                       "fabricante (catálogo)")
    lay = QVBoxLayout(dlg)
    falha = sum(r[7] != "ATENDE" for r in lin)
    dlg.lb_resumo = QLabel(f"{len(lin)} apoio(s) com chumbador — " +
                           ("todos ATENDEM." if not falha else f"{falha} NÃO ATENDE(M): troque o chumbador "
                            "(maior tamanho/embutimento ou outro produto) ou use Automático (ou Automático — todos "
                            "os produtos) no painel Fixação; no automático sem solução sai o mais resistente."))
    dlg.lb_resumo.setWordWrap(True)
    lay.addWidget(dlg.lb_resumo)
    tb = QTableWidget(len(lin), len(COLUNAS))
    tb.setHorizontalHeaderLabels(COLUNAS)
    tb.verticalHeader().setVisible(False)
    tb.setEditTriggers(QTableWidget.NoEditTriggers)
    for i, r in enumerate(lin):
        cor = QBrush(VERDE if r[7] == "ATENDE" else VERMELHO)
        for k, v in enumerate(r):
            it = QTableWidgetItem(f"{v:.3f}".replace(".", ",") if k == 5 else
                                  f"{v:.2f}".replace(".", ",") if isinstance(v, float) else str(v))
            if k in (5, 7):
                it.setBackground(cor)
            tb.setItem(i, k, it)
    tb.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    tb.horizontalHeader().setStretchLastSection(True)
    lay.addWidget(tb)
    bt = QDialogButtonBox(QDialogButtonBox.Close)
    bt.rejected.connect(dlg.reject)
    lay.addWidget(bt)
    dlg.tabela = tb
    dlg.resize(min(1400, 160 + tb.horizontalHeader().length()), min(700, 160 + 30 * len(lin)))
    return dlg
