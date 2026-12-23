"""Membros estruturais da árvore (rodada 8 de tempo, 23/dez — arvore_modelo.grupos_membros): a chave de cada barra
lembrada pelos campos crus; os grupos (chaves, ordem e barras) iguais aos da conta barra a barra de antes."""
from nucleo import arvore_modelo as A
from testes.modelos_grandes import andaime_grande


def _antigo(m) -> dict:
    out: dict = {}
    for f in sorted(m.barras):
        out.setdefault(A.chave_membro(m, f), []).append(f)
    return out


def test_mesmos_grupos_que_a_conta_por_barra():
    m = andaime_grande(nx=4, ny=2, nz=3, n_combos=1)
    variantes = [{}, {"ang": 90.0}, {"ang": 90}, {"ang": -0.0}, {"ang": 0}, {"ang": None}, {"cardinal": 8},
                 {"cardinal": 10.0}, {"cardinal": 0}, {"ang": 450.0, "giro": 90.0}, {"giro": 30.0},
                 {"ang": float("nan")}, {"ang": 1e-4}, {"ang": 359.9999}, {"secao": "OUTRA"}, {"cardinal": None}]
    for k, f in enumerate(sorted(m.barras)):
        m.barras[f].update(variantes[k % len(variantes)])
    a, b = A.grupos_membros(m), _antigo(m)
    assert len(a) == len(b) and all(x == y or (x[:2] == y[:2] and x[2] != x[2] and y[2] != y[2])
                                    for x, y in zip(a, b))          # NaN: cada barra no seu grupo
    assert list(a.values()) == list(b.values())
