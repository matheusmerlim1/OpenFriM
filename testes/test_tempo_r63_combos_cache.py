"""Tempo r63 (1): Projeto.combos guardada (nucleo.combos_cache) — refeita só quando combinações, casos ou padrões
mudam; a lista é sempre igual à de combos_analisaveis e sai nova a cada chamada."""
from nucleo import conversor_sap as CS
from nucleo.combos_cache import combos
from nucleo.sap.modelo_sap import combos_analisaveis
from testes.modelos_galpao import galpao


class _P:
    def __init__(self, m):
        self.sap = m


def _antes(m):
    return combos_analisaveis(m) or list(m.padroes)


def test_igual_e_guardada(monkeypatch):
    m = galpao(2, 3, n_combos=20, n_strength=2)
    nomes = list(m.combos)
    m.combos["ENV"] = {"tipo": "Linear Add", "aco": None, "casos": [(nomes[0], 1.0), (nomes[1], 0.5)]}
    m.combos["ABS"] = {"tipo": "Envelope", "aco": None, "casos": [(nomes[0], 1.0)]}
    p = _P(m)
    chamadas = []
    orig = CS.combos_analisaveis
    monkeypatch.setattr(CS, "combos_analisaveis", lambda mm: (chamadas.append(1), orig(mm))[1])
    a = combos(p)
    assert a == _antes(m) and "ABS" not in a and "ENV" in a
    a.append("X")                                          # quem recebe pode mexer: o guardado não muda
    assert combos(p) == _antes(m) and len(chamadas) == 1
    m.combos["ENV"]["casos"].append(("NAO_EXISTE", 1.0))   # alteração no lugar → refaz
    assert combos(p) == _antes(m) and "ENV" not in combos(p) and len(chamadas) == 2
    m.padroes["NAO_EXISTE"] = m.padroes[next(iter(m.padroes))]
    assert "ENV" in combos(p) and len(chamadas) == 3
    m.combos["ABS"]["tipo"] = "Linear Add"
    assert "ABS" in combos(p) and combos(p) == _antes(m)
    caso = next(iter(m.casos), None)
    if caso is not None:
        m.casos[caso]["tipo"] = "Modal"
        assert combos(p) == _antes(m)
    p.sap = galpao(2, 3, n_combos=5, n_strength=1)        # outro modelo → refaz
    assert combos(p) == _antes(p.sap)


def test_pares_em_lista_seguem_a_alteracao():
    m = galpao(2, 2, n_combos=4, n_strength=1)
    nomes = list(m.combos)
    m.combos["L"] = {"tipo": "Linear Add", "casos": [[nomes[0], 1.0]]}
    p = _P(m)
    assert "L" in combos(p)
    m.combos["L"]["casos"][0][0] = "NAO_EXISTE"            # par em lista alterado no lugar
    assert "L" not in combos(p) and combos(p) == _antes(m)


def test_sem_combinacoes_usa_padroes():
    m = galpao(2, 2, n_combos=4, n_strength=1)
    m.combos.clear()
    p = _P(m)
    assert combos(p) == list(m.padroes)
    assert combos(p) is not combos(p)
