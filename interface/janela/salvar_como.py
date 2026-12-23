"""Relatório ▾ Salvar resultados como (aba 6 Resultados — pedido de 22/dez: "remova o ícone relatório da análise,
já tem nos resultados; não faz sentido clicar no relatório se nem rodou a análise. Adicione na parte de resultado a
questão de escolher como quer salvar: no Word, SMath…").

Um botão só, na aba 6: o corpo gera nos formatos da última escolha (guardada em "relatorio/formatos"); a seta abre
"Salvar resultados como…" (nome próprio desde 23/dez: não confunde com Arquivo › Salvar como na tabela de atalhos e
no Procurar comando; caixas de marcar com tudo o que o programa gera a partir da análise) e os atalhos de um formato só.
Nada é gerado de novo aqui — cada formato chama o gerador que já existia:
- Word, SMath Studio, PowerPoint → o Relatório da análise (janela.relatorio, que abre a personalização);
- Excel → as Tabelas de resultados (nucleo.tabelas_sap.exportar_excel);
- SAP2000 (.$2k / .sdb) → Arquivo › Exportar (janela.exportar_sap);
- Memória do andaime (SMath) → janela.memoria_andaime.
A mesma escolha vale para o relatório comparativo da Análise otimizada (formatos com gerador lá: Word, SMath, Excel)."""
from __future__ import annotations

import json

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QLabel, QMessageBox, QVBoxLayout

FORMATOS = {"word": "Word (.docx)", "smath": "SMath Studio (.sm)", "pptx": "PowerPoint com imagens (.pptx)",
            "excel": "Excel — tabelas de resultados (.xlsx)", "sap": "SAP2000 (.$2k / .sdb)",
            "andaime": "Memória do andaime (SMath)"}
DICAS = {"word": "Memória de cálculo no Word: modelo, cargas, resultados, verificação pela norma e figuras",
         "smath": "Relatório no SMath Studio com as contas vivas (os valores podem ser alterados para conferência)",
         "pptx": "Apresentação com as imagens de cada análise em 4 ângulos e o resumo dos resultados",
         "excel": "As mesmas Tabelas de resultados da aba 6, uma planilha por tabela",
         "sap": "Modelo para o SAP2000 (Arquivo › Exportar)",
         "andaime": "Memória de cálculo de andaime (EN 12811) no SMath — para modelos de andaime"}
RELATORIO = ("word", "smath", "pptx")             # os que saem do diálogo do Relatório
PADRAO = list(RELATORIO)
CHAVE = "relatorio/formatos"


def formatos_salvos(cfg) -> list[str]:
    """Última escolha (só os conhecidos); sem nada gravado, Word + SMath + PowerPoint."""
    try:
        v = json.loads(cfg.value(CHAVE, "") or "[]") if cfg is not None else []
    except (TypeError, ValueError):
        v = []
    v = [k for k in v if k in FORMATOS]
    return v or list(PADRAO)


def gravar(cfg, formatos) -> None:
    if cfg is not None:
        cfg.setValue(CHAVE, json.dumps([k for k in formatos if k in FORMATOS]))


class DialogoSalvarComo(QDialog):
    """Caixas de marcar com os formatos; OK grava a escolha."""

    def __init__(self, pai, marcados=None):
        super().__init__(pai)
        self.setWindowTitle("Salvar resultados como")
        v = QVBoxLayout(self)
        lb = QLabel("Em que formatos salvar o resultado da análise (a escolha fica guardada para o próximo "
                    "Relatório e para o relatório da Análise otimizada):")
        lb.setWordWrap(True)
        v.addWidget(lb)
        marcados = list(marcados or formatos_salvos(getattr(pai, "cfg", None)))
        self.ck = {}
        for k, t in FORMATOS.items():
            self.ck[k] = QCheckBox(t)
            self.ck[k].setChecked(k in marcados)
            self.ck[k].setToolTip(DICAS[k])
            v.addWidget(self.ck[k])
        self.lb_erro = QLabel("")
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Salvar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        from interface.dica_campos import instalar
        instalar(self)

    def formatos(self) -> list[str]:
        return [k for k, c in self.ck.items() if c.isChecked()]

    def _ok(self):
        if not self.formatos():
            self.lb_erro.setText("Marque ao menos um formato.")
            return
        self.accept()


def salvar(j, formatos=None, perguntar=None) -> dict:
    """Gera cada formato pelo gerador que já existe. Devolve {formato: resultado (caminho/diálogo/None)}."""
    fs = list(formatos or formatos_salvos(j.cfg))
    out = {}
    rel = [k for k in RELATORIO if k in fs]
    if rel:
        out["relatorio"] = j.relatorio(rel)
    if "excel" in fs:                             # sem análise o Relatório já avisou: um aviso só, não dois
        sem = rel and (not j.proj or not j.proj.rodadas)
        out["excel"] = None if sem else exportar_excel(j, perguntar)
    if "sap" in fs:
        out["sap"] = j.exportar_sap(perguntar(".s2k") if perguntar else None)
    if "andaime" in fs:
        out["andaime"] = j.memoria_andaime(perguntar(".sm") if perguntar else None)
    return out


def exportar_excel(j, perguntar=None):
    """Tabelas de resultados (as mesmas do botão Tabelas) num .xlsx."""
    if not j.proj or not j.proj.rodadas:
        QMessageBox.information(j, "Salvar resultados como",
                                "Rode a análise primeiro (F5) — as tabelas mostram os resultados.")
        return None
    from nucleo.tabelas_sap import exportar_excel as gravar_xlsx
    if perguntar is not None:
        arq = perguntar(".xlsx")
    else:
        arq, _ = QFileDialog.getSaveFileName(j, "Salvar tabelas de resultados", str(j.proj.pasta_trabalho /
                                                                                     "tabelas.xlsx"), "Excel (*.xlsx)")
    if not arq:
        return None
    r = gravar_xlsx(j.tabelas_resultados(), arq)
    j.log(f"Tabelas de resultados salvas: {r}")
    return r


def salvar_como(j, escolher=None) -> dict | None:
    """Seta ▾ Salvar resultados como…: escolhe os formatos (grava a escolha) e gera. escolher(diálogo) → bool:
    testes."""
    d = DialogoSalvarComo(j)
    ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
    if not ok:
        return None
    gravar(j.cfg, d.formatos())
    if escolher is not None:
        return {"formatos": d.formatos()}
    return salvar(j, d.formatos())


def botao_relatorio(j, p, c):
    """Aba 6: Relatório ▾ (corpo = últimos formatos; seta = Salvar resultados como… e um formato só)."""
    j.ac_relatorio = c("relatorio", "Relatório", lambda: salvar(j),
                       "Salvar o resultado da análise nos formatos escolhidos por último (Word, SMath, PowerPoint, "
                       "Excel, SAP2000…); a seta abre Salvar resultados como")
    menu = [c("salvar_como", "Salvar resultados como…", lambda: salvar_como(j),
              "Escolher os formatos: Word, SMath Studio, PowerPoint, Excel (tabelas), SAP2000, memória do andaime")]
    menu += [c("relatorio", f"Só {FORMATOS[k]}…", lambda k=k: salvar(j, [k]), f"Salvar só em {FORMATOS[k]}")
             for k in FORMATOS]
    j.bt_relatorio = p.grande(j.ac_relatorio, menu)
    return j.bt_relatorio
