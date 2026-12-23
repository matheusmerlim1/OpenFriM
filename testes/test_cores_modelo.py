"""Cor das linhas (09/dez: "adicione a opção de editar a cor das linhas, cores iguais para mesmo perfil ou para mesmo
material")."""
import os

import numpy as np
import pytest

from nucleo import cores_modelo as CM
from nucleo import modelador as M
from nucleo.conversor_sap import ler_sap

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _m():
    m = M.novo_modelo()
    m.secoes["W150X29.8"] = M.secao_catalogo("W150X29.8", "A36")
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    m.secoes["W200X26.6"] = M.secao_catalogo("W200X26.6", "A572Gr50")
    n = [M.adicionar_no(m, x, 0, 0) for x in (0, 1000, 2000, 3000)]
    M.adicionar_barra(m, n[0], n[1], "W150X29.8")
    M.adicionar_barra(m, n[1], n[2], "W250X32.7")
    M.adicionar_barra(m, n[2], n[3], "W200X26.6")
    return m


def test_mesma_cor_por_perfil_e_por_material():
    m = _m()
    assert CM.modo(m) == "perfil" and len(set(CM.mapa(m).values())) == 3
    CM.definir(m, "material")
    mats = {s["Material"] for s in m.secoes.values()}
    assert set(CM.mapa(m)) == mats
    assert _cor(m, 1) == _cor(m, 2)                                          # W150 e W250 em A36: mesma cor
    CM.definir(m, "unica", "Todas as barras", "#123456")
    assert {_cor(m, f) for f in m.barras} == {"#123456"}


def _cor(m, f) -> str:
    """Cor da barra no modo atual (como a vista: mapa do modo pelo grupo da barra)."""
    md = CM.modo(m)
    return CM.mapa(m, md)[CM.grupo_da_barra(m, f, md)]


def test_paleta_nao_repete_ate_20_perfis():
    assert len(set(CM.PALETA)) == 20 and CM.cor_padrao(20) == CM.cor_padrao(0)


def test_cor_escolhida_fica_gravada_no_s2k(tmp_path):
    m = _m()
    CM.definir(m, "perfil", "W250X32.7", "#FF0000")
    CM.definir(m, "material", "A36", "#00aa00")
    CM.definir(m, "material")
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "c.$2k"))
    assert CM.modo(m2) == "material" and CM.mapa(m2)["A36"] == "#00aa00"
    assert CM.mapa(m2, "perfil")["W250X32.7"] == "#ff0000"
    CM.definir(m2, "perfil", "W250X32.7", None)                               # volta à paleta
    assert CM.mapa(m2, "perfil")["W250X32.7"] == CM.cor_padrao(sorted(m2.secoes).index("W250X32.7"))


def test_modelo_sem_cores_nao_grava_tabela(tmp_path):
    txt = M.escrever_s2k(_m(), tmp_path / "s.$2k").read_text(encoding="utf-8")
    assert CM.TABELA not in txt


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_dialogo_e_vista(app, tmp_path):
    from interface.app import Janela
    from interface.cores_ui import DialogoCores
    from nucleo.projeto import Projeto
    m = _m()
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t")
    d = DialogoCores(None, pj.sap, escolher_cor=lambda atual: "#abcdef")
    d.rb["material"].setChecked(True)
    assert d.tab.rowCount() == len({s["Material"] for s in pj.sap.secoes.values()})
    d.trocar(d.tab.item(0, 0).text())
    assert CM.modo(pj.sap) == "perfil"                                       # cancelar = nada muda
    d.aplicar()
    assert CM.modo(pj.sap) == "material" and "#abcdef" in CM.mapa(pj.sap).values()
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(pj)

        def escolher(dd):
            dd.rb["perfil"].setChecked(True)
            dd.trocar("W150X29.8", "#ff00ff")
            return True

        assert j.cores_linhas(preencher=escolher) is not None
        assert CM.mapa(pj.sap)["W150X29.8"] == "#ff00ff" and j.modificado
        assert j.cb_vista.currentText() == "Modelo (seções)"
        cores = None
        for a in j.vista.renderer.actors.values():
            mp = getattr(a, "mapper", None)
            ds = getattr(mp, "dataset", None) if mp is not None else None
            if ds is not None and "cor" in getattr(ds, "cell_data", {}):
                cores = np.asarray(ds.cell_data["cor"])
        assert cores is not None and [255, 0, 255] in cores.tolist()
    finally:
        j.modificado = False
        j.close()
