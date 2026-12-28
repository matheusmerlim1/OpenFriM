"""Geração do relatório (Word, SMath, PowerPoint) em duas fases — saiu de interface/janela/relatorio.py em 25/dez
(usuários simulados: o relatório do andaime travava a janela 20–22 s, sem progresso):

1. preparar (linha da tela): verificação pelas normas, combinações de serviço e as figuras da vista 3D (o VTK só
   desenha na linha da tela) — com a barra de progresso da janela (interface/barra_progresso) e a tela redesenhando
   a cada figura (sem eventos do usuário: o modelo não muda no meio);
2. escrever (2º plano, botão Relatório): os documentos (python-docx, SMath, python-pptx). A figura adiada da memória
   (FigurasAdiadas, r26) que o Word pedir é desenhada na linha da tela (NaTela) e a linha de fundo espera por ela;
   janela fechada (esperar_trabalhos) → a espera desiste e o trabalho termina;
3. concluir (linha da tela): fecha os plotters, o cache e o modelo intacto das normas; log do que saiu.

gerar_relatorio(…) sem fundo continua síncrono (testes, Salvar como de outros formatos): as três fases em seguida."""
from __future__ import annotations

import threading
from contextlib import ExitStack
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import QApplication, QMessageBox

FIGURAS, DOCUMENTOS = (0.0, 0.6), (0.6, 1.0)          # faixas da barra de progresso


class NaTela(QObject):
    """Roda uma função na linha da tela a pedido da linha de fundo e devolve o resultado (ou a exceção)."""
    pedido = Signal(object)

    def __init__(self, janela):
        super().__init__(janela)
        self.j = janela
        self.ok = self.erro = None                     # o que fazer, na tela, quando a linha de fundo acabar
        self.pedido.connect(self._executar, Qt.QueuedConnection)

    def _ok(self, r):                                  # método de QObject: o Qt o chama na linha da TELA
        self.ok(r)

    def _erro(self, t: str):
        self.erro(t)

    def _executar(self, p: dict):
        try:
            p["res"] = p["fn"]()
        except Exception as e:  # noqa: BLE001 — volta para a linha de fundo
            p["erro"] = e
        finally:
            p["pronto"].set()

    def chamar(self, fn):
        if threading.current_thread() is threading.main_thread():
            return fn()
        p = {"fn": fn, "pronto": threading.Event()}
        self.pedido.emit(p)
        while not p["pronto"].wait(0.1):
            if getattr(self.j, "_fechada", False):
                raise RuntimeError("janela fechada durante o relatório")
        if "erro" in p:
            raise p["erro"]
        return p.get("res")


