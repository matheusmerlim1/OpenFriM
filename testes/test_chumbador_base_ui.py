"""Placa de base na janela do chumbador (29/dez, detalhamento item 8 — coordenador: "placa de base com 16 mm
fixos"): espessura tp, placa B × L e "Base sobre" na janela real, visíveis só na placa, com o bloco reaproveitando
B × L × H; os valores chegam à verificação (normalizar) e ao desenho; cada campo novo tem o balão animado."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _visivel(dlg, w):
    return dlg.f2.isRowVisible(w)


def test_campos_da_placa_so_na_placa_e_valores(app):
    from interface.chumbador_ui import DialogoChumbador
    from nucleo import chumbadores as CH
    dlg = DialogoChumbador(None, {})
    assert dlg.cb_lig.currentData() == "placa"
    assert all(_visivel(dlg, w) for w in (dlg.cb_base, dlg.sp_tp, dlg.sp_pbx, dlg.sp_pby))
    assert dlg.sp_tp.value() == 16.0 and dlg.sp_pbx.specialValueText().startswith("automático")
    dlg.sp_tp.setValue(25)
    dlg.sp_pbx.setValue(450)
    v = dlg.valores()
    assert v["tp"] == 25 and v["placa_bx"] == 450 and v["placa_by"] is None and v["base_sobre"] == "nada"
    dlg.cb_base.setCurrentIndex(dlg.cb_base.findData("bloco"))
    assert _visivel(dlg, dlg.sp_bx) and _visivel(dlg, dlg.sp_hp) and _visivel(dlg, dlg.sp_laje)
    assert not _visivel(dlg, dlg.sp_borda) and not _visivel(dlg, dlg.sp_ha)
    assert dlg.f2.labelForField(dlg.sp_bx).text() == "Bloco B (em X):"
    dlg.sp_bx.setValue(500)
    dlg.sp_by.setValue(500)
    dlg.sp_hp.setValue(300)
    dlg.sp_laje.setValue(150)
    n = CH.normalizar(dlg.valores())
    assert n["ha"] == pytest.approx(450.0) and n["borda"] == pytest.approx(150.0) and n["tp"] == 25.0
    dlg.cb_base.setCurrentIndex(dlg.cb_base.findData("laje"))
    assert _visivel(dlg, dlg.sp_laje) and not _visivel(dlg, dlg.sp_bx) and not _visivel(dlg, dlg.sp_ha)
    assert dlg.f2.labelForField(dlg.sp_laje).text() == "Espessura da laje:"
    dlg.cb_lig.setCurrentIndex(dlg.cb_lig.findData("ressalto"))
    assert not _visivel(dlg, dlg.cb_base) and not _visivel(dlg, dlg.sp_tp)
    assert dlg.f2.labelForField(dlg.sp_bx).text() == "Ressalto B (em X):"
    dlg.close()


def test_reabrir_mantem_os_dados(app):
    from interface.chumbador_ui import DialogoChumbador
    dlg = DialogoChumbador(None, {"tp": 20.0, "placa_bx": 380.0, "placa_by": 300.0, "base_sobre": "sapata"})
    v = dlg.valores()
    assert (v["tp"], v["placa_bx"], v["placa_by"], v["base_sobre"]) == (20.0, 380.0, 300.0, "sapata")
    dlg.close()


def test_balao_animado_nos_campos_novos(app):
    from interface import dica_campos as DC
    from interface.chumbador_ui import DialogoChumbador
    from interface.dica_campo_anim import TIPOS
    from interface.dicas_campos_base import DICAS_BASE
    from nucleo import idioma as I
    dlg = DialogoChumbador(None, {})
    for w in (dlg.cb_base, dlg.sp_tp, dlg.sp_pbx, dlg.sp_pby):
        lb = dlg.f2.labelForField(w)
        assert getattr(lb, "_ofm_dica", None) is lb and getattr(w, "_ofm_dica", None) is lb, lb.text()
        titulo, anim, _txt = DC.conteudo(lb)
        assert anim in TIPOS and anim.startswith("base_")
    F = DC.filtro()
    F.alvo = dlg.f2.labelForField(dlg.sp_tp)
    b = F.abrir(forcar=True)
    assert b is not None and b.tela.chave == "campo:base_tp"
    vistos = set()
    from interface import dica_campo_pincel as PI
    for t in (0.0, 0.7, 1.5):
        b.tela.t = t
        b.tela.grab()
        vistos.add(PI.ULTIMO.destaque)
    assert len(vistos) > 1                                    # a espessura muda com o tempo
    F.fechar()
    for cod in ("en", "es"):
        tr = I._ler(cod)
        assert all(tr.t(txt) != txt for _a, txt in DICAS_BASE.values()), cod
    dlg.close()
