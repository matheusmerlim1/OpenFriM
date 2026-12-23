"""Diagrama de esforços como o SAP2000 (09/dez: "no sap ao analisar um perfil ele mostra de forma diferente o momento
fletor e força cortante… com essas barras que mostra pra onde está a força ou momento")."""
import os

import numpy as np
import pytest

from nucleo import diagrama as D
from testes.test_resultados_tensao import L, P, _balanco

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_faixa_corta_no_zero():
    pts, faces, vals = D.faixa(np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]),
                               [(0.0, -2.0), (1000.0, 2.0)], 10.0)
    assert len(faces) == 8 and 0.0 in vals                    # dois triângulos, zero no meio
    z = [p for p, v in zip(pts, vals) if v == 0.0][0]
    assert z[0] == pytest.approx(500.0)


def test_balanco_momento_do_lado_tracionado(tmp_path):
    """Balanço em X com carga −Z na ponta: o engaste tem M3 = −P·L (tração em cima) → diagrama para +Z (−2 × M3 < 0),
    altura máxima = fração × tamanho no engaste e zero na ponta."""
    pj, rod = _balanco(tmp_path)
    Pt, F, V, ext = D.diagrama(pj.sap, pj.esforcos(rod), "M3", tamanho=1000.0, fracao=0.1)
    assert V.min() == pytest.approx(-P * L / 1e6)
    topo = Pt[np.argmax(Pt[:, 2])]
    assert topo[2] == pytest.approx(100.0) and topo[0] == pytest.approx(0.0)   # 0,1 × 1000 mm no engaste
    assert Pt[:, 2].min() >= -1e-9                                              # tudo do lado de cima
    assert ext and ext[0][1] == pytest.approx(-P * L / 1e6)


def test_cortante_constante_no_plano_1_2(tmp_path):
    pj, rod = _balanco(tmp_path)
    Pt, F, V, _ = D.diagrama(pj.sap, pj.esforcos(rod), "V2", 1000.0)
    assert np.allclose(np.abs(V), P / 1e3) and np.allclose(Pt[:, 1], 0.0)   # faixa retangular, plano XZ
    assert len(F) % 4 == 0


def test_esforco_sem_diagrama():
    with pytest.raises(ValueError):
        D.diagrama(None, [], "X", 1.0)


def test_vista_desenha_o_diagrama(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(pj)
        j.cb_combo.setCurrentText("C1")
        j._rodou(rod)
        j.ac_diagrama.setChecked(True)
        j.cb_vista.setCurrentText("Esforço M3")
        j.desenhar()
        assert "diagrama" in j.vista.renderer.actors
        j.ac_diagrama.setChecked(False)
        assert "diagrama" not in j.vista.renderer.actors
    finally:
        j.modificado = False
        j.close()


def test_diagrama_elementos_faixa_por_trecho():
    """10/dez: tensões e deslocamentos também em diagrama — faixa em cada trecho, altura ∝ valor."""
    import numpy as np
    from nucleo.diagrama import diagrama_elementos

    class M:
        barras = {}
    P = np.array([[0, 0, 0], [1000, 0, 0], [2000, 0, 0]], float)
    E = np.array([[0, 1], [1, 2]])
    Pd, Fd, Vd = diagrama_elementos(M(), P, E, [10.0, -5.0], [1, 1], 1000.0)
    assert len(Fd) == 2 * 2 * 4 and set(np.round(Vd, 6)) == {10.0, -5.0}
    alt = np.abs(Pd - Pd[:, :1] * [1, 0, 0]).max()
    assert abs(alt - 80.0) < 1e-6                                   # maior |valor| = 8 % do tamanho


def test_botao_diagrama_muda_tensao_e_deformada(tmp_path):
    import pytest
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from testes.test_resultados_tensao import _balanco
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    j._carregar(pj)
    j.cb_combo.setCurrentText("C1")
    for v in ("Deformada", "Tensão normal", "Esforço M3"):
        j.cb_vista.setCurrentText(v)
        j.ac_diagrama.setChecked(True)
        on = j._cab_atual
        j.ac_diagrama.setChecked(False)
        assert on != j._cab_atual and "diagrama" in on, v
    j.modificado = False
    j.close()


def _elementos_antigo(m, pontos, elementos, valores, barras, tamanho, fracao=0.08):
    from nucleo.diagrama import faixa
    P0, E, v = np.asarray(pontos, float), np.asarray(elementos, int), np.asarray(valores, float)
    vmax = float(np.max(np.abs(v))) if len(v) else 0.0
    escala = fracao * tamanho / vmax if vmax > 0 else 0.0
    P, F, V = [], [], []
    for k, (a, b) in enumerate(E):
        u = P0[b] - P0[a]
        L = float(np.linalg.norm(u))
        if L < 1e-9:
            continue
        u = u / L
        f = int(barras[k])
        w = m.eixos(f)[1] if f in m.barras else None
        if w is None:
            w = np.cross(u, [0, 0, 1.0]) if abs(u[2]) < 0.99 else np.array([1.0, 0, 0])
            w = w / np.linalg.norm(w)
        pts, faces, vals = faixa(P0[a], u, w, [(0.0, v[k]), (L, v[k])], escala)
        n0 = len(P)
        P += pts
        V += vals
        i = 0
        while i < len(faces):
            F += [faces[i]] + [n0 + x for x in faces[i + 1:i + 1 + faces[i]]]
            i += faces[i] + 1
    return np.array(P, float).reshape(-1, 3), np.array(F, int), np.array(V, float)


def test_diagrama_elementos_em_lote_igual_ao_laco():
    """23/dez: diagrama por trecho em lote — pontos, faces e valores iguais bit a bit ao laço de antes."""
    from nucleo import modelador as M
    from nucleo.diagrama import diagrama_elementos
    m = M.novo_modelo()
    m.secoes["S"] = M.secao_catalogo("W150X13", "A36")
    n = [M.adicionar_no(m, *q) for q in ((0, 0, 0), (0, 0, 3000), (5000, 0, 3000), (5000, 2000, 1000))]
    for i, j in ((0, 1), (1, 2), (2, 3)):
        M.adicionar_barra(m, n[i], n[j], "S")
    r = np.random.default_rng(2)
    pts = np.r_[r.uniform(0, 5000, (40, 3)), [[1.0, 1.0, 1.0]] * 2]
    el = np.r_[r.integers(0, 40, (60, 2)), [[40, 41]]]                  # trecho de comprimento zero
    val = r.normal(0, 50, len(el))
    val[:5] = 0.0
    bar = np.r_[r.integers(1, 5, len(el) - 1), 2]                        # barra 4 não existe: perpendicular
    for a, b in zip(diagrama_elementos(m, pts, el, val, bar, 8000.0), _elementos_antigo(m, pts, el, val, bar, 8000.0)):
        assert a.shape == b.shape and np.array_equal(a, b)