class Relatorio:
    """Um relatório: preparar (tela) → escrever (qualquer linha) → concluir (tela)."""

    def __init__(self, j, saidas: dict, combos: list[str], vistas: list[str], dados: dict | None, progresso=None):
        self.j, self.saidas, self.combos, self.vistas = j, dict(saidas), list(combos), list(vistas)
        self.dados = dict(dados or {})
        self.progresso = progresso                     # interface/barra_progresso.Progresso (ou None)
        self.pilha, self.varias, self.ativou, self.cursor = ExitStack(), False, False, False
        self.res = self.aisc = self.figuras = self.analises = None
        self.analise = j.cb_analise.currentData()
        self.aisc_antes = getattr(j, "aisc", None)
        self._n_fig, self._tot_fig, self._na_tela = 0, 1, None

    # ---- progresso / figuras ---------------------------------------------------------------------------------
    def _passo(self, faixa, k, n, etapa: str):
        if self.progresso is not None:
            self.progresso.trecho(*faixa)(k, n, etapa)

    def _figura(self, original):
        """imagem_analise com progresso (preparar) e, chamada da linha de fundo, desenhada na linha da tela."""
        def fig(*a, **kw):
            self._n_fig += 1
            if threading.current_thread() is threading.main_thread():
                self._passo(FIGURAS, min(self._n_fig, self._tot_fig), self._tot_fig,
                            f"Relatório: figura {self._n_fig}…")
                return original(*a, **kw)
            return self._na_tela.chamar(lambda: original(*a, **kw))
        return fig

    # ---- fases --------------------------------------------------------------------------------------------------
    def preparar(self):
        """Linha da tela: normas, serviço, verificação e figuras (a ordem e as regras do gerar_relatorio de antes)."""
        from nucleo import cache_disco as CD, legenda_cache as LC, relatorio_analise as R
        from nucleo.memoria_calculo import opcoes as OP
        from interface.janela import plotter_lote as PL
        j, dados, saidas, pilha = self.j, self.dados, self.saidas, self.pilha
        self.ativou = CD.pasta(j.proj) is None              # o que não mudou vem do disco (20/dez)
        if self.ativou:
            CD.ativar(j.proj, CD.pasta_padrao(next(iter(saidas.values()))))
        CD.uso(j.proj, zerar=True)
        from interface.janela import cache_figuras as CF
        pilha.enter_context(CF.pacote(j))                  # figuras novas num arquivo só (tempo-59)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.cursor = True
        self._tot_fig = 12 + len(j.proj.sap.padroes) + len(self.combos) * len(self.vistas)
        self._fig_antes = j.__dict__.get("imagem_analise")
        if self.progresso is not None or self._na_tela is not None:
            j.imagem_analise = self._figura(j.imagem_analise)
        pilha.enter_context(PL.lote(j))                    # figuras do Word e do PowerPoint: um plotter por tamanho
        pilha.enter_context(LC.ativa(CD.pasta(j.proj)))    # escalas de cores iguais: do cache (r26)
        if "word" in saidas or "smath" in saidas:          # escalas em PNG desenhadas noutro processo (r39)
            from nucleo import legenda_processo as LP
            pilha.enter_context(LP.antecipadas(len(self.combos) * len(self.vistas)))
        self.varias = j._verificar_normas(dados, pilha, saidas, self.analise)   # normas do relatório (21/dez)
        if dados.get("verificar") and not getattr(j, "aisc", None) and "word" in saidas \
                and R.tem(dados.get("conteudo"), "desloc"):
            j._servico_antes(dados)                        # ELS no modelo antes: a chave do cache é a do modelo final
        if dados.pop("verificar", False) and not getattr(j, "aisc", None):   # Word, PowerPoint e SMath
            j.aisc = j.proj.verificar_aisc("1a", True, j.cb_motor.currentData())
        cont = dados.get("conteudo")
        for k, v in (("abrac_res", "abracadeiras"), ("fadiga_res", "fadiga"), ("icamento_res", "icamento")):
            dados.setdefault(k, getattr(j, k, None) if OP.verif(dados, v) else None)   # diagnóstico e tabelas
        aisc = (getattr(j, "aisc", None) or None) if R.tem(cont, "verificacao") else None
        self.aisc = aisc if OP.verif(dados, "barras") else None   # verificação das barras desligada (21/dez)
        self.res = R.resumos(j.proj, self.combos, self.analise)
        self.figuras = {}
        if "word" in saidas or "pptx" in saidas:
            pasta = Path(next(iter(saidas.values()))).parent / "imagens"
            pasta.mkdir(parents=True, exist_ok=True)
            if "word" in saidas:
                serv = j._garantir_servico(dados, self.analise) if R.tem(cont, "desloc") else []
                pilha.enter_context(CD.congelado(j.proj))   # modelo fixo até o fim: hash 1× (não 1×/figura)
                self.figuras = j.imagens_memoria(pasta, self.combos, self.vistas, servico=serv,
                                                 deformada=bool(dados.get("deformada_fig")),
                                                 razao_limite=float(dados.get("razao_rotulo") or 0.80))
        pilha.enter_context(CD.congelado(j.proj))          # sem Word: daqui (rodada 11 de tempo)
        # fotos de cada análise em 4 ângulos: no PowerPoint, no Word (Apêndice B) e no SMath
        pasta_an = Path(next(iter(saidas.values()))).parent / "imagens"
        self.analises = j.imagens_pptx(pasta_an, self.combos, self.vistas) if self.vistas else []

    def escrever(self) -> dict:
        """Os documentos (qualquer linha; figura adiada é desenhada na tela)."""
        from nucleo import png_fundo as PF
        from nucleo.smath import figuras_antes as FA
        with PF.manter():                                  # r37: as figuras recém-gravadas para os três documentos
            try:
                if "smath" in self.saidas and "word" in self.saidas:   # r39: fotos do SMath durante o Word
                    FA.antecipar(self.analises)
                return self._escrever()
            finally:
                FA.soltar()

    def _escrever(self) -> dict:
        from nucleo import memoria_mc, relatorio_analise as R
        j, dados, saidas = self.j, self.dados, self.saidas
        feitos, n = {}, len(saidas)
        if "word" in saidas:
            self._passo(DOCUMENTOS, len(feitos), n, "Relatório: memória de cálculo (Word)…")
            feitos["word"] = memoria_mc.gerar(j.proj, saidas["word"], self.res, self.figuras, self.aisc, dados,
                                              self.analise, analises=self.analises)
        if "smath" in saidas:
            self._passo(DOCUMENTOS, len(feitos), n, "Relatório: SMath…")
            feitos["smath"] = R.gerar_smath(j.proj, saidas["smath"], self.res, aisc=self.aisc,
                                            analises=self.analises, passo=dados.get("passo", "pior"), dados=dados)
        if "pptx" in saidas:
            self._passo(DOCUMENTOS, len(feitos), n, "Relatório: PowerPoint…")
            feitos["pptx"] = R.gerar_pptx(j.proj, saidas["pptx"], self.res, [], aisc=self.aisc,
                                          analises=self.analises, passo=dados.get("passo", "pior"), dados=dados)
        return feitos

    def concluir(self):
        """Linha da tela, sempre (deu certo ou não)."""
        from nucleo import cache_disco as CD, png_fundo as PF
        j = self.j
        try:
            self.pilha.close()
        finally:
            if getattr(self, "_fig_antes", None) is not None:
                j.imagem_analise = self._fig_antes
            else:
                j.__dict__.pop("imagem_analise", None)
            PF.soltar_bytes()                              # PNG guardados para o Word (r26)
            if self.varias:
                j.aisc = self.aisc_antes                   # a tela continua com a verificação de antes
            if self.cursor:
                QApplication.restoreOverrideCursor()
                self.cursor = False
            if j.proj is not None:
                u = CD.uso(j.proj)
                j.log(f"Memória: reaproveitado do cache ({CD.pasta(j.proj)}): {u.get('figuras', 0)} figura(s), "
                      f"{u.get('rodadas', 0)} rodada(s), {u.get('verificacao', 0)} verificação(ões)")
                if self.ativou:
                    CD.desativar(j.proj)
            if self.progresso is not None:
                self.progresso.fim()

    def logar(self, feitos: dict):
        for k, a in feitos.items():
            self.j.log(f"Relatório {k}: {a}")


