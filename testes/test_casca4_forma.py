"""Casca-4 (10): forma do elemento das áreas em CASCAS — Quadriláteros / Triângulos / Misto (nucleo/casca_forma).

- Triângulos na placa apoiada 1 000 × 2 000 × 10 (8 × 16 áreas Shell-Thin): cada quadrado vira 2 triângulos pela
  diagonal mais curta (a mesma da "tri_s" da bateria_sap_casca4) → flecha e reação iguais às do SAP2000 com a placa
  desenhada em triângulos; em Quadriláteros, iguais às do SAP2000 com quadriláteros (casca4_sap.json);
- contorno com furo (Delaunay): Triângulos = só triângulos de lado ≈ tamanho; Misto = quadriláteros convexos + os
  triângulos que sobram (como o SOLIDWORKS), mesma área coberta;
- a forma fica no modelo (.$2k), por área ou geral; em BARRAS não muda nada."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_forma as CF

SAP = json.loads(Path(__file__).with_name("casca4_sap.json").read_text(encoding="utf-8"))


def _area(XY, el) -> float:
    s = 0.0
    for e in el:
        P = XY[list(dict.fromkeys(int(i) for i in e))]
        s += 0.5 * abs(sum(P[k][0] * P[k - 1][1] - P[k - 1][0] * P[k][1] for k in range(len(P))))
    return s


def _placa(tmp_path, forma, modo="cascas"):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_casca4 as B
    m, no, _, _ = B.placa("placa_s_thin")
    CC.definir_modelo(m, modo)
    CC.definir_geral(m, form="fina")
    CF.definir_geral(m, forma)
    s2k = escrever_s2k(m, tmp_path / f"p_{forma}.$2k")
    pj = Projeto.abrir(s2k, tmp_path / f"t_{forma}")
    return pj, no


def _flecha(pj, no):
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    r = pj.rodar("DEAD", "1a", "interno")
    mp = pj.mapa("DEAD")
    U = {int(x["Joint"]): float(x["U3"]) for x in tabela_deslocamentos(pj.sap, mp, r.final, "DEAD")}
    R = [abs(float(x["F3"])) * 1e3 for x in tabela_reacoes(pj.sap, mp, r.final, "DEAD")]
    return U[no], max(R), pj.cascas("DEAD", r)


@pytest.mark.parametrize("forma, caso", [("tri", "tri_s"), ("quad", "placa_s_thin")])
def test_placa_igual_ao_sap_na_forma(tmp_path, forma, caso):
    pj, no = _placa(tmp_path, forma)
    assert CF.forma_geral(pj.sap) == forma                        # gravada no .$2k e relida
    u, rmax, cs = _flecha(pj, no)
    nq, nt = CF.contagem(cs["quads"])
    assert (nq, nt) == ((0, 256) if forma == "tri" else (128, 0))
    sap = SAP[caso]["SAP"]
    assert u == pytest.approx(sap["U"][2], rel=1e-4)
    assert rmax == pytest.approx(sap["Rmax"], rel=1e-3)


def test_em_barras_a_forma_nao_muda_nada(tmp_path):
    pj, no = _placa(tmp_path, "tri", modo="barras")
    assert CF.forma_area(pj.sap, next(iter(pj.sap.areas))) == "quad"


ANEL = np.array([[0, 0], [1000, 0], [1000, 600], [0, 600]], float)
FURO = np.array([[300, 200], [500, 200], [500, 400], [300, 400]], float)


@pytest.mark.parametrize("forma", ["quad", "tri", "misto"])
def test_contorno_com_furo_cobre_a_mesma_area(forma):
    from nucleo.malha_poligono import malha_2d
    XY, el, borda = malha_2d(ANEL, [FURO], tamanho=100.0, forma=forma)
    assert _area(XY, el) == pytest.approx(600000 - 40000, rel=1e-9)
    nq, nt = CF.contagem(el)
    if forma == "quad":
        assert nt == 0
    elif forma == "tri":
        assert nq == 0 and nt > 0
        lados = [np.linalg.norm(XY[e[k]] - XY[e[(k + 1) % 3]]) for e in el for k in range(3)]
        assert 80.0 < np.mean(lados) < 130.0                       # lado ≈ tamanho (no quad o triângulo é 1,6×)
    else:
        assert nq > nt > 0 or (nq > 0 and nt > 0)                  # quadriláteros + triângulos na transição
        for e in el:
            if not CF.e_triangulo(e):
                assert CF._quad_bom(XY, e) > 0                     # convexo, ângulos 45°–135°
    assert set(borda) <= set(int(i) for e in el for i in e)


def test_dividir_pela_diagonal_mais_curta():
    P = np.array([[0, 0, 0], [100, 0, 0], [130, 50, 0], [10, 50, 0]], float)   # diagonal 0–2 > 1–3
    el = CF.dividir(P, [(0, 1, 2, 3)])
    assert el == [(0, 1, 3, 3), (1, 2, 3, 3)]
    assert CF.dividir(P, [(0, 1, 2, 2)]) == [(0, 1, 2, 2)]         # triângulo fica


def test_por_area_vence_a_geral_e_valida():
    from testes import bateria_sap_casca4 as B
    m = B.placa("placa_s_thin")[0]
    CC.definir_modelo(m, "cascas")
    k1, k2 = sorted(m.areas)[:2]
    CF.definir_geral(m, "misto")
    CC.definir_area(m, k1, forma="tri")
    assert CF.forma_area(m, k1) == "tri" and CF.forma_area(m, k2) == "misto"
    CC.definir_area(m, k1, forma=None)
    assert CF.forma_area(m, k1) == "misto"
    CF.definir_geral(m, "quad")
    assert CF.K_FORMA not in CC._v(m)                              # quad = padrão, não grava
    with pytest.raises(ValueError):
        CF.definir_geral(m, "hexagonal")
    with pytest.raises(ValueError):
        CC.definir_area(m, k1, forma="hexagonal")


def test_resumo_da_malha_conta_por_tipo():
    from nucleo.casca_malha import resumo
    q = np.array([(0, 1, 2, 2), (0, 2, 3, 4)])
    d = {"n_nos": 5, "n_cascas": 2, "n_nos_casca": 5, "quads": q, "ar": np.ones(2), "jac": np.ones(2), "ruins": 0,
         "n_barras": 0}
    assert "Forma: 1 quadriláteros, 1 triângulos" in resumo(d)


def test_configurar_cascas_forma_com_desfazer(app_j):
    """Configurar cascas…: "Forma do elemento" geral e por área; Ctrl+Z volta; "Ver malha" conta por tipo."""
    from interface.janela.casca_ribbon import abrir_config
    j = app_j
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    assert d.cb_forma.currentData() == "quad" and d.cb_forma_sel.itemData(0) is None
    d.cb_forma.setCurrentIndex(d.cb_forma.findData("tri"))
    d.aplicar()
    assert CF.forma_geral(j.proj.sap) == "tri"
    k = min(j.proj.sap.areas)
    d.arvore.clearSelection()
    for i in range(d.arvore.topLevelItemCount()):
        it = d.arvore.topLevelItem(i)
        if it.data(0, 0x0100) == ("area", k):
            it.setSelected(True)
    d.cb_forma_sel.setCurrentIndex(d.cb_forma_sel.findData("misto"))
    assert d.aplicar() == 1
    assert CF.forma_area(j.proj.sap, k) == "misto"
    j.desfazer()
    assert CF.forma_area(j.proj.sap, k) == "tri"
    j.desfazer()
    assert CF.forma_geral(j.proj.sap) == "quad"


@pytest.fixture()
def app_j(tmp_path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes import bateria_sap_casca4 as B
    j = Janela(fora_da_tela=True)
    pj = Projeto.novo(tmp_path)
    m = B.placa("placa_s_thin")[0]
    pj.sap.__dict__.update({k: getattr(m, k) for k in ("juntas", "areas", "secoes_area", "apoios", "padroes")
                            if hasattr(m, k)})
    j._carregar(pj)
    yield j
    j.modificado = False
    j.close()
