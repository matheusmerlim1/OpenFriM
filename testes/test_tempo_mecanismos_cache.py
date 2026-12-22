"""Conferência de mecanismo do Analisar guardada pelo hash do modelo (rodada 4 de tempo, 22/dez): F5 de novo sem
mexer no modelo não refaz a malha e a fatoração; qualquer mudança no modelo (apoio, rótula, nó) refaz."""
import time

from nucleo import modelador as M
from nucleo import modelos_prontos as MP
from nucleo import verificar_rigidez as VR


def _contar(monkeypatch):
    n = {"k": 0}
    orig = VR._mecanismos

    def conta(m):
        n["k"] += 1
        return orig(m)
    monkeypatch.setattr(VR, "_mecanismos", conta)
    VR._GUARDADOS.clear()
    return n


def test_guardado_igual_e_refeito_quando_o_modelo_muda(monkeypatch):
    n = _contar(monkeypatch)
    m = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 2})
    a = VR.mecanismos(m)
    assert a == [] and VR.mecanismos(m) == a and n["k"] == 1
    f = next(iter(m.barras))
    M.definir_rotulas(m, f, ("M2I", "M3I", "TI", "PI"), ("M2J", "M3J", "TJ", "PJ"))   # barra solta nas pontas
    b = VR.mecanismos(m)
    assert n["k"] == 2 and b == VR._mecanismos(m)
    b2 = VR.mecanismos(m)
    if b2:
        b2[0]["nos"].append(-1)                                   # cópia: mexer não estraga o guardado
        assert -1 not in VR.mecanismos(m)[0]["nos"]
    for j in list(m.restricoes):
        M.definir_apoio(m, j, (False,) * 6)
    VR.mecanismos(m)
    assert n["k"] >= 4


def test_tempo_folgado():
    m = MP.gerar("predio", {"vaos_x": 4, "vaos_y": 4, "pavimentos": 6, "contraventamento": True})
    VR._GUARDADOS.clear()
    VR.mecanismos(m)
    t0 = time.perf_counter()
    for _ in range(5):
        VR.mecanismos(m)
    assert time.perf_counter() - t0 < 10.0          # medido: ~0,03 s as 5 (antes ~0,3 s cada)
