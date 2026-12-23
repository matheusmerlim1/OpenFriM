"""Rodada 15: o sólido do modelo inteiro (perfil_ui.malha_modelo) calcula os anéis da seção e o ponto de inserção
(perfil_3d.aneis_locais) uma vez por seção e cardinal, não barra a barra — mesma malha bit a bit da conta por barra."""
import numpy as np
import pytest

pytest.importorskip("pyvista")

from interface import perfil_ui as PU  # noqa: E402
from nucleo import andaime as A  # noqa: E402
from nucleo import perfil_3d as P  # noqa: E402
from testes.modelos_grandes import andaime_grande, portico_misto  # noqa: E402


def _variado():
    m = andaime_grande(3, 1, 2, n_combos=1)
    feixe = A.secao_tubo(m, n=2)
    for k, f in enumerate(m.barras):                      # cardinais, ângulos e feixe misturados
        b = m.barras[f]
        b["cardinal"] = (1, 2, 5, 8, 10, 11)[k % 6]
        b["ang"] = (0.0, 30.0, 90.0)[k % 3]
        if k % 4 == 0:
            b["secao"] = feixe
    return m


@pytest.mark.parametrize("fazer", [_variado, portico_misto])
def test_malha_igual_a_da_conta_por_barra(fazer):
    m = fazer()
    itens = [P.solido(m, f) for f in m.barras]            # a conta de antes: sem memória entre as barras
    antes = PU.malha_perfis(itens, list(m.barras))
    depois = PU.malha_modelo(m)
    assert np.array_equal(np.asarray(antes.points), np.asarray(depois.points))
    assert np.array_equal(np.asarray(antes.faces), np.asarray(depois.faces))
    assert np.array_equal(antes.cell_data["barra"], depois.cell_data["barra"])


def test_aneis_locais_uma_vez_por_secao_e_cardinal(monkeypatch):
    m = _variado()
    chamadas = []
    orig = P.aneis_locais

    def contar(s, cardinal=10):
        chamadas.append((s.get("SectionName"), cardinal))
        return orig(s, cardinal)
    monkeypatch.setattr(P, "aneis_locais", contar)
    PU.malha_modelo(m)
    distintos = {(m.barras[f]["secao"], m.barras[f]["cardinal"]) for f in m.barras}
    assert len(chamadas) == len(distintos) < len(m.barras)
    chamadas.clear()
    P.solido(m, next(iter(m.barras)))                     # sem a memória: como antes, a cada barra
    assert len(chamadas) == 1
