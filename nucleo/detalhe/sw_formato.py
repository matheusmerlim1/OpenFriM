"""Formato de folha do SOLIDWORKS (.slddrt) ou modelo de desenho (.drwdot) → DXF, com o SOLIDWORKS PRÓPRIO do
OpenFriM (nucleo/sw_proprio: instância separada, na área de trabalho virtual dela — nunca o SOLIDWORKS do usuário).
O DXF vira modelo de folha em nucleo/detalhe/modelos_folha.importar_dxf.

converter(origem, destino, sw=None) — sw = objeto SldWorks já aberto (testes passam um falso); None = conecta na
instância própria e a fecha no fim, se foi aberta aqui."""
from __future__ import annotations

from pathlib import Path

from nucleo import idioma as I

TIPO_DESENHO = 3                  # swDocDRAWING
SILENCIOSO = 1                    # swOpenDocOptions_Silent
SALVAR_COPIA = 2                  # swSaveAsOptions_Copy


def _byref():
    try:
        import pythoncom
        from win32com.client import VARIANT
        return (VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0), VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0))
    except ImportError:
        return 0, 0


def _abrir_doc(sw, origem: Path):
    e, w = _byref()
    if origem.suffix.lower() == ".drwdot":
        doc = sw.NewDocument(str(origem), 0, 0.0, 0.0)              # desenho novo a partir do modelo
        if doc is not None:
            return doc
    return sw.OpenDoc6(str(origem), TIPO_DESENHO, SILENCIOSO, "", e, w)


def converter(origem, destino, sw=None, log=lambda t: None) -> Path:
    origem, destino = Path(origem), Path(destino)
    if origem.suffix.lower() not in (".slddrt", ".drwdot"):
        raise ValueError(I.t("use um formato de folha (.slddrt) ou modelo de desenho (.drwdot) do SOLIDWORKS"))
    if not origem.exists():
        raise FileNotFoundError(str(origem))
    pid = criado = None
    if sw is None:
        from nucleo import sw_proprio
        sw, pid, criado = sw_proprio.conectar(log)
    try:
        doc = _abrir_doc(sw, origem)
        if doc is None:
            raise RuntimeError(I.t("o SOLIDWORKS não abriu o arquivo"))
        e, w = _byref()
        ok = doc.Extension.SaveAs(str(destino), 0, SALVAR_COPIA, None, e, w)
        try:
            sw.CloseDoc(doc.GetTitle() if callable(doc.GetTitle) else doc.GetTitle)
        except (AttributeError, TypeError):
            pass
        if not ok or not destino.exists():
            raise RuntimeError(I.t("o SOLIDWORKS não salvou o DXF"))
        return destino
    finally:
        if criado and pid:
            from nucleo import sw_proprio
            sw_proprio.fechar(pid)
