"""Análise otimizada na janela (aba 6, logo depois do Analisar — pedido de 22/dez): o botão, a janela
(interface/otimizada_ui) e o "Aplicar ao modelo" com Ctrl+Z (marco da pilha de desfazer antes de mudar)."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox


def botao_otimizada(j, p, c):
    j.ac_otimizada = c("otimizada", "Análise otimizada", lambda: abrir(j),
                       "Rodar várias versões do modelo — perfis menores/maiores da mesma família ou de outras "
                       "famílias, cotas da treliça e do esboço (altura, largura, vãos) — verificar cada uma pelas normas "
                       "escolhidas e achar a mais leve abaixo do fator pedido (ex.: 0,8 em todas as normas); adotar "
                       "a escolhida no modelo; relatório comparativo")
    return p.grande(j.ac_otimizada)


def abrir(j):
    """Abre (ou traz para a frente) a janela da Análise otimizada."""
    if not j.proj or not j.proj.sap.barras:
        QMessageBox.information(j, "Análise otimizada", "Abra ou crie um modelo com barras primeiro.")
        return None
    from interface.otimizada_ui import DialogoOtimizada
    d = getattr(j, "dlg_otimizada", None)
    if d is not None and d.proj is j.proj and d.isVisible():
        d.raise_()
        d.activateWindow()
        return d
    motor = j.cb_motor.currentData() if hasattr(j, "cb_motor") else None
    d = DialogoOtimizada(j, j.proj, lambda vs, val: aplicar(j, vs, val), j.cfg, motor)
    j.dlg_otimizada = d
    d.show()
    return d


def aplicar(j, variaveis, valores) -> str:
    """Põe a variante no modelo do usuário (Ctrl+Z volta ao que era) e redesenha."""
    from nucleo.otimizacao.variaveis import aplicar as aplicar_modelo
    j.marco()                                                   # desfazer: o modelo inteiro antes da mudança
    avisos = aplicar_modelo(j.proj.sap, variaveis, valores, forcar=True)
    j.editor.recarregar()
    j._modelo_mudou()
    por = {v["chave"]: v for v in variaveis}
    from nucleo.otimizacao.relatorio import valor
    txt = "Análise otimizada aplicada: " + "; ".join(f"{por[k]['rotulo']} = {valor(x)}" for k, x in valores.items()
                                                       if k in por)
    j.log(txt)
    for a in avisos:
        j.log("  atenção: " + a)
    return txt
