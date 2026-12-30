"""Casca-5 (3): pórtico em U com mãos-francesas na análise INTELIGENTE — geometria real das ligações
(nucleo/casca_ligacoes). Antes: no canto a viga e o pilar chegavam os dois ao eixo do nó presos por corpo rígido, as
cascas se sobrepunham (a viga atravessava o pilar, o tubo da mão-francesa atravessava a mesa da viga). Agora o pilar
passa (estendido até a mesa de cima da viga), a viga para na face da mesa do pilar e o tubo é recortado na mesa,
soldados pelas translações nos elementos da parede; corpo rígido só nas transições barra → casca e nas bases.

Medido (29/dez, DEAD): deslocamento lateral do topo 4,508 mm (Cascas com a mesma ligação 4,533; Cascas de antes,
corpo rígido no nó, 4,568); σ von Mises no canto esquerdo 42,8 MPa (Cascas 42,7) — M/S da viga na ponta 71 MPa."""
import numpy as np
import pytest

from nucleo import casca_config as CC
from testes.portico_u_casca5 import portico_u
from testes.test_casca_esforcos_norma import _proj

W = {"d": 157.0, "b": 153.0, "tf": 9.27}


@pytest.fixture(scope="module")
def rodada(tmp_path_factory):
    m, n, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    pj = _proj(m, tmp_path_factory.mktemp("u"), "u")
    rod = pj.rodar("DEAD", "1a", "interno")
    return m, n, fs, pj, rod


def _centros(mc, fs_orig, m):
    """Centro de cada elemento de casca das barras originais dadas (todos os pedaços)."""
    subs = {s for f in fs_orig for s, *_ in mc.casca_partes.get(f, ())}
    out = []
    for k, a in mc.areas.items():
        if a.get("perfil") and int(a["perfil"].split(":")[0]) in subs:
            out.append(np.mean([mc.juntas[j] for j in a["nos"]], axis=0))
    return np.array(out)


def test_nenhuma_casca_dentro_de_outra(rodada):
    m, n, fs, pj, _ = rodada
    mc = pj.__dict__["_sap_casca"]
    face = W["d"] / 2 - W["tf"] / 2                                   # plano médio da mesa do pilar
    vigas = _centros(mc, [fs[2], fs[5], fs[6]], m)
    assert len(vigas) and vigas[:, 0].min() >= face - 1.0 and vigas[:, 0].max() <= 6000 - face + 1.0
    tubos = _centros(mc, [fs[8], fs[9]], m)
    dentro_viga = (np.abs(tubos[:, 2] - 4000) < face - 1.0) & (np.abs(tubos[:, 1]) < W["b"] / 2)
    dentro_pilar = ((np.abs(tubos[:, 0]) < face - 1.0) | (np.abs(tubos[:, 0] - 6000) < face - 1.0)) & \
        (np.abs(tubos[:, 1]) < W["b"] / 2)
    assert not dentro_viga.any() and not dentro_pilar.any()
    pilares = _centros(mc, [fs[4], fs[3]], m)                         # o pilar passa: vai até a mesa de cima
    assert pilares[:, 2].max() > 4000 + face / 2 - 1.0               # último elemento: 4000 → 4073,9


def test_ponta_aparada_soldada_sem_corpo_rigido(rodada):
    m, n, fs, pj, _ = rodada
    mc = pj.__dict__["_sap_casca"]
    assert len(mc.casca_amarras) >= 4 * 10                           # 2 cantos + 4 mãos-francesas
    presos = {j for a in mc.areas.values() if a["secao"] == "CORPO_CASCA" for j in a["nos"]}
    amarrados = {j for j, _ in mc.casca_amarras}
    assert not presos & amarrados
    for _, pesos in mc.casca_amarras:
        assert sum(w for _, w in pesos) == pytest.approx(1.0)


def test_tensao_no_canto_coerente(rodada):
    m, n, fs, pj, rod = rodada
    c = pj.cascas("DEAD", rod)
    X = np.asarray(pj.geometria("DEAD")["pontos"], float)
    C, vm = X[c["quads"]].mean(axis=1), np.asarray(c["vm"])
    canto = np.linalg.norm(C - [0, 0, 4000], axis=1) < 300
    sigma_barra = 15.7e6 / 220000                                     # M3 da viga na ponta / S33 (barras)
    assert 0.3 * sigma_barra < vm[canto].max() < 2.0 * sigma_barra
    assert vm.max() < 250                                             # antes: 210–300 MPa com a ponta solta


def test_ligacoes_no_relatorio(tmp_path):
    """Quadro "Ligações (cascas)": a pior von Mises de cada ligação (cantos, mãos-francesas, bases), com fy e razão;
    em Barras o resumo não ganha nada."""
    from nucleo.relatorio_analise import resumo_rodada
    m, n, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    pj = _proj(m, tmp_path, "i")
    rod = pj.rodar("DEAD", "1a", "interno")
    r = resumo_rodada(pj, rod)
    lig = r["ligacoes"]
    assert {x["junta"] for x in lig} == set(n.values())
    assert all(x["fy"] == pytest.approx(250, rel=0.01) and 0 < x["vm"] < 250 and x["n"] > 0 for x in lig)
    assert lig[0]["vm"] == max(x["vm"] for x in lig)
    m2, _, _ = portico_u()
    pb = _proj(m2, tmp_path, "b")
    assert "ligacoes" not in resumo_rodada(pb, pb.rodar("DEAD", "1a", "interno"))
