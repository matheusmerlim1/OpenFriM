"""Carga segundo a norma numa barra escolhida (09/dez: "eu escolho uma viga e adiciono um carregamento dado pela
norma tal. e uma explicação de qual carregamento é ele"). Valores conferidos com o texto das normas."""
import os

import numpy as np
import pytest

from nucleo import cargas_norma as CN

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.mark.parametrize("cid, L, params, q, pts", [
    ("nbr8800-cobertura", 6000, {"largura": 2.0}, 0.5, []),                          # B.5.1 0,25 kN/m² × 2 m
    ("nbr8800-laje-construcao", 6000, {"largura": 3.0}, 3.0, []),                    # B.6 1 kN/m²
    ("n2891-viga-principal", 6000, {"categoria": 3.0, "a": 6.0}, 18.0, [(21.6, 3000)]),   # pl = 3,0·a; Pc = 0,2·pl·b
    ("n2891-viga-intermediaria", 6000, {"categoria": 2.0, "a": 6.0}, 6.0, []),       # máx(0,3·12; 1,0·6)
    ("n2891-viga-intermediaria", 6000, {"categoria": 5.5, "a": 6.0}, 9.9, []),       # 0,3·33 > 6
    ("n2891-viga-longitudinal", 6000, {"categoria": 2.0, "b": 8.0}, None, [(19.2, 3000)]),  # Rv = 0,2·(2·6)·8
    ("n2891-atrito", 6000, {"categoria": 2.0, "a": 6.0, "fs": 0.75}, 2.7, [(4.32, 3000)]),
    ("iso14122-2-distribuida", 4000, {"largura": 0.5}, 1.0, []),
    ("iso14122-2-pontual", 4000, {"posicao": 0.25}, None, [(1.5, 1000)]),
    ("iso14122-3-guarda-corpo", 1500, {}, None, [(0.45, 750)]),                     # 300 N/m × 1,5 m
    ("nr18-travessao-superior", 2000, {}, 0.090 * 9.80665, []),
    ("dnv-c101-a", 5000, {"largura": 1.0}, 1.2 * 9.80665, []),
    ("dnv-c101-d", 5000, {"tipo_dnv": 1.0, "posicao": 0.5}, None, [(0.35 * 9.80665, 2500)]),
    # acrescentadas em 14/dez ("mostre todos os casos"): ABS Ergo Sec.4, N-0279 3.1, F1166 11.2.2
    ("abs-ergo-passarela-distribuida", 4000, {"largura": 0.5}, 1.0, []),           # 2.2.2 i) 2,0 kN/m²
    ("abs-ergo-plataforma-pontual", 4000, {"posicao": 0.5}, None, [(1.5, 2000)]),  # 6.2.2 ii) 1,5 kN
    ("abs-ergo-escada-vertical", 400, {"posicao": 0.5}, None, [(90 * 9.80665 / 1e3, 200)]),   # 3.2 ii) 90 kg
    ("n0279-plataforma", 6000, {"largura": 2.0}, 5.0, []),                          # 3.1.2.2 a) 2,5 kN/m²
    ("n0279-piso", 6000, {"largura": 1.0}, 5.0, []),                                # NOTA 5 kN/m²
    ("n0279-escada", 3000, {"largura": 0.5}, 1.25, []),                             # 3.1.2.2 b) 2,5 kN/m²
    ("n0279-peso-piso", 6000, {"largura": 2.0}, 2.0, []),                           # 3.1.1.5 1 kN/m²
    ("n0279-tubulacao", 6000, {"largura": 3.0}, 1.5, []),                           # 3.1.1.6 b) 0,5 kN/m²
    ("f1166-escada", 3000, {"posicao": 0.5}, None, [(544 * 9.80665 / 1e3, 1500)]),  # 11.2.2 544 kg
])
def test_valores_das_cargas(cid, L, params, q, pts):
    qq, pp, memo = CN.calcular(CN.POR_ID[cid], L, params)
    assert (qq is None) == (q is None) and (q is None or qq == pytest.approx(q))
    assert len(pp) == len(pts)
    for (P, x), (Pe, xe) in zip(pp, pts):
        assert P == pytest.approx(Pe) and x == pytest.approx(xe)
    assert memo and "=" in memo


