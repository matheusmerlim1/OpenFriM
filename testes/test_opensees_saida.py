"""Saída binária do OpenSees na 1ª/2ª ordem (18/dez, rodada 6 de tempo — nucleo/opensees_saida): resultados IGUAIS,
bit a bit, aos do texto antigo (procedimento Tcl "gravar" com puts e leitura linha a linha)."""
import numpy as np
import pytest

from nucleo import opensees as O, opensees_saida as OS
from nucleo.sap.mastan import montar_mastan
from testes.modelos_grandes import andaime_grande, portico

sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")


def test_vinte_casas_igual_ao_texto():
    """como_texto = float("%.20f" % v) (o que o texto do OpenSees dava), inclusive -0.0, empates e subnormais."""
    rng = np.random.default_rng(7)
    x = rng.standard_normal(60000) * 10.0 ** rng.uniform(-26, 1, 60000)
    x = np.concatenate([x, np.round(x, 21), (np.arange(-300, 300) + 0.5) * 1e-20, (np.arange(-300, 300) + 0.5) * 2.0 ** -60,
                        [0.0, -0.0, 5e-21, -5e-21, 9.0e-5, 9.1e-5, 1e-4, -1e-4, 1e-300, -1e-300, 5e-324, -5e-324]])
    ref = np.array([float("%.20f" % v) if abs(v) < 1e-4 else v for v in x.tolist()])
    assert np.array_equal(OS.como_texto(x).view(np.int64), ref.view(np.int64))


def _iguais(a, b):
    assert len(a) == len(b)
    for ra, rb in zip(a, b):
        assert ra.fator_carga == rb.fator_carga
        for k in ("desloc", "reacoes", "esforcos"):
            x, y = getattr(ra, k), getattr(rb, k)
            assert x.shape == y.shape and np.array_equal(x.view(np.int64), y.view(np.int64)), k


@sem_opensees
@pytest.mark.parametrize("analise", ["1a", "2a"])
@pytest.mark.parametrize("modelo", ["andaime", "portico"])
def test_binario_igual_ao_texto(modelo, analise, tmp_path, monkeypatch):
    m = andaime_grande(3, 1, 2, n_combos=1, rotulas=True) if modelo == "andaime" else portico(1)
    mod, _ = montar_mastan(m, next(iter(m.combos)))
    b = O.rodar(mod, analise, tmp_path / "b")
    assert not list((tmp_path / "b").glob("*.out"))                   # 1ª/2ª ordem: só os binários
    monkeypatch.setattr(OS, "ANALISES", ())                            # o caminho antigo (texto)
    t = O.rodar(mod, analise, tmp_path / "t")
    _iguais(b, t)


def test_eixos_z_em_lote_igual_ao_eixos_locais():
    """opensees.eixos_z (script Tcl em lote) = solver.eixos_locais(...)[2], bit a bit: barras quaisquer, verticais
    (subindo e descendo), horizontais em X/Z, com e sem β."""
    from nucleo.solver import eixos_locais
    rng = np.random.default_rng(3)
    xi = rng.uniform(-5e3, 5e3, (400, 3))
    xj = xi + rng.uniform(-3e3, 3e3, (400, 3))
    xj[:40, [0, 2]] = xi[:40, [0, 2]]                                  # verticais
    xj[40:60, [1, 2]] = xi[40:60, [1, 2]]                              # em X
    xj[60:80, [0, 1]] = xi[60:80, [0, 1]]                              # em Z
    beta = np.where(rng.random(400) < 0.4, rng.uniform(-np.pi, np.pi, 400), 0.0)
    beta[:5] = np.pi / 2
    z = O.eixos_z(xi, xj, beta)
    ref = np.array([eixos_locais(a, b, t)[2] for a, b, t in zip(xi, xj, beta)])
    assert np.array_equal(z.view(np.int64), ref.view(np.int64))
