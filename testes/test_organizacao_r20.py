"""Organização r20: a raiz da união de conjuntos (union-find) que seis módulos repetiam numa função interna está em
nucleo/uniao (lista e dicionário). Mesmos pais, passo a passo, da função de antes (copiada aqui)."""
import numpy as np

from nucleo import uniao as UF


def _antiga_lista(pai, k):
    while pai[k] != k:
        pai[k] = pai[pai[k]]
        k = pai[k]
    return k


def _antiga_dict(pai, n):
    while pai.setdefault(n, n) != n:
        pai[n] = pai[pai[n]]
        n = pai[n]
    return n


def test_uniao_igual_a_de_antes():
    r = np.random.default_rng(1)
    pares = r.integers(0, 60, (200, 2)).tolist()
    a, b = list(range(60)), list(range(60))
    da, db = {}, {}
    for i, j in pares:
        a[_antiga_lista(a, i)] = _antiga_lista(a, j)
        b[UF.raiz(b, i)] = UF.raiz(b, j)
        da[_antiga_dict(da, f"n{i}")] = _antiga_dict(da, f"n{j}")
        db[UF.raiz_dict(db, f"n{i}")] = UF.raiz_dict(db, f"n{j}")
        assert a == b and da == db


def test_modulos_usam_a_uniao():
    import inspect

    from nucleo import abracadeira_giro, ligar_feixes, ligar_tubos, trelica_reconhecer, tubos_soltos
    from nucleo.relacoes import sistema
    for mod in (abracadeira_giro, ligar_feixes, ligar_tubos, trelica_reconhecer, tubos_soltos, sistema):
        src = inspect.getsource(mod)
        assert "partial(UF.raiz" in src and "pai[pai[" not in src, mod.__name__
