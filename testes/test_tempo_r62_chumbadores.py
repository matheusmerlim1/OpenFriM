"""Tempo r62 (5): chumbadores no ressalto — lateral, borda ao corte e pryout (só dependem do chumbador e das
posições, não das forças) feitos uma vez por chumbador em vez de a cada combinação; e os resultados guardados das 4
últimas listas de rodadas (tela e memória pedem em ordens diferentes: cada troca refazia tudo, 1,5 s no galpão de 24
apoios × 87 combinações). As mesmas resistências e razões."""
import math
import random

import numpy as np

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_geom as G

RES = {"ligacao": "ressalto", "n": 4, "raio": 100 * math.sqrt(2), "tipo": "pre", "d": "5/8", "material": "F1554-36",
       "hef": 200, "fc": 25, "bx": 300, "by": 300, "hp": 300, "laje": 150}


def _antiga(ch, f, out, da, abrg, pre, kc=False):      # r63: kc = chave já feita (não usada aqui)
    P = f["P"]
    out["lateral"] = None
    if pre and abrg > 0:
        vet = A.lateral_ressalto(ch, P, abrg)
        if np.isfinite(vet).any():
            out["lateral"], out["lateral_vet"] = float(vet.min()), vet
    filas = G.linhas_corte(ch, P)
    out["borda"] = 0.70 * min(A._vcb_fila(ch, x, da) for x in filas) if filas else None
    kcp = 1.0 if float(ch["hef"]) < 65.0 else 2.0
    out["pryout"] = 0.70 * kcp * A.cone(ch, P)
    return out


def _iguais(a, b):
    assert list(a) == list(b)
    for k in a:
        assert np.array_equal(a[k], b[k]) if isinstance(a[k], np.ndarray) else repr(a[k]) == repr(b[k]), k


def test_ressalto_igual_e_feito_uma_vez(monkeypatch):
    rnd = random.Random(62)
    for var in ({}, {"n": 6, "raio": 110.0}, {"tipo": "pos", "np": 30}, {"n": 3, "ex": 20.0, "bx": 400}):
        ch = CH.normalizar({**RES, **var})
        A._FIXOS.clear()
        for _ in range(6):
            R = [rnd.uniform(-5e4, 5e4) for _ in range(3)] + [rnd.uniform(-2e7, 2e7) for _ in range(3)]
            f = A.forcas(ch, R)
            novo = A.resistencias(ch, f)
            monkeypatch.setattr(A, "_ressalto", _antiga)
            velho = A.resistencias(ch, f)
            monkeypatch.undo()
            _iguais(novo, velho)
            assert repr(A.razoes(ch, f)) == repr(A.razoes(ch, f))
        assert len(A._FIXOS) == 1
    n = []
    orig = G.linhas_corte
    monkeypatch.setattr(G, "linhas_corte", lambda *a: (n.append(1), orig(*a))[1])
    ch = CH.normalizar({**RES, "n": 8})
    for k in range(10):
        A.resistencias(ch, A.forcas(ch, [k * 1e3, 0, -1e4, 0, 0, 0]))
    assert len(n) == 1
    v = A.resistencias(ch, A.forcas(ch, [0, 0, -1e4, 0, 0, 0])).get("lateral_vet")
    if v is not None:                                    # quem recebe pode mexer: o guardado não muda
        v[:] = -1
        assert (A.resistencias(ch, A.forcas(ch, [0, 0, -1e4, 0, 0, 0]))["lateral_vet"] > 0).all()


def test_chave_sem_valor_simples_nao_guarda():
    ch = CH.normalizar(RES)
    assert A._chave_fixos(ch, np.zeros((2, 2)), 15.9, 100.0, True) is not None
    assert A._chave_fixos({**ch, "x": {"a": 1.0}}, np.zeros((2, 2)), 15.9, 100.0, True) is None
    assert A._chave_fixos({**ch, "x": [np.zeros(2)]}, np.zeros((2, 2)), 15.9, 100.0, True) is None
    # r63: lista de escalares (pontos do grupo de ressalto) entra na chave, exata
    assert A._chave_fixos({**ch, "x": [1.0]}, np.zeros((2, 2)), 15.9, 100.0, True) is not None
    assert A._chave_fixos({**ch, "x": [[0.0]]}, np.zeros((2, 2)), 1, 1, True) != \
        A._chave_fixos({**ch, "x": [[-0.0]]}, np.zeros((2, 2)), 1, 1, True)
    assert A._chave_fixos({**ch, "hef": 200}, np.zeros((2, 2)), 1, 1, True) != \
        A._chave_fixos({**ch, "hef": 200.0}, np.zeros((2, 2)), 1, 1, True)


def test_resultados_guarda_as_ultimas_listas(tmp_path, monkeypatch):
    from testes.test_chumbadores_memoria_grupo import modelo
    p = modelo(tmp_path)
    r1, r2 = p.rodar("C1", "1a", "interno"), p.rodar("C2", "1a", "interno")
    CH._CACHE.clear()
    a, b = CH.resultados(p, [r1, r2]), CH.resultados(p, [r2, r1])     # tela e memória: ordens diferentes
    n = []
    orig = CH.verificar
    monkeypatch.setattr(CH, "verificar", lambda *x: (n.append(1), orig(*x))[1])
    assert CH.resultados(p, [r1, r2]) is a and CH.resultados(p, [r2, r1]) is b and not n
    r3 = p.rodar("C1", "2a", "interno")
    for rods in ([r1], [r2], [r3]):                                      # só as 4 últimas
        CH.resultados(p, rods)
    assert len(CH._CACHE) == 4 and CH.resultados(p, [r2, r1]) is b
    assert CH.resultados(p, [r1, r2]) is not a and n                    # a mais antiga saiu
