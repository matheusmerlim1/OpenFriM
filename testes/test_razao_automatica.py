"""Erro de 16/dez: clicar em Razão (norma) sem ter verificado só dizia "rode a verificação primeiro" e as barras
não ganhavam cor. Agora roda a verificação pela norma do modelo e pinta pela razão."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes.test_interface_solidworks import app, j  # noqa: E402,F401


def test_razao_sem_verificacao_roda_a_verificacao(j, tmp_path, monkeypatch):
    from nucleo import modelador as M
    m = j.proj.sap
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000))]
    M.adicionar_barra(m, n[0], n[1], "W")
    M.adicionar_barra(m, n[1], n[2], "W")
    if not j.proj.combos_aco():
        M.carga_distribuida(m, next(iter(m.padroes)), next(iter(m.barras)), "Gravity", 1.0, 1.0)
    assert j.proj.combos_aco()
    rodou = []
    j.aisc = None
    monkeypatch.setattr(j, "_pode_rodar", lambda: True)
    monkeypatch.setattr(j, "_em_segundo_plano", lambda func, cb, *a, **k: rodou.append((func, cb, a)))
    j.mostrar_resultado("Razão (norma)")
    assert len(rodou) == 1 and rodou[0][0] == j.proj.verificar_aisc and rodou[0][1] == j._verificou
    rodou.clear()
    j.aisc = {f: {"razao": 0.5, "secao": "x", "combo": "c", "eq": "H1-1"} for f in j.proj.sap.barras}
    j.mostrar_resultado("Razão (norma)")                    # já verificado: só troca a vista
    assert not rodou and j.cb_vista.currentText() == "Razão (norma)"
    j.aisc = None
