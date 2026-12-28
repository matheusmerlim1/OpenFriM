"""Tempo r60 (3): vista Razão (norma) e diagramas por trecho (deslocamento/tensão) — cores e diagrama da razão,
rótulos dos valores e a pior barra guardados por versão do modelo e pela verificação (vista_razao); a geometria do
diagrama por trecho (eixos e direções: nucleo.diagrama.geometria_elementos) guardada pela vista
(interface.janela.diagrama_vista); o símbolo da legenda de caixa feito uma vez (legenda_caixa._face). Andaime de
11 410 barras: trocar a combinação ou selecionar uma barra na Razão 200 → 44 ms; na Deformada em diagrama
105 → 60 ms. Os mesmos arrays (bit a bit) e a mesma figura, pixel a pixel."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from interface.janela import versao_modelo as VM
from nucleo import diagrama as DG

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "b26e532c"


def _antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/diagrama.py"],
                             capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")
    spec = importlib.util.spec_from_loader("nucleo.diagrama_antes_r60", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "nucleo"
    sys.modules[spec.name] = mod
    try:
        exec(compile(txt, "diagrama_antes_r60", "exec"), mod.__dict__)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


def _arr(t):
    return tuple((np.asarray(x).dtype.str, np.asarray(x).shape, np.asarray(x).tobytes()) for x in t)


@pytest.mark.parametrize("vazio", [False, True])
def test_diagrama_elementos_igual_ao_de_antes(vazio):
    from nucleo.sap.mastan import montar_mastan
    from testes import modelos_grandes as MG
    m = MG.andaime_grande(3, 1, 2, 1)
    mod, mapa = montar_mastan(m, "C1")
    pts = np.array([[n.x, n.y, n.z] for n in mod.nos])
    E = np.array([[b.ni - 1, b.nj - 1] for b in mod.barras], int).reshape(-1, 2)
    barra = np.zeros(len(mod.barras), int)
    for f, info in mapa["barras"].items():
        for e in info["elementos"]:
            barra[e - 1] = f
    if vazio:
        E, barra = E[:0], barra[:0]
    E2 = E.copy()
    if len(E2):
        E2[3] = [E2[3, 0], E2[3, 0]]                       # trecho de comprimento zero: fica de fora
    v = np.random.default_rng(4).normal(size=len(E2))
    A = _antes()
    ref = A.diagrama_elementos(m, pts, E2, v, barra, 9000.0)
    assert _arr(DG.diagrama_elementos(m, pts, E2, v, barra, 9000.0)) == _arr(ref)
    geo = DG.geometria_elementos(m, pts, E2, barra)
    assert _arr(DG.diagrama_elementos(m, pts, E2, v, barra, 9000.0, geo=geo)) == _arr(ref)
    assert _arr(DG.diagrama_elementos(m, pts, E2, 2 * v, None, 500.0)) == _arr(
        A.diagrama_elementos(m, pts, E2, 2 * v, None, 500.0))


def test_face_da_legenda_igual():
    pytest.importorskip("pyvista")
    from pyvista.plotting.renderer import make_legend_face
    from interface.janela import legenda_caixa as LC
    for face in ("rectangle", "circle", "triangle"):
        a, b = LC._face(face).copy(), make_legend_face(face)
        assert np.array_equal(a.points, b.points) and np.array_equal(a.faces, b.faces)
        assert LC._face(face) is LC._face(face)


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
    rods = w.proj.rodar_varias(combos, "1a", "interno")
    w.cb_combo.setCurrentText(combos[0])
    w._rodou(rods[0])
    w._verificou(w.proj.verificar_aisc("1a", motor="interno"))
    w._combos_teste = combos
    yield w
    w.modificado = False
    w.close()


def _foto(j, so: bool):
    import pyvista as pv
    off = pv.Plotter(off_screen=True, window_size=(500, 400))
    try:
        if so:
            with VM.so_vista(j):
                j.desenhar(pl=off)
        else:
            j.desenhar(pl=off)
        off.view_isometric()
        off.render()
        return np.asarray(off.screenshot(return_img=True)).copy()
    finally:
        off.close()


@pytest.mark.parametrize("vista,diag,valores", [("Razão (norma)", True, True), ("Razão (norma)", False, True),
                                                ("Razão (norma)", True, False), ("Deformada", True, True)])
def test_figura_igual_com_os_guardados(j, vista, diag, valores):
    j.ac_diagrama.setChecked(diag)
    j.ck_valores.setChecked(valores)
    j.cb_vista.setCurrentText(vista)
    j.barra_sel = sorted(j.proj.sap.barras)[1]
    a = _foto(j, False)                                     # versão nova: tudo calculado
    b = _foto(j, True)                                      # só de vista: dos guardados
    assert np.array_equal(a, b)


def test_selecao_e_combinacao_nao_refazem(j, monkeypatch):
    from interface.janela import vista_razao as VR
    j.ac_diagrama.setChecked(True)
    j.ck_valores.setChecked(True)
    j.cb_vista.setCurrentText("Razão (norma)")
    n = {"geo": 0, "rgb": 0}
    geo, rgb = DG.geometria_elementos, VR._rgb
    monkeypatch.setattr(DG, "geometria_elementos", lambda *a: (n.__setitem__("geo", n["geo"] + 1), geo(*a))[1])
    monkeypatch.setattr(VR, "_rgb", lambda v: (n.__setitem__("rgb", n["rgb"] + 1), rgb(v))[1])
    j.desenhar()
    assert n["geo"] == 1 and n["rgb"] == 2
    j.selecionar(sorted(j.proj.sap.barras)[0])
    j.cb_combo.setCurrentText(j._combos_teste[1])
    assert n == {"geo": 1, "rgb": 2}
    j.aisc = dict(j.aisc)                                  # outra verificação: cores refeitas, geometria guardada
    j.desenhar_so_vista()
    assert n == {"geo": 1, "rgb": 4}
    j.modificado = True                                    # edição: tudo refeito
    j.desenhar_so_vista()
    assert n == {"geo": 2, "rgb": 6}
