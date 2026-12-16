"""Cor das linhas do esboço FORA da edição (pedido de 16/dez): como no SOLIDWORKS, ao sair do esboço a linha
totalmente definida fica preta e só a subdefinida fica azul (mesmo estado de definição usado dentro da edição)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo import esboco_geo as G  # noqa: E402
from nucleo import esboco_rel as R  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402
from interface.esboco_dialogos import COR_ESTADO  # noqa: E402

XZ = "Plano XZ (Y = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(800, 600)
    yield j
    j.modificado = False
    j.close()


class _Gravador:
    """Plotter de mentira: grava (pontos, cor) de cada add_mesh e repassa o resto ao plotter real."""

    def __init__(self, real):
        self.real, self.malhas = real, []

    def add_mesh(self, malha, *a, **kw):
        """Guarda os pontos e a cor da malha (não desenha nada)."""
        self.malhas.append((np.asarray(getattr(malha, "points", [])), kw.get("color")))

    def __getattr__(self, nome):
        return getattr(self.real, nome)


def _cor_da_linha(grav, ln) -> set:
    """Cores das malhas de segmentos que contêm as duas pontas da linha."""
    cores = set()
    for P, cor in grav.malhas:
        if len(P) >= 2 and any(np.allclose(P[i], ln["a"]) and np.allclose(P[i + 1], ln["b"])
                               for i in range(0, len(P) - 1, 2)):
            cores.add(cor)
    return cores


def _retangulo_definido(m):
    pl = S.plano_base("XZ")
    ls = G.retangulo_canto(m, pl, (500, 500), (2500, 1500))
    ids = [f"L{o['id']}" for o in ls]
    R.adicionar_cota(m, "comprimento", [ids[0]], 3000)
    R.adicionar_cota(m, "comprimento", [ids[1]], 1500)
    R.adicionar_cota(m, "distancia_h", ["O", ids[0] + ".a"], 200)
    R.adicionar_cota(m, "distancia_v", ["O", ids[0] + ".a"], 300)
    return ls


def test_fora_da_edicao_linha_definida_preta_e_subdefinida_azul(j):
    m = j.proj.sap
    _retangulo_definido(m)
    assert R.estado(m)["texto"] == "Totalmente definido"
    assert not j.esb.ativo                                        # fora da edição do esboço
    grav = _Gravador(j.vista)
    j.esb.desenhar(grav)
    ls = m.esboco["linhas"]
    for ln in ls:
        assert _cor_da_linha(grav, ln) == {COR_ESTADO["def"]}     # todas pretas
    # tira a cota da largura: a largura fica livre → as linhas que andam ficam azuis, a da esquerda continua preta
    k = next(i for i, c in enumerate(m.esboco["cotas"]) if c["tipo"] == "comprimento" and c["refs"] == [f"L{ls[0]['id']}"])
    R.remover_cota(m, k)
    st = R.estado(m)
    assert st["gl"] == 1
    grav = _Gravador(j.vista)
    j.esb.desenhar(grav)
    for i, ln in enumerate(ls):
        esperado = COR_ESTADO["def"] if st["linhas"][i] == "def" else COR_ESTADO["sub"]
        assert _cor_da_linha(grav, ln) == {esperado}
    assert _cor_da_linha(grav, ls[1]) == {COR_ESTADO["sub"]}      # lado direito: anda com a largura
    assert _cor_da_linha(grav, ls[3]) == {COR_ESTADO["def"]}      # lado esquerdo: preso pela origem e altura


def test_ao_sair_do_esboco_continua_preto(j):
    """Entra no esboço, sai (✓) e a linha totalmente definida segue preta, como estava dentro da edição."""
    m = j.proj.sap
    _retangulo_definido(m)
    j.esb.entrar(plano=XZ, ferramenta="selecionar")
    grav = _Gravador(j.vista)
    j.esb.desenhar(grav)
    dentro = [_cor_da_linha(grav, ln) for ln in m.esboco["linhas"]]
    j.esb.sair(True)
    assert not j.esb.ativo
    grav = _Gravador(j.vista)
    j.esb.desenhar(grav)
    fora = [_cor_da_linha(grav, ln) for ln in m.esboco["linhas"]]
    assert fora == dentro == [{COR_ESTADO["def"]}] * 4
