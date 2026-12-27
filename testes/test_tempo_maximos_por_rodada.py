"""Rodada 45 de tempo (memória do relatório): diagnostico_envoltoria.maximos uma rodada por vez — antes as 8
grandezas de todas as rodadas ficavam na memória e eram concatenadas (~150 MB no Word do galpão de 70
combinações). O laço "o 1º que passa o maior anterior + 1e-12" continua de um pedaço para o seguinte
(_primeiro_maior com inicio/melhor_fim): mesmas posições e o mesmo resultado (repr) da conta concatenada de antes."""
import numpy as np

from nucleo import diagnostico as DG
from nucleo import diagnostico_envoltoria as DE
from nucleo.projeto import Projeto
from testes.modelos_grandes import andaime_grande, portico


def _pedacos(v, cortes):
    """_primeiro_maior pedaço a pedaço → posições no vetor inteiro."""
    out, melhor, ini = [], 0.0, 0
    for a, b in zip([0] + cortes, cortes + [len(v)]):
        fim: list = []
        out += [ini + k for k in DE._primeiro_maior(v[a:b], inicio=melhor, melhor_fim=fim)]
        melhor, ini = fim[0], b
    return out


def test_primeiro_maior_em_pedacos_igual_ao_inteiro():
    rng = np.random.default_rng(45)
    casos = [rng.random(300), np.r_[0.5, 0.5 + 5e-13, 0.5 + 2e-12, 0.5 + 1.5e-12, 0.4, 0.5 + 3.4e-12], np.zeros(6),
             -rng.random(9), np.r_[1e-13, 3e-12, np.nan, 2.0, 2.0, np.nan, 2.0 + 2e-12], np.sort(rng.random(50))]
    for v in casos:
        for _ in range(20):
            cortes = sorted(set(rng.integers(0, len(v) + 1, rng.integers(0, 5)).tolist()))
            assert _pedacos(v, cortes) == DE._primeiro_maior(v), (v, cortes)


def _concatenado(proj, rods):
    """maximos antes da r45 (as rodadas todas concatenadas por grandeza) — referência."""
    from nucleo.saida_sap import esforcos_colunas, mastan_para_sap6
    m, best = proj.sap, {}
    seq: dict = {k: [] for k in ("comp", "trac", "V", "M3", "M2", "T", "U", "Uh")}
    for rod in rods:
        mapa, res = proj.mapa(rod.combo), rod.passos[-1]
        est, c = esforcos_colunas(m, mapa, res)
        on = (est["frame"], est["x"], rod.combo)
        for k, v in (("comp", -c["P"]), ("trac", c["P"]), ("V", np.hypot(c["V2"], c["V3"])),
                     ("M3", np.abs(c["M3"])), ("M2", np.abs(c["M2"])), ("T", np.abs(c["T"]))):
            seq[k].append((v, on))
        js = sorted(m.juntas)
        d = mastan_para_sap6(res.desloc[np.array([mapa["juntas"][j] - 1 for j in js], int)].T)
        on = (js, None, rod.combo)
        q = [np.power(x, np.full_like(x, 2.0)) for x in d[:3]]
        seq["U"].append((np.sqrt(q[0] + q[1] + q[2]), on))
        seq["Uh"].append((np.hypot(d[0], d[1]), on))
    for k, partes in seq.items():
        v = np.concatenate([np.asarray(a, float) for a, _ in partes])
        ks = DE._primeiro_maior(v)
        if not ks:
            continue
        i = ks[-1]
        for a, (ids, xs, combo) in partes:
            if i < len(a):
                break
            i -= len(a)
        best[k] = ({"valor": float(a[i]), "no": ids[i], "combo": combo} if xs is None else
                   {"valor": float(a[i]), "barra": ids[i], "estacao": xs[i], "combo": combo})
    return best


def test_maximos_igual_ao_concatenado(tmp_path):
    for nome, m in (("a", andaime_grande(3, 1, 2, 5, rotulas=True)), ("p", portico(4))):
        p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, m)
        for c in p.combos:
            p.rodar(c, "1a", "interno")
        rods = DG._rodadas(p, "1a")
        ref = _concatenado(p, rods)
        novo = {o["combo"] + o["grandeza"]: {k: o[k] for k in ("valor", "combo", "barra", "no", "estacao") if k in o}
                for o in DE.maximos(p, rods)}
        assert len(novo) == len(ref) >= 6
        def norm(ds):
            return repr(sorted(repr(sorted(d.items())) for d in ds))
        assert norm(novo.values()) == norm(ref.values())
