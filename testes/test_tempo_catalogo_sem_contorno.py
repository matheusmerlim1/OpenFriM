"""Rodada 47 de tempo — o catálogo inteiro do SOLIDWORKS sem o contorno de cada perfil: ~1,2 milhão de pontos como
listas do Python (catálogo de 9 320 perfis: 225 → 31 MB de memória privada na leitura em 2º plano, 0,37 → 0,26 s).
Quem desenha o perfil (secoes.entrada → perfil_3d) recebe a entrada completa, lida pelo índice — o mesmo valor de
antes; com o índice que não se grava (pasta só de leitura), as posições ficam na memória da sessão."""
import json
import os

import numpy as np
import pytest

from nucleo import json_pedacos as JP
from nucleo import modelador as M
from nucleo import perfis_sw as P
from nucleo import perfis_sw_indice as PI
from nucleo.edicao import secoes as SE


@pytest.fixture
def cat_sw(tmp_path, monkeypatch):
    cat = {f"Q{k}_ã": {"familia": "sw — ç", "d": 100.0 + k, "bf": 50.0 + k, "forma": "I",
                        "contorno": [[[0.0, 0.0], [50.0 + k, 0.0], [50.0 + k, 100.0 + k / 7], [0.0, 100.0]]]}
           for k in range(30)}
    arq = tmp_path / "perfis_solidworks.json"
    arq.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(P, "ARQ_CATALOGO", arq)
    for f in (P.carregar.cache_clear, M.catalogo.cache_clear, PI._CACHE.clear):
        f()
    yield cat
    for f in (P.carregar.cache_clear, M.catalogo.cache_clear, PI._CACHE.clear):
        f()


def test_catalogo_inteiro_sem_contorno_e_entrada_completa(cat_sw):
    cheio = M.catalogo()
    for nome, e in cat_sw.items():
        assert "contorno" not in cheio[nome]
        assert cheio[nome] == {k: v for k, v in e.items() if k != "contorno"}
        assert SE.entrada(nome) == e == P.completo(nome)           # com o contorno, igual ao arquivo
    assert P.completo("nao_existe") is None and P.completo(None) is None


def test_desenho_do_perfil_igual(cat_sw):
    """Forma real do perfil (perfil_3d) com o catálogo inteiro lido: o contorno do arquivo."""
    from nucleo import perfil_3d as P3
    M.catalogo()
    r = P3._contorno_catalogo({"Perfil": "Q3_ã", "t3": 103.0, "t2": 53.0})
    assert len(r) == 1 and np.array_equal(r[0], np.asarray(cat_sw["Q3_ã"]["contorno"][0], float))


def test_indice_que_nao_se_grava_fica_na_memoria(cat_sw, monkeypatch):
    def falha(*a, **k):
        raise PermissionError("só leitura")
    monkeypatch.setattr(os, "replace", falha)
    P.carregar()
    assert not PI.arquivo_indice(P.ARQ_CATALOGO).exists()
    assert all(P.completo(n) == e for n, e in cat_sw.items())


def test_json_pedacos_ajustar_entrada_a_entrada():
    txt = json.dumps({"a": {"x": 1, "c": [1, 2]}, "b": {"x": 2, "c": [3]}, "z": 3})
    vistos = []

    def ajustar(k, v):
        vistos.append(k)
        return {"so_x": v["x"]} if isinstance(v, dict) else v
    out, pos = JP.loads_posicoes(txt, ajustar)
    assert out == {"a": {"so_x": 1}, "b": {"so_x": 2}, "z": 3} and vistos == ["a", "b", "z"] and pos
    lista, pos2 = JP.loads_posicoes("[1, 2]", ajustar)                # não é objeto: o json.loads, sem ajustar
    assert lista == [1, 2] and pos2 is None
