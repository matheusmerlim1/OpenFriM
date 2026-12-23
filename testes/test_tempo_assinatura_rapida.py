"""Rodada 10 de tempo: assinatura da malha pela chave rápida (nucleo.sap.mastan_cargas.assinatura_rapida) — a mesma
das listas por barra, e a malha leve de uma combinação com chave nova sai bit a bit igual à de antes (listas por
barra + assinatura completa)."""
import pytest

from nucleo.sap import mastan_cargas as MC
from nucleo.sap.modelo_sap import expandir
from testes import modelos_grandes as MG

MODELOS = {"solto": lambda: MG.andaime_solto(3, 1, 2, 6), "cabos": lambda: MG.andaime_grande(3, 1, 2, 6, cabos=True),
           "rotulas": lambda: MG.andaime_grande(3, 1, 2, 4, rotulas=True), "portico": lambda: MG.portico(5),
           "misto": MG.portico_misto,
           "subconjuntos": lambda: _com_subconjuntos(MG.andaime_grande(3, 1, 2, 3, cabos=True))}


def _combos(m):
    return list(m.combos) or list(m.padroes)


def _com_subconjuntos(m):
    """Combinações com padrões diferentes em barra e os mesmos cortes (peso próprio de 0 a L em todas as barras):
    chaves rápidas novas que caem num molde já montado."""
    for k, p in enumerate(["VX", "VY", "VXN", "VYN"]):
        m.combos[f"S{k}"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 1.0 + k / 10), (p, 1.3)]}
    return m


@pytest.mark.parametrize("nome", MODELOS)
def test_igual_a_assinatura_das_listas(nome):
    m = MODELOS[nome]()
    cache = {}
    for c in _combos(m) + list(m.padroes):
        casos = expandir(m, c)
        r = MC.assinatura_rapida(m, casos, cache)
        if r is None:                            # áreas: fica a conta de antes
            assert getattr(m, "areas", None) or MC.chave_rapida(m, casos, cache) is None
            continue
        assert r == MC.assinatura(MC.cargas_da_combinacao(m, casos, cache))


def test_sem_cache_ou_com_areas():
    m = MG.portico(2)
    assert MC.assinatura_rapida(m, expandir(m, _combos(m)[0]), None) is None
    m.areas = {1: {}}
    assert MC.assinatura_rapida(m, expandir(m, _combos(m)[0]), {}) is None


def _leve(ml):
    return tuple(getattr(ml, k).tobytes() for k in ("F", "pres", "w", "dw", "temp"))


@pytest.mark.parametrize("nome", ["solto", "cabos", "rotulas", "portico", "subconjuntos"])
def test_malha_leve_igual_a_de_antes(nome, monkeypatch):
    m = MODELOS[nome]()
    combos = _combos(m) + list(m.padroes)
    novo, mold_n, cache_n = [], [], {}
    for c in combos:
        ml, mapa = MC.malha(m, c, mold_n, leve=True, cache=cache_n)
        novo.append((_leve(ml), repr(sorted(mapa.items(), key=str))))
    monkeypatch.setattr(MC, "assinatura_rapida", lambda *a: None)      # o caminho de antes
    antes, mold_a, cache_a = [], [], {}
    for c in combos:
        ml, mapa = MC.malha(m, c, mold_a, leve=True, cache=cache_a)
        antes.append((_leve(ml), repr(sorted(mapa.items(), key=str))))
    assert novo == antes
    assert len(mold_n) == len(mold_a)


def test_menos_listas_por_barra(monkeypatch):
    """Combinações com chave nova e assinatura de um molde já montado não montam as listas por barra."""
    m = MODELOS["subconjuntos"]()
    completas = []
    orig = MC.cargas_da_combinacao

    def conta(mm, casos, cache=None, barras=True):
        completas.append(barras)
        return orig(mm, casos, cache, barras)
    monkeypatch.setattr(MC, "cargas_da_combinacao", conta)
    moldes, cache = [], {}
    for c in _combos(m):
        MC.malha(m, c, moldes, leve=True, cache=cache)
    assert sum(completas) == len(moldes) == 1     # só a combinação que montou o molde (antes: 1 + 4 subconjuntos)
