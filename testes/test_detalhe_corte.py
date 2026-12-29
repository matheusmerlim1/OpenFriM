"""Vista em corte simples (nucleo/detalhe/corte): direção pelas setas, só o que está além do plano (barra que cruza é
cortada nele), linha de corte com setas e letras na mãe, lugar livre, edições — núcleo (interface:
test_detalhe_corte_ui)."""
import numpy as np
import pytest

from nucleo.detalhe import corte as CT, estado as E, folha as FO, formatos as F, primitivas as PR, projecao as P
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")


def test_direcoes():
    assert CT.direcoes("superior", (0, 1000), (7000, 1000))[0] == "frontal"     # setas para +Y: olha de frente
    assert CT.direcoes("superior", (7000, 1000), (0, 1000))[0] == "posterior"
    assert CT.direcoes("frontal", (3500, 0), (3500, 3000))[0] == "lateral_dir"   # vertical: olha para −X
    assert CT.direcoes("frontal", (0, 0), (3000, 3000)) is None                  # diagonal: não dá vista padrão
    assert CT.direcoes("iso", (0, 0), (1, 0)) is None


def test_recortar_no_plano():
    m = portico()
    g = P.geo3d(m)
    r = CT.recortar(g, np.array([0.0, 1000.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    assert len(r.barras) < len(g.barras)
    assert np.all(r.xi[:, 1] >= 1000.0 - 1e-6) and np.all(r.xj[:, 1] >= 1000.0 - 1e-6)
    cortadas = [f for k, f in enumerate(r.barras) if min(r.xi[k, 1], r.xj[k, 1]) == pytest.approx(1000.0)]
    assert cortadas                                                    # as vigas em Y cortadas no plano


def test_vista_em_corte_na_folha():
    m = portico()
    est = E.novo()
    est["chamadas"].append({"id": 7, "folha": "f2", "tipo": "corte", "vista": "superior", "a": [-500.0, 1000.0],
                            "b": [7500.0, 1000.0], "numero": "A"})
    d = FO.gerar(m, est, pref={})
    fo = d.folhas[1]
    sv = next(v for v in fo.vistas if v.id == "s:7")
    assert sv.titulo == "CORTE A-A" and sv.nome == "frontal"
    assert len(sv.geo.barras) < len(P.vistas(m)["frontal"].barras)               # só o que está além do plano
    hw, hh = sv.meia
    cx = F.Ret(sv.centro[0] - hw, sv.centro[1] - hh, 2 * hw, 2 * hh)
    assert F.moldura(fo.formato).contem(cx) and not cx.cruza(F.carimbo(fo.formato))
    gs = PR.grupos(d, 1)
    linha = next(g for g in gs if g.id == "chamada:7")
    assert [p[4] for p in linha.prims if p[0] == "t"] == ["A", "A"]
    assert sum(1 for p in linha.prims if p[0] == "p") == 2                       # as 2 setas
    est["vistas"]["s:7"] = {"pos": [300.0, 150.0], "titulo": "CORTE X"}
    sv = next(v for v in FO.gerar(m, est, pref={}).folhas[1].vistas if v.id == "s:7")
    assert sv.centro == (300.0, 150.0) and sv.titulo == "CORTE X"