def sincrono(j, saidas, combos, vistas, dados) -> dict:
    job = Relatorio(j, saidas, combos, vistas, dados)
    try:
        job.preparar()
        feitos = job.escrever()
    finally:
        job.concluir()
    job.logar(feitos)
    return feitos


def em_segundo_plano(j, saidas, combos, vistas, dados) -> Relatorio:
    """Botão Relatório: figuras na tela com progresso; documentos em 2º plano (a janela fica livre; Rodar e o
    editor desligados até acabar, como na análise). O resultado vai para o log (e para job.feitos)."""
    from interface.janela.trabalho import Trabalho
    prog = j._progresso()
    prog.iniciar("Relatório: figuras…")
    prog.sem_cancelar()
    job = Relatorio(j, saidas, combos, vistas, dados, progresso=prog)
    job._na_tela = NaTela(j)
    job.feitos = None
    try:
        job.preparar()
    except Exception:
        job.concluir()
        raise
    if job.cursor:                                         # a janela volta a responder durante os documentos
        QApplication.restoreOverrideCursor()
        job.cursor = False
    th = QThread(j)
    tr = Trabalho(job.escrever)
    tr.moveToThread(th)
    th.started.connect(tr.executar)
    tr.nome = "relatorio"

    def terminou(feitos):
        job.concluir()
        job.feitos = feitos
        if not getattr(j, "_fechada", False):
            job.logar(feitos)
            j.log("Relatório pronto.")

    def falhou(t: str):
        job.concluir()
        if getattr(j, "_fechada", False):
            return
        from nucleo import registro_erros as RE
        RE.registrar_texto(t, "relatório", "relatorio")
        j.log(t)
        QMessageBox.warning(j, "Relatório", t.strip().splitlines()[-1])
    job._na_tela.ok, job._na_tela.erro = terminou, falhou
    tr.terminou.connect(job._na_tela._ok)
    tr.falhou.connect(job._na_tela._erro)
    for s in (tr.terminou, tr.falhou):
        s.connect(th.quit)
    th.finished.connect(j._trabalho_fim)
    j._threads.append((th, tr))
    j._liberar(False)
    j.log("Relatório: figuras prontas — gerando os documentos em 2º plano (a janela continua livre).")
    th.start()
    return job