def test_toda_carga_tem_norma_item_e_explicacao():
    assert len(CN.CARGAS) >= 20 and len({c.id for c in CN.CARGAS}) == len(CN.CARGAS)
    for c in CN.CARGAS:
        assert c.norma and c.item and len(c.explicacao) > 40 and c.direcao in ("Gravity", "X", "Y", "Z")
        CN.calcular(c, 3000.0)                                                       # parâmetros padrão bastam
    assert set(CN.normas()) >= {"ABNT NBR 8800:2008", "Petrobras N-2891", "ISO 14122-2:2016", "DNV-OS-C101", "NR-18",
                                "ABS Ergonomic Notations", "Petrobras N-0279", "ASTM F1166"}


def test_pontual_fixa_so_para_forca_que_nao_depende_do_vao():
    assert CN.pontual_fixa(CN.POR_ID["iso14122-2-pontual"]) == pytest.approx(1.5)
    assert CN.pontual_fixa(CN.POR_ID["iso14122-3-guarda-corpo"]) is None              # 300 N/m × vão
    assert CN.pontual_fixa(CN.POR_ID["nbr8800-cobertura"]) is None


def test_aplicar_grava_distribuida_e_pontual_e_analisa(tmp_path):
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 3000), M.adicionar_no(m, 6000, 0, 3000)
    f = M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, M.APOIOS["Rótula"] if "Rótula" in M.APOIOS else (True, True, True, False, False, False))
    M.definir_apoio(m, b, (True, True, True, False, False, False))
    memos = CN.aplicar(m, "TUB", [f], CN.POR_ID["n2891-viga-principal"], {"categoria": 3.0, "a": 6.0})
    assert "Pc = 0,20" in memos[0]
    pad = m.padroes["TUB"]
    assert pad.barras[0].trechos == [(0.0, 6000.0, 18.0, 18.0)]
    assert pad.pontos[0].P == pytest.approx(21_600) and pad.pontos[0].dist == pytest.approx(3000)
    m.combos["C"] = {"tipo": "Linear Add", "aco": None, "casos": [("TUB", 1.0)]}
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t")
    rod = pj.rodar("C", "1a", "interno")
    assert sum(r["F3"] for r in pj.reacoes(rod)) == pytest.approx(18 * 6 + 21.6, rel=1e-6)
    M3 = max(abs(r["M3"]) for r in pj.esforcos(rod))
    assert M3 == pytest.approx(18 * 6 ** 2 / 8 + 21.6 * 6 / 4, rel=1e-3)             # qL²/8 + PL/4


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_painel_carga_pela_norma_na_viga_e_no_no(app, tmp_path):
    """18/dez: a caixa Carga segundo a norma está no painel de cargas (Distribuída na barra e Força no nó)."""
    from interface.app import Janela
    from testes.test_estudo import _portico
    j = Janela(fora_da_tela=True)
    try:
        m = _portico(j, tmp_path)
        viga = next(f for f, b in m.barras.items() if abs(m.juntas[b["i"]][2] - m.juntas[b["j"]][2]) < 1)
        j.abrir_carga_clique("dist", "DEAD")
        g = j.cc_norma
        assert g.isVisibleTo(j.pcc) and not g.isChecked()
        j.cc_definir_selecao([viga])
        g.setChecked(True)
        assert not j.pcc.campos["valor"].isEnabled() and not j.pcc.campos["reparte"].isEnabled()
        g.cb_norma.setCurrentText("Petrobras N-2891")
        g.cb_carga.setCurrentIndex(g.cb_carga.findData("n2891-viga-principal"))
        assert "válvulas" in g.lb_expl.text() and "6.1.1.1" in g.lb_expl.text()
        g.ws["categoria"].setCurrentIndex(1)                               # II: 3,0
        g.ws["a"].setValue(5.0)
        assert "pl = 3,0 × a = 3,0 × 5,00 m = 15,000 kN/m" in g.lb_memo.text()
        assert "barra" in g.lb_memo.text() and "6,00 m" in g.lb_memo.text()
        assert j.cc_aplicar()
        pad = m.padroes["DEAD"]
        assert pad.barras[-1].trechos[0][2] == pytest.approx(15.0)
        assert pad.pontos[-1].P == pytest.approx(0.2 * 15 * 6 * 1e3)
        # nó: só as forças fixas aparecem
        j.abrir_carga_clique("no", "LIVE")
        ids = [c.id for c in g.disponiveis()]
        assert "iso14122-2-pontual" in ids and "nbr8800-cobertura" not in ids
        topo = next(k for k, p in m.juntas.items() if p[2] > 2999)
        j.cc_definir_selecao([topo])
        g.setChecked(True)
        g.cb_norma.setCurrentText("ISO 14122-2:2016")
        assert j.cc_aplicar()
        jj, F = m.padroes["LIVE"].nos[-1]
        assert jj == topo and F[2] == pytest.approx(-1500)
        j.abrir_carga_clique("ponto")                                      # concentrada/momento/apoio: sem norma
        assert not g.isVisibleTo(j.pcc)
        j.cc_fechar()
    finally:
        j.modificado = False
        j.close()


