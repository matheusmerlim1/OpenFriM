"""diagnostico.maximos em lote (18/dez, rodada 6 de tempo) = o laço linha a linha de antes, bit a bit."""
import numpy as np
import pytest

from nucleo import diagnostico as DG
from nucleo import diagnostico_envoltoria as DE
from nucleo.projeto import Projeto
from testes.modelos_grandes import andaime_grande, portico


def _antigo(proj, rods):
    """O laço de antes (referência)."""
    best: dict = {}

    def ver(chave, valor, **onde):
        if valor > best.get(chave, {"valor": 0.0})["valor"] + 1e-12:
            best[chave] = {"valor": float(valor), **onde}
    for rod in rods:
        for r in proj.esforcos(rod):
            on = {"barra": r["Frame"], "estacao": r["Station"], "combo": rod.combo}
            ver("comp", -r["P"], **on)
            ver("trac", r["P"], **on)
            ver("V", float(np.hypot(r["V2"], r["V3"])), **on)
            ver("M3", abs(r["M3"]), **on)
            ver("M2", abs(r["M2"]), **on)
            ver("T", abs(r["T"]), **on)
        for d in proj.deslocamentos_juntas(rod):
            ver("U", float(np.sqrt(d["U1"] ** 2 + d["U2"] ** 2 + d["U3"] ** 2)), no=d["Joint"], combo=rod.combo)
            ver("Uh", float(np.hypot(d["U1"], d["U2"])), no=d["Joint"], combo=rod.combo)
    return best


def test_primeiro_maior_igual_ao_laco():
    rng = np.random.default_rng(5)
    for v in (rng.random(500), np.r_[0.5, 0.5 + 5e-13, 0.5 + 2e-12, 0.5 + 1.5e-12, 0.4], np.zeros(5), -rng.random(9),
              np.r_[1e-13, 3e-12, np.nan, 2.0, 2.0]):
        ks, melhor = [], 0.0
        for k, x in enumerate(v.tolist()):
            if x > melhor + 1e-12:
                melhor = x
                ks.append(k)
        assert DE._primeiro_maior(v) == ks


@pytest.mark.parametrize("modelo", ["andaime", "portico"])
def test_maximos_igual_ao_laco(modelo, tmp_path):
    m = andaime_grande(3, 1, 2, 4, rotulas=True) if modelo == "andaime" else portico(3)
    p = Projeto(tmp_path / "a.$2k", tmp_path / "t", m)
    for c in p.combos:
        p.rodar(c, "1a", "interno")
    rods = DG._rodadas(p, "1a")
    ref = _antigo(p, rods)
    ordem = [k for k in ("comp", "trac", "V", "M3", "M2", "T", "U", "Uh") if k in ref]
    novo = DG.maximos(p, rods)
    assert len(novo) == len(ordem) >= 6
    for k, o in zip(ordem, novo):
        for x, v in ref[k].items():
            assert o[x] == v and type(o[x]) is type(v), (k, x)
