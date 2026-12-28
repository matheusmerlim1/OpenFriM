"""Tempo r59 (1): abrir projeto grande pela interface — o mesmo modelo, a mesma árvore, menos tempo.

- relacoes.estado._so_membros: esboço só de linhas de membro (o de todo modelo aberto) dá o mesmo estado do Sistema
  (gl 0, tudo "def", sem conflito) sem montá-lo nem fazer a assinatura;
- linhas_barras._linha_igual: barra com as pontas iguais às de uma linha com perfil já está coberta (projeto salvo)
  — o mesmo esboço final do caminho pela grade."""
from __future__ import annotations

import numpy as np
import pytest

from nucleo.esboco_modelo import linhas_barras as MB
from nucleo.esboco_modelo.adotar import adotar
from nucleo.esboco_modelo.linhas import esboco_do_modelo
from nucleo.relacoes import estado as E
from testes.cronometro import mais_rapida
from testes.modelos_grandes import andaime_grande


def _aberto(nx=4, ny=2, nz=3):
    m = andaime_grande(nx, ny, nz, n_combos=1)
    adotar(m)
    return m


def _estado_sistema(m, monkeypatch):
    with monkeypatch.context() as mp:
        mp.setattr(E, "_so_membros", lambda e: None)
        return E.estado(m)


def test_estado_so_membros_igual_ao_sistema(monkeypatch):
    m = _aberto()
    lento = _estado_sistema(m, monkeypatch)
    for f in (E.estado, E.estado_guardado):
        assert f(m) == lento
        assert list(f(m)) == list(lento)                    # as mesmas chaves, na mesma ordem


@pytest.mark.parametrize("caso", ["construcao", "relacao", "cota", "ponto", "arco", "sem_ponta"])
def test_fora_do_caso_vai_ao_sistema(caso):
    m = _aberto(2, 1, 2)
    e = esboco_do_modelo(m)
    if caso == "construcao":
        e["linhas"].append({"id": e["prox_id"], "a": np.zeros(3), "b": np.ones(3) * 900, "plano": "Modelo",
                            "perfil": "", "construcao": True, "centro": False})
    elif caso == "relacao":
        e["relacoes"].append({"tipo": "horizontal", "refs": [f"L{e['linhas'][0]['id']}"]})
    elif caso == "cota":
        e["cotas"].append({"tipo": "distancia", "refs": [f"L{e['linhas'][0]['id']}"], "valor": 10.0})
    elif caso == "ponto":
        e["pontos"].append({"id": 999, "p": np.zeros(3)})
    elif caso == "arco":
        e["arcos"].append({"id": 998})
    else:
        del e["linhas"][0]["b"]
    assert E._so_membros(e) is None


def test_estado_com_linha_solta_continua_subdefinido():
    m = _aberto(2, 1, 2)
    e = esboco_do_modelo(m)
    e["linhas"].append({"id": e["prox_id"], "a": np.array([1e5, 0, 0.0]), "b": np.array([1e5, 500, 0.0]),
                        "plano": "Modelo", "perfil": "", "construcao": False, "centro": False})
    e["prox_id"] += 1
    st = E.estado(m)
    assert st["linhas"][len(e["linhas"]) - 1] == "sub" and st["texto"].startswith("Subdefinido")


def test_estado_rapido_mais_rapido(monkeypatch):
    m = _aberto(8, 4, 4)
    mais_rapida(lambda: E.estado(m), lambda: _estado_sistema(m, monkeypatch), fator=0.3)


def _linhas(m):
    return [(ln["id"], ln["a"].tobytes(), ln["b"].tobytes(), ln["perfil"], ln["plano"], ln.get("esboco"))
            for ln in esboco_do_modelo(m)["linhas"]]


def _sem_atalho(m, monkeypatch):
    with monkeypatch.context() as mp:
        mp.setattr(MB, "_linha_igual", lambda J, A, B: np.zeros(len(J), bool))
        return MB.linhas_das_barras(m)


def _variado():
    """Projeto salvo (linha por barra) com linhas invertidas, -0.0, NaN, nulas, maiores (cobrem duas barras) e
    barras novas sem linha."""
    m = _aberto(4, 2, 3)
    e = esboco_do_modelo(m)
    ls = e["linhas"]
    ls[0]["a"], ls[0]["b"] = ls[0]["b"].copy(), ls[0]["a"].copy()          # ordem trocada
    ls[1]["a"] = np.where(ls[1]["a"] == 0, -0.0, ls[1]["a"])               # bytes diferentes, mesmo ponto
    ls[2]["b"] = ls[2]["b"] + np.array([np.nan, 0, 0])                     # não finita: não cobre
    ls[3]["b"] = ls[3]["a"].copy()                                         # nula: não cobre
    ls[4]["b"] = ls[4]["a"] + 2.0 * (ls[4]["b"] - ls[4]["a"])              # maior: cobre pela grade
    del ls[5:9]                                                            # barras sem linha
    sec = next(iter(m.secoes))
    n = max(m.juntas) + 1
    m.juntas[n] = np.array([77.0, 55.0, 33.0])
    m.barras[max(m.barras) + 1] = dict(i=n, j=1, rel_i=(), rel_j=(), cardinal=10, secao=sec, t=0)
    return m


def test_linha_igual_mesmo_esboco(monkeypatch):
    for fab in (_aberto, _variado):
        m1, m2 = fab(), fab()
        assert MB.linhas_das_barras(m1) == _sem_atalho(m2, monkeypatch)
        assert _linhas(m1) == _linhas(m2)
    m = _variado()
    J = np.array([m.juntas[b[k]] for b in m.barras.values() for k in ("i", "j")], float).reshape(-1, 2, 3)
    com = [ln for ln in esboco_do_modelo(m)["linhas"] if ln["perfil"]]
    A = np.array([ln["a"] for ln in com])
    B = np.array([ln["b"] for ln in com])
    ok = MB._linha_igual(J, A, B)
    assert ok.any() and not ok.all()
    assert all(MB._cobre(J[k, 0], J[k, 1], A, B, 1.0).any() for k in np.flatnonzero(ok))   # só barras cobertas


def test_linha_igual_mais_rapida(monkeypatch):
    m = _aberto(16, 6, 6)                         # toda barra com a sua linha: nada muda de uma chamada à outra
    antes = _linhas(m)
    mais_rapida(lambda: MB.linhas_das_barras(m), lambda: _sem_atalho(m, monkeypatch), fator=0.8)
    assert _linhas(m) == antes