def test_direcoes_negativas_na_carga(app, tmp_path):
    """Pedido (16/dez): a direção da carga tem −X, −Y e −Z (manual e segundo a norma). Grava como a direção global
    com o valor negativo; ao editar (18/dez: painel de cargas), a direção volta a "−Y" com o valor positivo."""
    from interface.app import Janela
    from nucleo import carga_clique as CC
    from testes.test_estudo import _portico
    assert {"-X", "-Y", "-Z"} <= set(CC.DIRECOES)
    j = Janela(fora_da_tela=True)
    try:
        m = _portico(j, tmp_path)
        viga = next(f for f, b in m.barras.items() if abs(m.juntas[b["i"]][2] - m.juntas[b["j"]][2]) < 1)
        j.abrir_carga_clique("dist", "DEAD")
        j.cc_definir_selecao([viga])
        g = j.cc_norma
        g.setChecked(True)
        g.cb_norma.setCurrentText("Petrobras N-2891")
        g.cb_carga.setCurrentIndex(g.cb_carga.findData("n2891-viga-principal"))
        assert j.pcc.valores()["direcao"] == "Gravity"                     # a direção sugerida pela norma
        j.pcc.definir("direcao", "-X")
        assert j.cc_aplicar()
        pad = m.padroes["DEAD"]
        c = pad.barras[-1]
        assert np.allclose(c.direcao, (1, 0, 0)) and c.trechos[0][2] < 0
        assert np.allclose(pad.pontos[-1].direcao, (-1, 0, 0)) and pad.pontos[-1].P > 0
        j.abrir_carga_clique("dist", "LIVE")                               # manual: 2 kN/m em −Y
        j.cc_definir_selecao([viga])
        j.pcc.definir("direcao", "-Y")
        j.pcc.definir("valor", 2.0)
        assert j.cc_aplicar()
        k = len(m.padroes["LIVE"].barras) - 1
        c = m.padroes["LIVE"].barras[k]
        assert np.allclose(c.direcao, (0, 1, 0)) and c.trechos[0][2] == pytest.approx(-2.0)
        j.abrir_carga_clique(editando=("dist", "LIVE", k))
        assert j.pcc.valores()["direcao"] == "-Y" and j.pcc.valores()["valor"] == pytest.approx(2.0)
        j.cc_fechar()
    finally:
        j.modificado = False
        j.close()
