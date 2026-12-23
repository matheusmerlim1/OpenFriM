"""Rodada 11 de tempo (23/dez): flecha em serviço (memória de cálculo, NBR 8800 Anexo C) — os nós de cada barra por
fatias do lexsort (era uma máscara por barra: 17 mil × 30 mil comparações por combinação no andaime grande) e os
deslocamentos em eixos SAP + comprimentos uma vez por combinação (eram por elemento). Mesmos números, bit a bit,
que as contas de antes (copiadas aqui)."""
import numpy as np

from nucleo.memoria_calculo import flecha_els as FE
from nucleo.memoria_calculo.calculos import _geo_flechas
from testes.test_simulacoes import XZ, app, desenhar, distribuida, fixar, j  # noqa: F401


def _pontos_antes(proj, combo):
    prep = _geo_flechas(proj, combo)
    no, seg, barras, L, U, t, ni, nj = prep
    por = {}
    o = np.lexsort((t, seg))
    for s, f in enumerate(barras):
        k = o[seg[o] == s]
        por[int(f)] = (no[k], t[k])
    return por


def test_flecha_igual_as_contas_de_antes(j):  # noqa: F811
    L, n = 6000.0, 5
    m = desenhar(j, XZ, [((k * L / n, 0), L / n, 0) for k in range(n)] + [((L, 0), 1500.0, 0)]
                 + [((0, 0), 3000.0, 90)])
    fixar(j, [(0, 0, 0), (L, 0, 0)], "Garfo (U1 U2 U3 R1)")
    distribuida(j, "Q", [((k + 0.5) * L / n, 0, 0) for k in range(n)] + [(L + 700.0, 0, 0)], 10.0)
    j.editor.m.padroes["Q"].tipo = "Live"
    j.editor._editou()
    rods, _ = FE.rodadas_servico(j.proj)
    for c, rod in rods.items():
        por, _ = FE._pontos(j.proj, c)
        antes = _pontos_antes(j.proj, c)
        assert list(por) == list(antes)
        for f in por:
            for a, b in zip(por[f], antes[f]):
                assert a.dtype == b.dtype and a.tobytes() == b.tobytes()
        D = j.proj.deslocamentos_sap(rod)[:, :3]
        comps = {f: FE._eixo(m, f)[1] for f in m.barras}
        for el in FE.elementos(m):
            if all(f in por for f, _ in el["barras"]):
                novo = FE.flecha(j.proj, rod, el, por, D, comps)
                assert np.float64(novo).tobytes() == np.float64(FE.flecha(j.proj, rod, el, por)).tobytes()
    lin = FE.verificar(j.proj, rods)
    assert lin and all(x["delta"] > 0 for x in lin)
