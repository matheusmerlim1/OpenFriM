"""Aplica uma predefinição do relatório (interface/relatorio_predef) aos controles do diálogo (21/dez): conteúdo,
seções e índices, verificações, nível de detalhe, figuras, tabelas e formatação. None = memória aprovada."""
from __future__ import annotations

from PySide6.QtCore import Qt

from nucleo.memoria_calculo import opcoes as OP
from nucleo.relatorio_analise import CONTEUDOS


def _dado(cb, v):
    i = cb.findData(v)
    if i >= 0:
        cb.setCurrentIndex(i)


def aplicar(dlg, o: dict | None):
    o = dict(o or {})
    original = not o
    p = {**OP.PADRAO, **o}
    # conteúdo (o preset "Completo" quando a predefinição não diz)
    cont = o.get("conteudo") or list(CONTEUDOS)
    dlg._mudando = True
    for k, c in dlg.ck_cont.items():
        c.setChecked(k in cont)
    dlg._mudando = False
    dlg._cont_mudou(vistas_tambem=original)
    if "vistas" in o:
        for k in range(dlg.lst_vistas.count()):
            it = dlg.lst_vistas.item(k)
            it.setCheckState(Qt.Checked if it.text() in o["vistas"] else Qt.Unchecked)
    if "formatos" in o:
        for k, c in dlg.ck.items():
            c.setChecked(k in o["formatos"])
    off = set(p["secoes_off"] or ())
    for k, c in {**dlg.ck_ind, **dlg.ck_sec}.items():
        c.setChecked(k not in off)
    dlg.ck_simbolos.setChecked(bool(p["lista_simbolos"]))
    normas = o.get("normas") or dlg.normas_modelo
    for n, c in dlg.ck_norma.items():
        c.setChecked(n in normas)
    voff = set(p["verificacoes_off"] or ())
    for k, c in dlg.ck_verif.items():
        c.setChecked(k not in voff)
    _dado(dlg.cb_nivel, p["nivel"])
    _dado(dlg.cb_det_sec, p["detalhe_secoes"])
    _dado(dlg.cb_passo, p["passo"])
    dlg.sp_passo_min.setValue(float(p["passo_min"] or 0))
    dlg.ck_verificar.setChecked(bool(o.get("verificar", True)))
    _dado(dlg.cb_tam_fig, float(p["largura_fig"]))
    dlg.sp_razao.setValue(float(p["razao_rotulo"] or 0.80))
    dlg.ck_deformada.setChecked(bool(p["deformada_fig"]))
    if "criterio_flecha" in o:
        _dado(dlg.cb_crit, o["criterio_flecha"])
        _dado(dlg.cb_viga, (o.get("tipo_flecha") or {}).get("viga"))
        dlg.sp_flecha.setValue(float(o.get("limite_flecha") or 360))
    dlg.ck_dividir.setChecked(bool(p["dividir_tabelas"]))
    dlg.sp_max_lin.setValue(int(p["max_linhas"] or 0))
    _dado(dlg.cb_papel, p["papel"])
    _dado(dlg.cb_orient, p["orientacao"])
    dlg.ed_logo.setText(str(p["logo"] or ""))
    pers = p["formatacao"] == "personalizado"
    dlg._fmt_pers = {k: p[k] for k in OP.ABNT} if pers else dlg._fmt_pers
    dlg.rb_abnt.blockSignals(True)
    (dlg.rb_pers if pers else dlg.rb_abnt).setChecked(True)
    dlg.rb_abnt.blockSignals(False)
    dlg.formatacao_mudou(inicial=True)
