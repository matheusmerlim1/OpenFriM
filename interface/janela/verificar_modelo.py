"""Verificar modelo na interface (pedido de 22/dez): botão grande antes do Rodar (aba 6) que abre a mesma lista do
Conferir entradas (interface/janela/conferir_entradas.py) com a verificação completa (nucleo/verificar_modelo.py:
fixação, mecanismo, carga, material, perfil e onde há carga). Sem erro: "Modelo pronto para rodar" em verde.

Ao Rodar a verificação corre sozinha (a da rigidez só até VM.BARRAS_RODAR barras, para não atrasar): avisos só no
log, como antes; com ERRO pergunta "Analisar assim mesmo?" — menos sem tela (testes, offscreen) ou com
janela.perguntar_ao_rodar = False."""
from __future__ import annotations

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMessageBox

from interface.janela.conferir_entradas import DialogoConferir, avisar_ao_rodar
from nucleo import verificar_modelo as VM

COR_OK, COR_ERRO = "#2e7d32", "#c62828"
DICA = ("Verifica se o modelo está pronto para rodar: fixação (algum apoio; translações X, Y e Z presas; sem "
        "mecanismo — apoios alinhados, rótulas), carga aplicada, material e perfil / treliça / chapa escolhidos e "
        "atribuídos, e se onde há carga existe barra com perfil e material. Inclui o Conferir entradas; clique "
        "numa linha para ver na vista e em Corrigir… para ir ao painel que resolve")


class DialogoVerificar(DialogoConferir):
    """A janela do Conferir entradas com a verificação completa e a mensagem de pronto."""

    def __init__(self, janela):
        super().__init__(janela)
        self.setWindowTitle("Verificar modelo")
        self.bt_de_novo.setText("Verificar de novo")

    def conferir(self) -> list:
        return VM.equilibrio(self.j.proj) + VM.verificar(self.j.proj.sap) if self.j.proj else []

    def cabecalho(self) -> str:
        """Resumo colorido; cada frase entre marcas (o tradutor traduz o texto entre elas)."""
        if VM.pronto(self.itens):
            extra = " <span>Os avisos (laranja) merecem uma olhada.</span>" if self.itens else ""
            return f"<b style='color:{COR_OK}'>✔ <span>{VM.resumo(self.itens)}</span></b>{extra}"
        return (f"<b style='color:{COR_ERRO}'>✖ <span>{VM.resumo(self.itens)}</span></b> <span>Erros (vermelho) "
                "invalidam a análise; avisos (laranja) merecem uma olhada. Clique numa linha para ver na vista.</span> "
                "<span>Corrigir… (ou duplo clique) abre a aba e o painel que resolvem.</span>")


def abrir_verificar(j) -> DialogoVerificar | None:
    """Botão "Verificar modelo": abre (ou reaproveita) a janela e verifica de novo."""
    if not j.proj:
        return None
    d = getattr(j, "dlg_verificar", None)
    if d is None:
        d = j.dlg_verificar = DialogoVerificar(j)
    d.atualizar()
    d.show()
    d.raise_()
    j.log(f"Verificar modelo: {VM.resumo(d.itens)}.")
    return d


def botao_verificar(j, p, c):
    """Aba 6: o botão grande entre o Motor e o Rodar."""
    j.ac_verificar = c("verificar_modelo", "Verificar modelo", lambda: abrir_verificar(j), DICA)
    p.grande(j.ac_verificar)


def _perguntar(j) -> bool:
    v = getattr(j, "perguntar_ao_rodar", None)
    return QGuiApplication.platformName() not in ("offscreen", "minimal") if v is None else bool(v)


def avisar_incompleto(j, err: list[str]) -> bool:
    """Erros do validar (o modelo não roda): caixa de aviso na tela; sem tela (offscreen, testes) só o log — a caixa
    modal travava o Analisar sem ninguém para fechá-la (22/dez). Sempre False (não roda)."""
    if _perguntar(j):
        QMessageBox.warning(j, "Modelo incompleto", "\n".join(err))
    j.log("Modelo incompleto: " + "; ".join(err))
    return False


def conferir_ao_rodar(j) -> bool:
    """Chamado pelo Rodar depois do validar: log dos itens; com erro, pergunta se roda assim mesmo (False = não)."""
    m = j.proj.sap
    try:
        itens = VM.verificar(m, rigidez=len(m.barras) <= VM.BARRAS_RODAR)
    except Exception:  # noqa: BLE001 — a verificação nunca impede a análise
        from nucleo import registro_erros as R
        R.anotar("verificar modelo ao rodar")
        itens = None
    itens = avisar_ao_rodar(j, itens)
    if VM.pronto(itens) or not _perguntar(j):
        return True
    r = QMessageBox.question(j, "Verificar modelo", "O modelo tem erros (Verificar modelo). Analisar assim mesmo?",
                             QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    if r == QMessageBox.Yes:
        return True
    abrir_verificar(j)
    return False
