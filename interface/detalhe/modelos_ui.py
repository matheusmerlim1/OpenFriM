"""Modelo de folha na aba Detalhamento (como o "Formato de folha" do SOLIDWORKS): voltar ao padrão do OpenFriM, abrir
um modelo (.json do OpenFriM, .dxf de formato de folha — o do SOLIDWORKS salvo como DXF —, ou .slddrt/.drwdot
convertido pelo SOLIDWORKS próprio do OpenFriM) e salvar o modelo da folha atual em .json. O modelo vai junto com o
projeto (estado "modelos") e vale para a folha atual (ou todas)."""
from __future__ import annotations

import tempfile
from pathlib import Path

from nucleo import idioma as I
from nucleo.detalhe import modelos_folha as MF

FILTRO = "Modelo de folha (*.json *.dxf *.slddrt *.drwdot)"


def _fid(ed) -> str:
    return ed.des.folhas[ed.k].id.split(".L")[0]


def aplicar(ed, mod: dict | None, todas: bool = False):
    """mod None ou padrão = o formato do OpenFriM (a folha mantém o tamanho)."""
    from nucleo.detalhe import folhas as FL
    alvo = None if todas else _fid(ed)

    def f(e):
        for r in FL.fixar(e, getattr(ed.des, "padrao", None)):
            if alvo is not None and str(r["id"]) != alvo:
                continue
            if mod is None or MF.e_padrao(mod):
                r.pop("modelo", None)
            else:
                e["modelos"][mod["nome"]] = MF.normalizar(mod)
                r["modelo"] = mod["nome"]
                r["formato"] = mod["formato"]
        usados = {str(r.get("modelo")) for r in e["folhas"] if r.get("modelo")}
        e["modelos"] = {k: v for k, v in e["modelos"].items() if k in usados}
    ed.editar(I.t("Modelo de folha"), f)


def ler(arquivo, sw=None) -> dict:
    """Modelo de um arquivo: .json (OpenFriM), .dxf, .slddrt/.drwdot (SOLIDWORKS próprio → DXF)."""
    p = Path(arquivo)
    ext = p.suffix.lower()
    if ext == ".json":
        return MF.abrir(p)
    if ext == ".dxf":
        return MF.importar_dxf(p)
    if ext in (".slddrt", ".drwdot"):
        from nucleo.detalhe import sw_formato
        with tempfile.TemporaryDirectory() as tmp:
            dxf = sw_formato.converter(p, Path(tmp) / (p.stem + ".dxf"), sw=sw)
            return MF.importar_dxf(dxf, nome=p.stem)
    raise ValueError(I.t("Formato não reconhecido: use .json, .dxf, .slddrt ou .drwdot"))


def abrir(ed, arquivo: str | None = None, todas: bool = False, sw=None) -> dict | None:
    if arquivo is None:
        from PySide6.QtWidgets import QFileDialog
        arquivo, _ = QFileDialog.getOpenFileName(ed, I.t("Modelo de folha"), "", FILTRO)
        if not arquivo:
            return None
    try:
        mod = ler(arquivo, sw)
    except (OSError, ValueError, RuntimeError, ImportError) as ex:
        _aviso(ed, f"{I.t('Não foi possível abrir o modelo de folha')}: {ex}")
        return None
    aplicar(ed, mod, todas)
    n = len(mod.get("campos") or {})
    ed.lb_status.setText(I.t("Modelo de folha \"{}\": {} campo(s) do carimbo reconhecido(s)").format(mod["nome"], n))
    return mod


def salvar(ed, arquivo: str | None = None):
    fo = ed.des.folhas[ed.k]
    mod = fo.modelo or MF.padrao(fo.formato)
    if arquivo is None:
        from PySide6.QtWidgets import QFileDialog
        arquivo, _ = QFileDialog.getSaveFileName(ed, I.t("Salvar modelo de folha"), mod["nome"] + ".json",
                                                 "JSON (*.json)")
        if not arquivo:
            return None
    return MF.salvar(mod, arquivo)


def _aviso(ed, txt: str):
    ed.lb_status.setText(txt)
    if getattr(ed, "pedir_form", None) is None and getattr(ed, "pedir_texto", None) is None:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(ed, I.t("Modelo de folha"), txt)
