"""Bug (23/dez, print do usuário): no esboço 3D com um quadrado de 2500 no piso e colunas de 2000, a cota de altura
da coluna saía achatada no pé dela, no plano do piso. A cota tem de ficar paralela à coluna, ao lado dela, do pé ao
topo, com o texto na meia altura — criada pela cota inteligente, entre os dois pontos ou pelo campo de comprimento,
e também vista de um esboço 2D no piso e com o lugar gravado no plano do piso (arquivos antigos)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import cota_geo as CG  # noqa: E402
from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

H = 2000.0
COLUNA = ((2500.0, 0, 0), (2500.0, 0, H))


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def j(app, tmp_path):
    """Esboço 3D: quadrado 2500 × 2500 no piso (XY) e 4 colunas de 2000 subindo dos cantos (Tab → XZ)."""
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    e.pe.sp_grade.setValue(100)
    j.vista.view_isometric()
    j.vista.reset_camera(bounds=(-500, 3000, -500, 3000, -500, 2500))
    j.vista.render()
    e.usar("linha")
    for p in ((0, 0, 0), (2500, 0, 0), (2500, 2500, 0), (0, 2500, 0), (0, 0, 0)):
        e.clique(*_tela(j, p))
    for c in ((0, 0), (2500, 0), (2500, 2500), (0, 2500)):
        e.usar("linha")
        e.clique(*_tela(j, (*c, 0)))
        e.tab_3d()
        e.clique(*_tela(j, (*c, H)))
        while e.base3d != "XY":
            e.tab_3d()
    e.usar("linha")
    yield j
    j.modificado = False
    j.close()


def _ref_coluna(j):
    k = next(i for i, ln in enumerate(j.proj.sap.esboco["linhas"])
             if np.allclose(ln["a"], COLUNA[0]) and np.allclose(ln["b"], COLUNA[1]))
    return k, f"L{j.proj.sap.esboco['linhas'][k]['id']}"


def _conferir_vertical(j, c):
    """A cota desenhada: linha de cota paralela à coluna, afastada dela, do pé ao topo; texto na meia altura."""
    e = j.esb
    p = e.plano_da_cota(c["refs"], c.get("pos"))
    px = e._px(j.vista)
    g = CG.geometria(j.proj.sap, c, p, px)
    assert g is not None
    segs = [(p.para_3d(a), p.para_3d(b)) for a, b in g["segs"]]
    verticais = [(a, b) for a, b in segs if np.linalg.norm(b - a) > 1 and np.allclose((b - a)[:2], 0, atol=1e-6)]
    assert verticais, segs                                       # linha de cota paralela à coluna
    zs = [q[2] for s in verticais for q in s]
    assert min(zs) == pytest.approx(0, abs=1) and max(zs) == pytest.approx(H, abs=1)   # do pé ao topo
    for a, b in verticais:                                       # afastada da coluna
        assert np.linalg.norm(a[:2] - np.array(COLUNA[0][:2])) > 5 * px
    t = p.para_3d(g["pos"])
    assert t[2] == pytest.approx(H / 2, abs=0.15 * H)
    chamadas = [(a, b) for a, b in segs if abs(a[2] - b[2]) < 1e-6 and np.linalg.norm(b - a) > 1]
    assert {round(a[2]) for a, _ in chamadas} == {0, round(H)}    # linhas de chamada no pé e no topo
    e.desenhar(j.vista)


def test_cota_inteligente_clicando_a_coluna(j):
    e = j.esb
    k, ref = _ref_coluna(j)
    e.usar("cota")
    e._clique_cota(*_tela(j, (2500, 0, H / 2)))
    assert e._cota_pend == [ref]
    e._pedir_valor = lambda *a, **kw: (H, True)
    assert e._clique_cota(*_tela(j, (2800, 0, H / 2)))
    c = j.proj.sap.esboco["cotas"][-1]
    assert c["tipo"] == "comprimento" and c["refs"] == [ref]
    _conferir_vertical(j, c)


def test_cota_entre_os_dois_pontos_da_coluna(j):
    e = j.esb
    k, ref = _ref_coluna(j)
    e.usar("cota")
    e._cota_pend = [ref + ".a", ref + ".b"]
    e._pedir_valor = lambda *a, **kw: (H, True)
    assert e._clique_cota(*_tela(j, (2800, 0, H / 2)))
    c = j.proj.sap.esboco["cotas"][-1]
    assert c["tipo"] == "distancia" and c["valor"] == pytest.approx(H)
    _conferir_vertical(j, c)


def test_cota_pelo_campo_de_comprimento_e_vista_no_esboco_2d(j):
    e = j.esb
    k, ref = _ref_coluna(j)
    assert e.cotar(k, comprimento=H)
    c = next(c for c in j.proj.sap.esboco["cotas"] if c["refs"] == [ref])
    assert c.get("pos") is None
    _conferir_vertical(j, c)
    e.sair(True)                                                 # esboço 2D no piso: a cota da coluna continua em pé
    e.entrar(plano="XY")
    assert not e.modo3d
    _conferir_vertical(j, c)
    assert e.plano_da_cota(["L1"]) is e.plano                    # a do piso continua no plano do esboço


def test_lugar_gravado_no_plano_do_piso(j):
    """Arquivo antigo: o lugar da cota ficou no plano do piso, no pé da coluna → desenha em pé, texto no meio."""
    from nucleo import esboco_rel as R
    k, ref = _ref_coluna(j)
    R.adicionar_cota(j.proj.sap, "comprimento", [ref], H)
    c = j.proj.sap.esboco["cotas"][-1]
    c["pos"] = np.array([2800.0, 0, 0])
    _conferir_vertical(j, c)
    c["pos"] = np.array([2500.0, 300, 0])
    _conferir_vertical(j, c)


def test_no_plano_e_cota_2d_sem_mudanca():
    """Núcleo: no_plano; a cota de uma linha do piso desenha igual a antes (plano do esboço)."""
    import types
    m = types.SimpleNamespace(esboco={"linhas": [{"id": 1, "a": np.array([0.0, 0, 0]), "b": np.array([2500.0, 0, 0])},
                                                 {"id": 2, "a": np.array([0.0, 0, 0]), "b": np.array([0.0, 0, H])}],
                                      "arcos": [], "pontos": []})
    xy = S.plano_3d("XY")
    assert CG.no_plano(m, ["L1"], xy) and not CG.no_plano(m, ["L2"], xy)
    c = {"tipo": "comprimento", "refs": ["L1"], "valor": 2500.0, "pos": np.array([1250.0, -300, 0])}
    g = CG.geometria(m, c, xy, 1.0)
    assert g["pos"] == pytest.approx((1250, -300))


def test_campo_de_comprimento_muda_a_altura_da_coluna(j):
    """Comprimento digitado na cota da coluna (esboço 3D): ela sobe em pé, sem NaN da projeção no piso."""
    e = j.esb
    k, ref = _ref_coluna(j)
    with np.errstate(all="raise"):
        assert e.cotar(k, comprimento=2400.0)
    ln = j.proj.sap.esboco["linhas"][k]
    assert np.allclose(ln["a"][:2], ln["b"][:2], atol=1e-3)
    assert np.linalg.norm(ln["b"] - ln["a"]) == pytest.approx(2400, abs=0.01)
