"""Tempo r58 (1): trocar a combinação, a vista ou selecionar uma barra com o diagrama de esforço na tela.

- contorno do diagrama (nucleo/diagrama.contorno): as mesmas arestas de borda do extract_feature_edges do VTK e a
  mesma figura, pixel a pixel;
- diagrama guardado por versão do modelo (versao_modelo.memo_varios): só de vista não refaz; edição refaz;
- painel de resultados: envoltória guardada na rodada, |U| e L numa conta (os mesmos bits), ordem já crescente sem
  a chave de cada linha (a mesma ordem do sort)."""
import numpy as np
import pytest

from nucleo import diagrama as DG
from testes.cronometro import mais_rapida


def _faixas(n=400, semente=3):
    rng = np.random.default_rng(semente)
    B = rng.uniform(-9000, 9000, (n, 3))
    U = rng.normal(size=(n, 3))
    U /= np.linalg.norm(U, axis=1)[:, None]
    W = np.cross(U, [0.3, 0.2, 0.9])
    W /= np.linalg.norm(W, axis=1)[:, None]
    ests = []
    for k in range(n):
        xs = np.sort(rng.uniform(0, 3000, rng.integers(2, 9))).tolist()
        if k % 4 == 0:
            xs.insert(1, xs[0])                                 # salto
        vs = rng.normal(size=len(xs)).tolist()                  # cruza o zero muitas vezes
        if k % 5 == 0:
            vs[0] = 0.0
        ests.append(list(zip(xs, vs)))
    return DG.faixas_lote(B, U, W, ests, 300.0)


def _segmentos(pts, linhas):
    L = np.asarray(linhas).reshape(-1, 3)[:, 1:]
    seg = [tuple(sorted((tuple(pts[a]), tuple(pts[b])))) for a, b in L]
    return sorted(seg)


def _vtk(P, F):
    import pyvista as pv
    m = pv.PolyData(P, F)
    return m.extract_feature_edges(boundary_edges=True, feature_edges=False, manifold_edges=False,
                                   non_manifold_edges=False)


@pytest.mark.parametrize("semente", [3, 8])
def test_contorno_igual_ao_vtk(semente):
    P, F, _ = _faixas(semente=semente)
    linhas = DG.contorno(F, len(P))
    e = _vtk(P, F)
    assert _segmentos(P, linhas) == _segmentos(np.asarray(e.points), e.lines)


def test_contorno_dos_elementos_e_formatos_fora():
    from types import SimpleNamespace
    m = SimpleNamespace(barras={})
    rng = np.random.default_rng(5)
    pts = rng.uniform(0, 5000, (60, 3))
    E = np.array([[k, k + 1] for k in range(59)])
    P, F, _ = DG.diagrama_elementos(m, pts, E, rng.normal(size=59), None, 9000.0)
    e = _vtk(P, F)
    assert _segmentos(P, DG.contorno(F, len(P))) == _segmentos(np.asarray(e.points), e.lines)
    assert DG.contorno(np.zeros(0, int), 0) is None
    F2 = F.copy()
    F2[10] = F2[2]                                        # ponto em dois pares: não é o formato → VTK
    assert DG.contorno(F2, len(P)) is None
    assert DG.contorno(np.array([4, 0, 1, 2, 3, 4, 0, 2, 3]), 4) is None


def test_figura_igual_pixel_a_pixel():
    pv = pytest.importorskip("pyvista")
    from interface.janela.cascas import borda_diagrama
    P, F, V = _faixas(120, 4)
    fotos = []
    for novo in (False, True):
        pl = pv.Plotter(off_screen=True, window_size=(640, 480))
        try:
            m = pv.PolyData(P, F)
            m.point_data["M3"] = V
            pl.add_mesh(m, scalars="M3", opacity=0.9, show_scalar_bar=False)
            b = borda_diagrama(P, F, V, "M3") if novo else _vtk(P, F)
            pl.add_mesh(b, color="#37474f", line_width=1)
            pl.view_isometric()
            pl.render()
            fotos.append(np.asarray(pl.screenshot(return_img=True)).copy())
        finally:
            pl.close()
    assert np.array_equal(fotos[0], fotos[1])


def test_contorno_mais_rapido_que_o_vtk():
    P, F, V = _faixas(3000, 9)
    from interface.janela.cascas import borda_diagrama
    mais_rapida(lambda: borda_diagrama(P, F, V, "M3"), lambda: _vtk(P, F), fator=0.7)


