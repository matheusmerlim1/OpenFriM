"""Rodada 10 de tempo: sobrecarga alternada com todas as vigas de uma vez (nucleo.normas.sobrecarga_alternada.
_alternada) — o M3' BIT A BIT igual ao do laço barra a barra de antes (copiado abaixo), com estações iguais e
diferentes das do padrão (interpoladas), viga sem a parcela viva, sem estação, com uma estação, x invertido e nan."""
import copy

import numpy as np
import pytest

from nucleo.normas import sobrecarga_alternada as SA


def _antes(cd, viva, unit, vig, fat):
    M3 = cd.M3.copy()
    mudou = False
    for f, s in cd.pos.items():
        if f not in vig:
            continue
        k, j = int(cd.ini[s]), int(cd.fim[s])
        x = np.asarray(cd.xs[k:j], float)
        ml = np.zeros(j - k)
        for p, fp in viva:
            u = unit[p]
            su = u.pos.get(f)
            if su is None:
                continue
            ku, ju = int(u.ini[su]), int(u.fim[su])
            xu = np.asarray(u.xs[ku:ju], float)
            mu = u.M3[ku:ju]
            mesmas = len(xu) == len(x) and bool((np.abs(xu - x) <= 1e-8 + 1e-5 * np.abs(x)).all())
            ml += fp * (mu if mesmas else np.interp(x, xu, mu))
        if not ml.any() or len(x) < 2 or x[-1] <= x[0]:
            continue
        lin = ml[0] + (ml[-1] - ml[0]) * (x - x[0]) / (x[-1] - x[0])
        M3[k:j] = M3[k:j] - ml + fat * (ml - lin)
        mudou = True
    if not mudou:
        return None
    novo = copy.copy(cd)
    novo.nome, novo.M3, novo._mh = cd.nome + SA.MARCA, M3, None
    return novo


class _C:
    """O que _alternada lê de nucleo.normas.lote.Combo."""
    def __init__(self, nome, frames, ns, rng, xs_lista=False, troca=None):
        self.nome, self._mh = nome, 0
        xs, self.pos, ini = [], {}, []
        for s, (f, n) in enumerate(zip(frames, ns)):
            self.pos[f] = s
            ini.append(len(xs))
            L = 1000.0 + 37 * f
            xb = list(np.linspace(0.0, L, n)) if n else []
            if troca and f in troca:
                xb = troca[f](xb)
            xs += xb
        self.ini = np.array(ini, int)
        self.fim = np.r_[self.ini[1:], len(xs)].astype(int)
        self.xs = xs if xs_lista else np.array(xs, float)
        self.M3 = rng.normal(size=len(xs)) * 10.0 ** rng.integers(-3, 7, len(xs))
        if len(xs) > 20:
            self.M3[[3, 7]] = (0.0, -0.0)


def _caso(seed, xs_lista):
    rng = np.random.default_rng(seed)
    frames = list(range(1, 41))
    ns = [int(v) for v in rng.integers(0, 9, len(frames))]
    ns[0], ns[1], ns[2] = 0, 1, 5
    cd = _C("C1", frames, ns, rng, xs_lista,
            troca={4: lambda x: x[::-1], 6: lambda x: [v if k else np.nan for k, v in enumerate(x)]})
    u1 = _C("L1", frames[:30], ns[:30], rng)                         # vigas 31–40 sem este padrão
    ns2 = [n if f % 3 else n + 2 for f, n in zip(frames, ns)]        # estações diferentes → interpoladas
    ns2 = [max(n, 1) for n in ns2]
    u2 = _C("L2", frames, ns2, rng, xs_lista)
    u2.M3[u2.ini[9]:u2.fim[9]] = 0.0                                # parcela viva zero numa viga
    for u in (u1, u2):
        u.M3[u.ini[10]:u.fim[10]] = 0.0
    vig = set(frames) - {5, 8}
    return cd, [("L1", 1.6), ("L2", np.float64(-0.5))], {"L1": u1, "L2": u2}, vig


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("xs_lista", [False, True])
def test_igual_ao_laco(seed, xs_lista):
    cd, viva, unit, vig = _caso(seed, xs_lista)
    a, b = SA._alternada(cd, viva, unit, vig, 0.75), _antes(cd, viva, unit, vig, 0.75)
    assert (a is None) == (b is None)
    if a is not None:
        assert a.nome == b.nome and a._mh is None and a.M3.tobytes() == b.M3.tobytes()
        assert cd.M3 is not a.M3


def test_nenhuma_viga_muda():
    cd, viva, unit, vig = _caso(0, False)
    assert SA._alternada(cd, viva, unit, set(), 0.75) is None
    for u in unit.values():
        u.M3[:] = 0.0
    assert SA._alternada(cd, viva, unit, vig, 0.75) is None is _antes(cd, viva, unit, vig, 0.75)


def test_padrao_sem_estacao_na_viga_da_o_mesmo_erro():
    cd, viva, unit, vig = _caso(1, False)
    u = unit["L2"]
    u.fim[12] = u.ini[12]                                            # viga do padrão sem estação: np.interp falha
    for fn in (SA._alternada, _antes):
        with pytest.raises(ValueError):
            fn(cd, viva, unit, vig, 0.75)


def _vmax_antes(dados):
    vmax = {}
    for cd in dados:
        if not len(cd.ini):
            continue
        m2 = np.maximum.reduceat(np.abs(cd.V2), cd.ini)
        m3 = np.maximum.reduceat(np.abs(cd.V3), cd.ini)
        for f, s in cd.pos.items():
            v = vmax.setdefault(f, [0.0, "", 0.0, ""])
            if m2[s] > v[0]:
                v[0], v[1] = float(m2[s]), cd.nome
            if m3[s] > v[2]:
                v[2], v[3] = float(m3[s]), cd.nome
    return vmax


def test_maximo_do_cortante_igual_ao_laco():
    """lote.vmax_cortante (todas as barras de uma vez) = o laço barra a barra de antes, com empates (fica a 1ª
    combinação), nan, zeros, combinação vazia e malhas com barras diferentes."""
    from nucleo.normas.lote import vmax_cortante
    rng = np.random.default_rng(5)
    dados = []
    for k in range(12):
        frames = list(range(1, 30)) if k % 3 else list(range(10, 45))
        c = _C(f"C{k}", frames, [int(v) for v in rng.integers(1, 6, len(frames))], rng)
        n = len(c.M3)
        c.V2 = np.round(rng.normal(size=n), 1)                       # arredondado: empates entre combinações
        c.V3 = rng.normal(size=n)
        c.V3[::17] = np.nan
        if k == 4:
            c.V2[:] = 0.0
        dados.append(c)
    vazio = _C("vazia", [], [], rng)
    vazio.V2 = vazio.V3 = np.zeros(0)
    dados.insert(3, vazio)
    novo, ref = vmax_cortante(dados), _vmax_antes(dados)
    assert novo == ref and all(type(a) is float and type(c) is float for a, _, c, _ in novo.values())
    assert vmax_cortante([vazio]) == {} == _vmax_antes([vazio])
