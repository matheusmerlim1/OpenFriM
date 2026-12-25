"""Rodada 34 de tempo: correção da carga uniforme em barra rotulada no OpenSees (nucleo/opensees_rotula).

Na análise do andaime (40 combinações de 2ª ordem pelo OpenSees, em threads) a correção era ~45 % do Python de cada
combinação e segura o GIL: (1) era feita 2× por rodada com os mesmos dados (no script e nos esforços) — agora 1×
(opensees._rodar a passa ao tcl); (2) barras iguais (mesmo tubo, vão, carga e rótulas) refaziam a mesma
condensação — agora 1× por chave. O resultado tem de ser o mesmo, número a número. Andaime: análise 2,97 → 1,71 s e
verificação 2,36 → 1,09 s (usuário simulado), relatório igual byte a byte."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from nucleo import modelos_prontos as MP
from nucleo import opensees as O
from nucleo import opensees_rotula as R
from nucleo import solver as S
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from nucleo.sap.mastan import montar_mastan


def _antiga(mod, analise="1a"):
    """A correção de antes da r34 (cada barra conta a sua), para comparar."""
    from nucleo.opensees_cisalhamento import acoplados
    from nucleo.solver import _condensa, _fef_uniforme, _k_local, _liberados, eixos_locais
    cc = bool(acoplados(mod, analise))
    w = np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3)
    F, df, algum = np.zeros((len(mod.nos), 6)), np.zeros((len(mod.barras), 12)), False
    idx = {no.id: k for k, no in enumerate(mod.nos)}
    for e in np.flatnonzero(w[:, 1:].any(axis=1)):
        b = mod.barras[e]
        if not any(k == 0 for k in (b.lig_i.kz, b.lig_i.ky, b.lig_j.kz, b.lig_j.ky)):
            continue
        s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
        u = bool(s.ysc or s.zsc)
        if (u and cc) or u or not (np.isfinite(s.Ayy) and np.isfinite(s.Azz)):
            continue
        try:
            rel = _liberados(b)
        except NotImplementedError:
            rel = R._rotulas_sem_mola(b)
            if rel is None:
                continue
        ni, nj = mod.no(b.ni), mod.no(b.nj)
        xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
        L = float(np.linalg.norm(xj - xi))
        fe = _fef_uniforme(*w[e], L)
        _, ft = _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop), fe, rel)
        d = ft - _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L), fe, rel)[1]
        if not d.any():
            continue
        algum = True
        df[e] = d
        g = np.kron(np.eye(4), eixos_locais(xi, xj, b.beta)).T @ d
        F[idx[b.ni]] -= g[:6]
        F[idx[b.nj]] -= g[6:]
    return (F, df) if algum else None


@pytest.fixture(scope="module")
def plataforma(tmp_path_factory):
    p = tmp_path_factory.mktemp("rot")
    return Projeto.abrir(escrever_s2k(MP.gerar("plataforma"), p / "p.$2k"), p / "t")


def test_correcao_igual_a_de_antes_com_menos_contas(plataforma, monkeypatch):
    n = []
    orig = S._condensa
    for combo in list(plataforma.sap.combos)[:3]:
        mod, _ = montar_mastan(plataforma.sap, combo)
        ref = _antiga(mod)
        monkeypatch.setattr(S, "_condensa", lambda *a: (n.append(1), orig(*a))[1])
        novo = R.correcao(mod)
        monkeypatch.setattr(S, "_condensa", orig)
        assert ref is not None and novo is not None, combo
        assert np.array_equal(novo[0], ref[0]) and np.array_equal(novo[1], ref[1]), combo
        carregadas = sum(1 for e in np.flatnonzero(ref[1].any(axis=1)))
        assert len(n) < 2 * carregadas, (combo, len(n), carregadas)   # vigas iguais: a conta 1× por chave
        n.clear()


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
def test_rodada_faz_a_correcao_uma_vez_e_o_script_e_o_mesmo(plataforma, tmp_path, monkeypatch):
    combo = list(plataforma.sap.combos)[0]
    mod, _ = montar_mastan(plataforma.sap, combo)
    vezes = []
    orig = R.correcao
    monkeypatch.setattr(R, "correcao", lambda *a, **k: (vezes.append(1), orig(*a, **k))[1])
    res = O.rodar(mod, "1a", tmp_path)[-1]
    assert len(vezes) == 1
    arq = next(tmp_path.glob("*.tcl"))
    assert arq.read_text(encoding="utf-8") == O.tcl(mod, "1a", Path(arq.with_suffix(".out").name))
    a = S.resolver_1a_ordem(mod)
    assert np.abs(res.esforcos - a.esforcos).max() <= 1e-9 * np.abs(a.esforcos).max()