def test_memo_varios():
    from types import SimpleNamespace
    from interface.janela import versao_modelo as VM
    j = SimpleNamespace()
    n = [0]

    def f():
        n[0] += 1
        return n[0]
    a, b = object(), object()
    assert VM.memo_varios(j, "x", (a,), (1,), f) == 1
    assert VM.memo_varios(j, "x", (a,), (1,), f) == 1           # mesmo objeto e valor: guardado
    assert VM.memo_varios(j, "x", (b,), (1,), f) == 2           # outro objeto
    assert VM.memo_varios(j, "x", (a,), (2,), f) == 3           # outro valor
    assert VM.memo_varios(j, "x", (a,), (1,), f) == 1           # o primeiro continua
    VM.avancar(j)                                                # edição: refaz
    assert VM.memo_varios(j, "x", (a,), (1,), f) == 4
    for k in range(20):
        VM.memo_varios(j, "x", (a,), (k + 10,), f, n=8)
    assert len(j._memo_versao["x"][1]) == 8


def test_normas_e_comprimentos_iguais_bit_a_bit():
    from types import SimpleNamespace
    from interface import resultados_painel as RP
    rng = np.random.default_rng(2)
    U = rng.normal(size=(5000, 3)) * rng.choice([1e-4, 1.0, 1e3], size=(5000, 1))
    lin = [[k, *u.tolist(), 0.0] for k, u in enumerate(U)]
    RP._normas(lin, 1, 4)
    assert all(x[4] == float(np.linalg.norm(u)) for x, u in zip(lin, U.tolist()))
    J = {k: p for k, p in enumerate(rng.uniform(-5e3, 5e3, (300, 3)))}
    B = {f: {"i": f, "j": f + 1} for f in range(299)}
    lin = [[f, "S", 0] for f in sorted(B)]
    RP._comprimentos(SimpleNamespace(juntas=J, barras=B), lin)
    assert [x[2] for x in lin] == [round(float(np.linalg.norm(J[b["j"]] - J[b["i"]]))) for b in B.values()]


@pytest.mark.parametrize("desc", [False, True])
def test_ordem_crescente_igual_ao_sort(desc):
    from interface.tabela_resultados import _chave_ordem, _ordem_crescente, valor_celula
    linhas = [[k * 3, f"x{k}"] for k in range(500)]

    def sort(lin, col):
        o = list(range(len(lin)))
        o.sort(key=lambda i: _chave_ordem(valor_celula(lin[i][col])), reverse=desc)
        return o
    assert _ordem_crescente(linhas, 0, desc) == sort(linhas, 0)
    for ruim in ([[1], [1]], [[2], [1]], [[True], [2]], [[1.0], [2]], [[""], [2]]):
        assert _ordem_crescente(ruim, 0, desc) is None


@pytest.fixture
def j(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from interface.app import Janela
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    from testes.modelos_grandes import andaime_grande
    arq = M.escrever_s2k(andaime_grande(3, 1, 2, 3), tmp_path / "a.$2k")
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path / "p0"))
    w.vista.ren_win.SetSize(600, 400)
    w.abrir(str(arq))
    combos = sorted(w.proj.sap.combos)[:2]
    for c in combos:
        rod = w.proj.rodar(c, "1a")
    w.cb_combo.setCurrentText(rod.combo)
    w._rodou(rod)
    w.cb_vista.setCurrentText("Esforço M3")
    w._combos_teste = combos
    yield w
    w.modificado = False
    w.close()


def test_diagrama_guardado_so_de_vista(j, monkeypatch):
    from nucleo import diagrama as D
    n = [0]
    orig = D.diagrama_colunas                                   # r60: a vista monta pelas colunas da tabela

    def conta(*a, **k):
        n[0] += 1
        return orig(*a, **k)
    monkeypatch.setattr(D, "diagrama_colunas", conta)
    c0, c1 = j._combos_teste
    j.cb_combo.setCurrentText(c0)
    j.cb_combo.setCurrentText(c1)
    antes = n[0]
    j.cb_combo.setCurrentText(c0)                               # volta: guardado
    j.selecionar(sorted(j.proj.sap.barras)[0])                  # seleção: guardado
    assert n[0] == antes
    j.modificado = True                                         # edição: refaz
    j.desenhar_so_vista()
    assert n[0] == antes + 1


def test_envoltoria_guardada_igual(j):
    from nucleo.saida_sap import envoltoria_barras
    rod = j.rodada()
    a = j.proj.envoltoria_leitura(rod, -1)
    assert a == envoltoria_barras(j.proj.esforcos(rod, -1))
    assert j.proj.envoltoria_leitura(rod, -1) is a
    assert j.proj.esforcos_leitura(rod, -1) is j.proj.esforcos_leitura(rod, -1)
