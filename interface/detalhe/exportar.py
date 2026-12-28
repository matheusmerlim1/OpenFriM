"""Exportar as folhas do detalhamento: PDF (todas as folhas, vetorial — a mesma pintura da tela, texto pesquisável)
e DXF (nucleo/detalhe/dxf). Assinatura: o PDF pode sair assinado pela assinatura protegida por senha
(nucleo/assinatura_senha.para_impressao) — a senha é pedida a cada exportação e é OPCIONAL: vazia, cancelada ou
errada, o PDF sai igual, com o campo do responsável técnico em branco (sem erro, sem bloquear)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, QSizeF
from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

DPI_PDF = 600


def pdf(des, arquivo) -> Path:
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    from interface.detalhe.cena import pintar_folha
    w = QPdfWriter(str(arquivo))
    w.setResolution(DPI_PDF)
    w.setTitle(I.t("Detalhamento"))
    w.setCreator("OpenFriM")
    pt = None
    for k, fo in enumerate(des.folhas):
        W, H = F.tamanho(fo.formato)
        lay = QPageLayout(QPageSize(QSizeF(W, H), QPageSize.Millimeter), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0))
        if pt is None:
            w.setPageLayout(lay)
            pt = QPainter(w)
        else:
            w.setPageLayout(lay)
            w.newPage()
        pt.setRenderHint(QPainter.Antialiasing)
        pintar_folha(pt, des, k, QRectF(0, 0, w.width(), w.height()))
    if pt is not None:
        pt.end()
    return arquivo


def assinatura_com_senha(pai, pedir_senha=None) -> dict | None:
    """Pede a senha (opcional) e devolve {"png", "nome", "crea"} da assinatura protegida, ou None (sem senha,
    senha errada, sem assinatura cadastrada ou o módulo ausente nesta versão). pedir_senha() → str | None: testes."""
    try:
        import nucleo.assinatura_senha as AS                # módulo da assinatura (branch própria; pode faltar)
    except ImportError:
        return None
    try:
        if not AS.existe():
            return None
    except (OSError, ValueError, AttributeError):
        return None
    if pedir_senha is None:
        from PySide6.QtWidgets import QInputDialog, QLineEdit
        s, ok = QInputDialog.getText(pai, I.t("Assinatura"),
                                     I.t("Senha da assinatura (deixe vazio para exportar sem assinatura):"),
                                     QLineEdit.Password)
        senha = s if ok else None
    else:
        senha = pedir_senha()
    if not senha:
        return None
    try:
        return AS.para_impressao(senha)
    except Exception:                                 # noqa: BLE001 — senha errada etc.: sai sem assinatura
        return None
