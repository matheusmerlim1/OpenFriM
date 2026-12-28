"""Aba "9 Detalhamento" do CommandManager (depois da 8 Referência): as folhas de desenho do modelo aberto, como o
desenho do SOLIDWORKS. Ao abrir a aba, a área central troca a vista 3D pelo editor das folhas (interface/detalhe/
editor); ao sair, volta a vista 3D. Mesma lógica das outras abas, grupos separados por traço, da esquerda para a
direita:
    Folha     — Folha de conjunto (gera/atualiza do modelo), Gerar automático, Tamanho da folha ▾
    Anotação  — Balão, Nota
    Editar    — Desfazer/Refazer na folha (Ctrl+Z/Ctrl+Y na folha), Apagar da folha, Mostrar ocultos
    Exportar  — Exportar PDF, Exportar DXF"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from interface.detalhe import acoes
from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TITULO = "9 Detalhamento"
DICA_ABA = ("Detalhamento: folhas de desenho do modelo (isométrica com a lista de corte e balões; vistas frontal, "
            "superior e lateral com as cotas), editáveis como no SOLIDWORKS; exporta PDF e DXF")
GRUPOS = {
    "Folha": ("Folha de conjunto", "Gerar automático", "Tamanho da folha"),
    "Anotação": ("Balão", "Nota"),
    "Editar": ("Desfazer na folha", "Refazer na folha", "Apagar da folha", "Mostrar ocultos"),
    "Exportar": ("Exportar PDF", "Exportar DXF"),
}


def editor(j):
    """Editor das folhas (criado na 1ª vez, no lugar da vista 3D)."""
    ed = getattr(j, "det_editor", None)
    if ed is None:
        from interface.detalhe.editor import EditorDetalhe
        from interface.detalhe.ferramentas import Ferramentas
        ed = j.det_editor = EditorDetalhe()
        Ferramentas(ed)
        ed.hide()
        j._grade_centro.addWidget(ed, 0, 1)
        ed.mudou.connect(lambda: (setattr(j, "modificado", True), j._titulo()))
    return ed


def entrar(j):
    """Mostra as folhas do modelo aberto no lugar da vista 3D."""
    m = getattr(getattr(j, "proj", None), "sap", None)
    ed = editor(j)
    if m is None:
        return ed
    ed.abrir(m)
    j.divisor.hide()
    ed.show()
    return ed


def sair(j):
    ed = getattr(j, "det_editor", None)
    if ed is not None and not ed.isHidden():
        if ed.ferramentas is not None:
            ed.ferramentas.ativar(None)
        ed.hide()
        j.divisor.show()


def ativa(j) -> bool:
    ed = getattr(j, "det_editor", None)
    return ed is not None and not ed.isHidden()


def _no_editor(j, func):
    """Comando da faixa: abre a aba se preciso e aplica no editor."""
    if not ativa(j):
        j.cm.mostrar(TITULO)
    ed = entrar(j) if not ativa(j) else j.det_editor
    if ed.m is not None:
        func(ed)


def _pasta(j) -> Path:
    arq = getattr(getattr(j, "proj", None), "arquivo", None)
    return Path(arq).parent if arq else Path.home()


def _nome(j, ext: str) -> str:
    arq = getattr(getattr(j, "proj", None), "arquivo", None)
    return str(_pasta(j) / ((Path(arq).stem if arq else "detalhamento") + " - detalhamento" + ext))


def exportar_pdf(j, arquivo: str | None = None, pedir_senha=None):
    """Arquivo › PDF: todas as folhas; a senha da assinatura é opcional (sem ela o campo sai em branco)."""
    ed = entrar(j) if not ativa(j) else j.det_editor
    if ed.m is None:
        return None
    if arquivo is None:
        arquivo, _ = QFileDialog.getSaveFileName(j, I.t("Exportar PDF"), _nome(j, ".pdf"), "PDF (*.pdf)")
        if not arquivo:
            return None
    from interface.detalhe import exportar as EX
    from nucleo.detalhe import folha as FO
    ass = EX.assinatura_com_senha(j, pedir_senha)
    des = FO.gerar(ed.m, ed.estado, assinatura=ass, cache=ed._cache)
    r = EX.pdf(des, arquivo)
    j.log(f"Detalhamento salvo em PDF: {r}" + ("" if ass else f" ({I.t('sem assinatura')})"))
    return r


def exportar_dxf(j, arquivo: str | None = None):
    ed = entrar(j) if not ativa(j) else j.det_editor
    if ed.m is None:
        return None
    if arquivo is None:
        arquivo, _ = QFileDialog.getSaveFileName(j, I.t("Exportar DXF"), _nome(j, ".dxf"), "DXF (*.dxf)")
        if not arquivo:
            return None
    from nucleo.detalhe import dxf
    try:
        r = dxf.exportar(ed.des, arquivo)
    except OSError as ex:
        QMessageBox.warning(j, I.t("Exportar DXF"), str(ex))
        return None
    j.log(f"Detalhamento salvo em DXF: {r}")
    return r


def aba_detalhamento(j, cm, c):
    p = cm.aba(TITULO, DICA_ABA)
    p.grande(c("tabela", "Folha de conjunto", lambda: _no_editor(j, lambda ed: ed.regenerar(ajustar=True)),
               "Folhas do modelo aberto: 1 = isométrica com a lista de corte e os balões; 2 = vistas frontal, "
               "superior e lateral com as cotas (atualiza com o modelo; as suas edições continuam valendo)"))
    p.grande(c("recarregar", "Gerar automático", lambda: _no_editor(j, acoes.automatico),
               "Volta vistas, escalas, cotas e balões ao automático (carimbo, notas e balões colocados ficam)"))
    tam = [c("tabela", f"Folha {f}", lambda f=f: _no_editor(j, lambda ed: acoes.formato(ed, f)),
             f"Folha {f} ({F.FORMATOS[f][0]:.0f} × {F.FORMATOS[f][1]:.0f} mm, paisagem)") for f in F.FORMATOS]
    j.ac_det_tamanho = c("tabela", "Tamanho da folha", lambda: None, "Tamanho da folha: A1, A2, A3 ou A4 (paisagem)")
    p.grande(j.ac_det_tamanho, tam)
    p.separador()
    p.grande(c("cota", "Balão", lambda: _no_editor(j, lambda ed: ed.ferramentas.ativar("balao")),
               "Balão: clique numa barra de uma vista — o número é o do item da lista de corte daquela barra "
               "(arraste para mover; Delete apaga)"))
    p.grande(c("cota", "Nota", lambda: _no_editor(j, lambda ed: ed.ferramentas.ativar("nota")),
               "Nota de texto: clique onde ela vai e escreva (duplo clique edita; arraste para mover)"))
    p.separador()
    p.coluna([c("tabela", "Desfazer na folha", lambda: _no_editor(j, lambda ed: ed.desfazer()),
                "Desfazer a última edição da folha"),
              c("tabela", "Refazer na folha", lambda: _no_editor(j, lambda ed: ed.refazer()), "Refazer a edição desfeita")])
    p.coluna([c("tabela", "Apagar da folha", lambda: _no_editor(j, lambda ed: acoes.ocultar(ed, ed.selecionados())),
                "Apagar/ocultar o que está selecionado na folha (cota, balão, nota) — Delete"),
              c("tabela", "Mostrar ocultos", lambda: _no_editor(j, acoes.mostrar_ocultos),
                "Mostra de novo as cotas e os balões ocultos")])
    p.separador()
    p.grande(c("tabela", "Exportar PDF", lambda: exportar_pdf(j),
               "Salva todas as folhas num PDF (vetorial); a senha da assinatura é opcional"))
    p.grande(c("tabela", "Exportar DXF", lambda: exportar_dxf(j),
               "Salva as folhas num DXF (mm; camadas moldura, carimbo, vistas, cotas, balões, tabela, texto)"))
    cm.abas.currentChanged.connect(lambda _k: entrar(j) if cm.atual() == TITULO else sair(j))
    return p
