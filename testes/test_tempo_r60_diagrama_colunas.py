"""Tempo r60 (4): diagrama de esforço com a tabela em colunas (nucleo.diagrama.diagrama_colunas, chamado pela vista
com saida_sap.esforcos_colunas e os eixos das barras guardados por versão do modelo) — os mesmos pontos, faces,
valores e extremos (bit a bit, na mesma ordem) do diagrama() pelas linhas da tabela. Andaime de 11 410 barras:
trocar para uma combinação nova com o diagrama de M3 na tela 200 → ~82 ms."""
import numpy as np
import pytest

from nucleo import diagrama as DG
from nucleo import modelador as M
from nucleo.projeto import Projeto
from nucleo.saida_sap import esforcos_colunas
from testes import modelos_grandes as MG


def _arr(x):
    x = np.asarray(x)
    return x.dtype.str, x.shape, x.tobytes()


def _igual(a, b):
    assert all(_arr(x) == _arr(y) for x, y in zip(a[:3], b[:3]))
    assert len(a[3]) == len(b[3])
    for (p, v, f), (q, w, g) in zip(a[3], b[3]):
        assert _arr(p) == _arr(q) and (v, f) == (w, g) and type(v) is type(w)


@pytest.fixture(scope="module", params=["andaime", "misto"])
def caso(request, tmp_path_factory):
    d = tmp_path_factory.mktemp(request.param)
    m = MG.andaime_grande(3, 1, 2, 2) if request.param == "andaime" else MG.portico_misto()
    p = Projeto.abrir(str(M.escrever_s2k(m, d / "a.$2k")), d / "t")
    out = []
    for c in sorted(p.sap.combos)[:3]:
        rod = p.rodar(c, "1a", "interno")
        out.append((rod, p.esforcos_leitura(rod, -1), esforcos_colunas(p.sap, p.mapa(c), rod.passos[-1])))
    return p, out


@pytest.mark.parametrize("comp", list(DG.PLANO))
def test_igual_ao_das_linhas(caso, comp):
    p, out = caso
    for rod, linhas, (est, cols) in out:
        ref = DG.diagrama(p.sap, linhas, comp, 9000.0)
        _igual(DG.diagrama_colunas(p.sap, est["frame"], est["x"], cols[comp], comp, 9000.0), ref)
        guard = {}
        eix = lambda fs: guard.setdefault("e", DG.eixos_barras(p.sap, fs))      # noqa: E731
        _igual(DG.diagrama_colunas(p.sap, est["frame"], est["x"], cols[comp], comp, 9000.0, eixos=eix), ref)


def test_empates_fora_de_ordem_e_nao_finitos(caso):
    p, out = caso
    rod, linhas, (est, cols) = out[0]
    fr, xs, v = list(est["frame"]), list(est["x"]), np.array(cols["M3"])
    v[::7] = np.round(v[::7], 1)                           # empates de máximo/mínimo na barra
    v[3] = v[4] = v[5]
    o = np.random.default_rng(2).permutation(len(fr))     # linhas fora da ordem das barras
    fr2, xs2, v2 = [fr[i] for i in o], [xs[i] for i in o], v[o]
    lin = [{"Frame": f, "Station": x, "M3": float(z)} for f, x, z in zip(fr2, xs2, v2)]
    _igual(DG.diagrama_colunas(p.sap, fr2, xs2, v2, "M3", 500.0), DG.diagrama(p.sap, lin, "M3", 500.0))
    v2 = v2.copy()
    v2[10] = np.nan
    lin[10]["M3"] = float("nan")
    a, b = DG.diagrama_colunas(p.sap, fr2, xs2, v2, "M3", 500.0), DG.diagrama(p.sap, lin, "M3", 500.0)
    assert _arr(a[1]) == _arr(b[1]) and len(a[3]) == len(b[3])
    with pytest.raises(ValueError):
        DG.diagrama_colunas(p.sap, fr, xs, v, "XX", 1.0)
    e = DG.diagrama_colunas(p.sap, [], [], [], "M3", 1.0)
    assert len(e[0]) == 0 and e[3] == []
