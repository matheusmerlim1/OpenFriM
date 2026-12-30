"""Botão Sapata para a aba de concreto (pedido de 22/dez: "adicione icone para sapata gerar sapata, carregar").
botoes_sapata(j, p, c) põe no painel p da aba o botão grande "Sapata" (abre o painel de fixação no tipo "sapata":
clique nos nós de apoio, dados da sapata, ✓ grava) com a seta ▾: Mostrar sapatas (liga/desliga os sólidos na vista)
e Verificar sapatas (razões, combinação que governa e a tabela "Footings - Checks"). Ligação no ribbon:
    from interface.janela.sapata_ribbon import botoes_sapata; botoes_sapata(self, p, c)"""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

TITULO = "Sapatas"


def botoes_sapata(j, p, c):
    """p = painel da aba; c = fábrica de ações do ribbon c(ícone, texto, função, dica). Devolve a ação principal."""
    from interface.janela import sapata_painel as SPP
    j.ac_sapata = c("sapata", "Sapata", lambda: SPP.abrir(j),
                    "Sapata isolada sob os apoios: clique nos nós fixados e informe A × B (ou automático pela σadm), "
                    "h e h0, pilar, pedestal, aterro, fck, cobrimentos, σadm e a armadura (bitola e espaçamento ou "
                    "quantidade em cada direção, malha superior, arranques). Na análise: tensão no solo, tombamento, "
                    "deslizamento, flexão, punção e ancoragem (NBR 6118) com as reações; molas pelo kv opcional")
    j.ac_mostrar_sapatas = c("sapata_mostrar", "Mostrar sapatas", lambda: None,
                             "Mostrar/ocultar os sólidos das sapatas na vista 3D (só desenho; não pegam clique)")
    j.ac_mostrar_sapatas.setCheckable(True)
    j.ac_mostrar_sapatas.setChecked(getattr(j, "mostrar_sapatas", True))
    j.ac_mostrar_sapatas.toggled.connect(lambda on: _mostrar(j, on))
    j.ac_verificar_sapatas = c("sapata_verificar", "Verificar sapatas", lambda: verificar(j),
                               "Razão de cada sapata (envoltória das combinações), o que governa e a tabela "
                               "Footings - Checks — rode a análise antes")
    j.bt_sapata = p.grande(j.ac_sapata, [j.ac_sapata, j.ac_mostrar_sapatas, j.ac_verificar_sapatas])
    return j.ac_sapata


def _mostrar(j, ligado: bool):
    """Mostrar sapatas = o olho da pasta Sapatas da árvore (23/dez): o mesmo estado, gravado no modelo."""
    j.mostrar_sapatas = bool(ligado)
    if getattr(j, "proj", None):
        from nucleo import visibilidade as V
        V.definir(j.proj.sap, ("grupo_sapatas",), not ligado)
        from interface.estudo_pm.arvore_olho import pintar
        pintar(j.arvore)
        j.desenhar()


def verificar(j, executar: bool = True):
    """Log com a razão de cada sapata e a tabela (executar=False: só o texto, sem janelas — testes)."""
    from nucleo import sapatas as SP
    proj = getattr(j, "proj", None)
    if proj is None or not SP.sapatas(proj.sap):
        msg = "Nenhuma sapata: use Sapata e clique nos nós de apoio (fixe os nós antes, em Fixação)."
    else:
        try:
            linhas = SP.linhas_log(proj)
        except ValueError as e:
            linhas, msg = [], f"Dados da sapata inválidos: {e}"
        else:
            msg = "\n".join(linhas) if linhas else "Rode a análise (F5) para ter as reações nos apoios."
        for t in linhas:
            j.log(t)
        if linhas and executar:
            return j.mostrar_tabelas()
    if executar:
        QMessageBox.information(j, TITULO, msg)
    return msg
