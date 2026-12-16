"""Prévia ao vivo dos recursos de soldagem (16/dez, como o SOLIDWORKS antes do ✓): Corte extrudado mostra o volume que
sai (amarelo, atravessando a espessura) e a chapa já com o furo; ✗ tira a prévia sem mudar nada; ✓ aplica. Tampa
também tem prévia."""
import numpy as np
import pytest

from nucleo import chapas as CH
from testes.test_chapas import _esboco_ret, app, j  # noqa: F401
from testes.test_soldagem_ui import _cliques, _portico


def _area_xy(pr):
    """Área (mm²) do anel do 1º prisma, no plano XY."""
    A = pr[0]["anel"][:, :2]
    return abs(float(np.dot(A[:, 0], np.roll(A[:, 1], -1)) - np.dot(A[:, 1], np.roll(A[:, 0], -1)))) / 2


def test_corte_mostra_volume_e_chapa_furada_cancelar_e_ok(j):
    m = j.proj.sap
    CH.nova(m.esboco, _esboco_ret(m, 1000, 600), 10.0, "A36")
    CH.reconstruir(m)
    corte = _esboco_ret(m, 900, 200)
    c = CH.lista(m.esboco)[0]
    j.esb._raio = lambda x, y: [np.array([500.0, 300.0, 900.0]), np.array([500.0, 300.0, -900.0])]
    j.ac_corte.trigger()
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("esboco", corte)                                    # chapa + esboço: prévia na hora
    atores = j.vista.renderer.actors
    assert "corte_previa" in atores and "corte_seta" in atores and "chapa_prevista" in atores
    assert "chapa_Chapa1" not in atores                                   # a original dá lugar à prevista
    pr = j.esb.volume_removido()
    assert _area_xy(pr) == pytest.approx(900 * 200, rel=1e-6)
    assert pr[0]["de"] < 0 and pr[0]["ate"] > 10.0                        # atravessa a espessura toda
    j.canto._x()                                                          # ✗
    assert "corte_previa" not in j.vista.renderer.actors and "chapa_Chapa1" in j.vista.renderer.actors
    assert not c.get("cortes")
    j.ac_corte.trigger()
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("esboco", corte)
    j.canto._ok()                                                         # ✓
    assert c["cortes"] == [corte] and "corte_previa" not in j.vista.renderer.actors


def test_tampa_tem_previa(j, monkeypatch):
    """(O Furo virou Hole Wizard: a prévia dele está em test_furo_hole_wizard.)"""
    m2, (a, b, c), (f1, f2), _ = _portico(j)
    j.ac_tampa.trigger()
    monkeypatch.setattr(j.esb, "_tela", lambda p: np.asarray(p, float)[[0, 2]])
    _cliques(j, monkeypatch, f2)
    j.esb.clique_solda(2000, 1900)
    assert "acessorio_previa" in j.vista.renderer.actors
    j.esb.fechar_solda()
    assert "acessorio_previa" not in j.vista.renderer.actors
