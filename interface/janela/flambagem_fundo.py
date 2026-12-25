"""Trabalho ocioso depois do Analisar (rodada 33 de tempo, 25/dez): a flambagem global do KL numa linha de fundo
(nucleo.flambagem_fundo) e os sólidos dos perfis da vista de resultados (solidos_base) quando a tela fica parada.

A linha de fundo não trava a janela (o editor continua livre): editar o modelo durante a conta descarta o resultado
(nucleo.flambagem_fundo.aplicar confere a versão). Qualquer trabalho da janela em segundo plano (F5, F6, Razão,
comparar normas…) espera a conta em curso antes de começar (esperar) — não recomeça nem roda duas flambagens ao mesmo
tempo; fechar a janela também espera (o QThread entra em janela._threads, AnaliseMixin.esperar_trabalhos)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QThread

from interface.janela.trabalho import Trabalho
from nucleo import flambagem_fundo as NF
from interface.temporizador import depois

ATRASO_MS = 50                  # depois do desenho do resultado da análise


def _estado(j) -> dict:
    """Estado guardado na janela (sempre um dict: fora dos "atributos simples" da chave das figuras)."""
    return j.__dict__.setdefault("_flamb_fundo", {})


class _Receptor(QObject):
    """Recebe os sinais do trabalho na linha da TELA (método de QObject da janela; lambda rodaria na de fundo)."""

    def __init__(self, j):
        super().__init__(j)
        self.j = j

    def terminou(self, rods):
        tarefa = _estado(self.j).get("tarefa")
        if tarefa is not None and not tarefa.get("aplicada"):
            tarefa["aplicada"] = True
            NF.aplicar(self.j.proj, tarefa, rods)

    def falhou(self, _texto: str):
        """Erro na conta de fundo: nada a mostrar — o F6 roda a flambagem de novo e mostra o erro como antes."""
        tarefa = _estado(self.j).get("tarefa")
        if tarefa is not None:
            tarefa["aplicada"] = True

    def fim(self):
        st = _estado(self.j)
        th = st.pop("th", None)
        st.pop("tr", None)
        st.pop("tarefa", None)
        threads = getattr(self.j, "_threads", None)
        if threads is not None:
            threads[:] = [x for x in threads if x[0] is not th]
        agendar_solidos(self.j)


def _receptor(j) -> _Receptor:
    st = _estado(j)
    if st.get("receptor") is None:
        st["receptor"] = _Receptor(j)
    return st["receptor"]


def rodando(j) -> bool:
    th = _estado(j).get("th")
    return th is not None and th.isRunning()


def agendar(j) -> None:
    """Depois do resultado da análise na tela: começa a flambagem de fundo (ou só os sólidos) logo em seguida."""
    depois(ATRASO_MS, _receptor(j), lambda: iniciar(j))


def iniciar(j) -> bool:
    """Começa a flambagem do KL global em segundo plano se o modelo usa a opção e falta alguma; True se começou.
    Sem nada a calcular, agenda os sólidos."""
    if getattr(j, "_fechada", False) or rodando(j):
        return False
    if any(th.isRunning() for th, _ in getattr(j, "_threads", [])):     # outro trabalho ainda saindo: tenta depois
        agendar(j)
        return False
    combos = NF.faltam(j.proj)
    if not combos:
        agendar_solidos(j)
        return False
    tarefa = NF.preparar(j.proj, combos)
    rec = _receptor(j)
    th = QThread(j)
    tr = Trabalho(_calcular, tarefa)
    tr.moveToThread(th)
    th.started.connect(tr.executar)
    tr.terminou.connect(rec.terminou)
    tr.falhou.connect(rec.falhou)
    for sinal in (tr.terminou, tr.falhou):
        sinal.connect(th.quit)
    th.finished.connect(rec.fim)
    st = _estado(j)
    st.update(th=th, tr=tr, tarefa=tarefa)
    j.__dict__.setdefault("_threads", []).append((th, tr))
    th.start()
    return True


def _calcular(tarefa: dict) -> dict:
    tarefa["rods"] = rods = NF.calcular(tarefa)       # esperar() aplica daqui sem esperar o sinal
    return rods


def esperar(j) -> None:
    """Antes de outro trabalho em segundo plano: espera a flambagem em curso e aplica o resultado já (o sinal da
    linha de fundo só chegaria depois)."""
    st = _estado(j)
    th, tarefa = st.get("th"), st.get("tarefa")
    if th is None or tarefa is None:
        return
    if th.isRunning():
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            th.quit()                                  # sai do laço do QThread assim que a conta voltar
            th.wait()
        finally:
            QApplication.restoreOverrideCursor()
    if not tarefa.get("aplicada"):
        tarefa["aplicada"] = True
        if tarefa.get("rods"):
            NF.aplicar(j.proj, tarefa, tarefa["rods"])


# ---- sólidos da vista de resultados ------------------------------------------------------------------------------
def agendar_solidos(j) -> None:
    """Sólidos dos perfis (solidos_base.base) montados quando a tela parar — a vista Razão/Deformada com "Resultados:
    perfis" depois do F6 não paga a montagem (~0,2 s no galpão de 278 barras)."""
    depois(0, _receptor(j), lambda: aquecer_solidos(j))


def aquecer_solidos(j) -> bool:
    """Monta (e guarda na janela) os trechos indeformados da combinação mostrada; True se montou agora."""
    from interface.janela import solidos_base as SB
    proj = getattr(j, "proj", None)
    if getattr(j, "_fechada", False) or proj is None or not proj.rodadas or rodando(j):
        return False
    ck = getattr(j, "ck_perfis_res", None)
    if ck is None or not ck.isChecked() or len(proj.sap.barras) > 3000:     # os limites de solidos_deformados
        return False
    combo = j.cb_combo.currentText()
    if not any(k[0] == combo for k in proj.rodadas):
        return False
    mapa = proj.mapa(combo)
    if sum(len(i["elementos"]) for i in mapa["barras"].values()) > 8000:
        return False
    antes = getattr(j, "_solidos_base", None)
    SB.base(j, combo)
    return getattr(j, "_solidos_base", None) is not antes
