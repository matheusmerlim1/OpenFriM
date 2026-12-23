"""montar_mastan, rodada 8 de tempo (23/dez): comprimentos e eixos x1 das barras em lote, barra no eixo sem offset
sem as contas de ponto cardinal (dão 0,0) e o que só depende da geometria (nós no meio, abraçadeiras que giram,
eixos, comprimentos) guardado no cache de cargas do Projeto para o 2º molde. Malha igual bit a bit (pickle)."""
import math
import pickle

import numpy as np

from nucleo import abracadeira_giro as AG
from nucleo.sap import mastan as MM
from nucleo.sap import mastan_cargas as MC
from nucleo.sap.modelo_sap import expandir
from testes.test_abracadeira_giro import _andaime_vento


def _bytes(mod, mapa) -> bytes:
    return pickle.dumps((mod, mapa), protocol=4)


def test_comprimentos_iguais_a_raiz_do_produto_escalar():
    from nucleo import modelador as M
    rng = np.random.default_rng(3)
    m = M.novo_modelo()
    pts = [rng.uniform(-1e4, 1e4, 3) for _ in range(300)] + [np.array([0.0, -0.0, 1e-300]), np.array([-0.0, 0, 0])]
    pts += [np.array([1e-160, 0.0, 0.0]), np.array([3.0, 4.0, -0.0])]
    for k, p in enumerate(pts, start=1):
        m.juntas[k] = np.asarray(p, float)
    for k in range(1, len(pts)):
        m.barras[k] = dict(i=k, j=k + 1, rel_i=(), rel_j=(), cardinal=10, secao="x", t=0)
    ref = []
    for b in m.barras.values():
        dx = m.juntas[b["j"]] - m.juntas[b["i"]]
        ref.append(math.sqrt(float(dx @ dx)))
    novo = MM.comprimentos_barras(m)                  # o que montar_mastan usa (rodada 8)
    assert np.array_equal(np.array(novo).view(np.int64), np.array(ref).view(np.int64))
    assert MM.comprimentos_barras(M.novo_modelo()) == []


def test_barra_no_eixo_igual_ao_caminho_com_offset_nulo(tmp_path):
    """Sem offset, a barra no eixo (cardinal 10) pula as contas que dão 0,0: a malha é a mesma, bit a bit, do caminho
    completo (o mesmo modelo com joint offset nulo em todas as barras)."""
    m, _ = _andaime_vento(tmp_path)
    cg = MC.cargas_da_combinacao(m, expandir(m, "D"))
    rapido = _bytes(*MM.montar_mastan(m, "D", cargas=cg))
    for b in m.barras.values():
        assert b["cardinal"] in (10, 11) and not b.get("jt_off")
        b["jt_off"] = {"sis": "Global", "i": (0.0, 0.0, 0.0), "j": (0.0, 0.0, 0.0)}
    assert _bytes(*MM.montar_mastan(m, "D", cargas=cg)) == rapido


def test_geometria_guardada_no_cache_para_o_segundo_molde(tmp_path, monkeypatch):
    m, _ = _andaime_vento(tmp_path)
    cg = MC.cargas_da_combinacao(m, expandir(m, "D"))
    sem = _bytes(*MM.montar_mastan(m, "D", cargas=cg))
    chamadas = []
    original = AG.preparar
    monkeypatch.setattr(AG, "preparar", lambda mm: chamadas.append(1) or original(mm))
    cache: dict = {}
    assert _bytes(*MM.montar_mastan(m, "D", cargas=cg, cache=cache)) == sem
    assert _bytes(*MM.montar_mastan(m, "D", cargas=cg, cache=cache)) == sem      # 2º molde: do cache
    assert chamadas == [1] and cache[("geometria", "giro")]["giram"]
    assert {k[1] for k in cache if k[0] == "geometria"} == {"nos_no_meio", "giro", "eixos", "comprimentos"}


def test_projeto_atualizar_esquece_a_geometria(tmp_path):
    m, p = _andaime_vento(tmp_path)
    p._entrada("D")
    assert ("geometria", "giro") in p._cargas
    p.atualizar()
    assert not any(isinstance(k, tuple) and k[0] == "geometria" for k in p._cargas)
