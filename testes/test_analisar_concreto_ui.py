"""Regressão (22/dez): o Analisar (F5) de um modelo SÓ de concreto parava em "Modelo incompleto — material C30: sem
Fy" (o validar pedia Fy de todo material em uso, e o concreto não tem) — e, sem tela, a caixa modal travava o
programa para sempre. Agora o concreto não precisa de Fy (aço sem Fy continua erro) e, sem tela (offscreen,
testes), os erros do validar vão só para o log."""
import faulthandler
import os

import pytest

from nucleo import modelos_prontos as MP
from nucleo.concreto import armadura as AR
from nucleo.concreto import materiais as MA
from nucleo.concreto import secoes as SC
from nucleo.edicao.validacao import validar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _concreto():
    sap = MP.gerar("predio", {"vaos_x": 1, "vaos_y": 1, "pavimentos": 1})
    mat = MA.garantir_concreto(sap, 30)
    SC.criar(sap, "P30X50", "Rectangular", 300, 500, mat, AR.padrao("pilar"))
    SC.criar(sap, "V20X50", "Rectangular", 200, 500, mat, AR.padrao("viga"))
    for b in sap.barras.values():
        d = sap.juntas[b["j"]] - sap.juntas[b["i"]]
        b["secao"] = "P30X50" if abs(d[2]) > 1 else "V20X50"
    return sap


def test_validar_concreto_sem_fy_passa_aco_sem_fy_nao():
    sap = _concreto()
    assert validar(sap) == []
    mat = sap.secoes["P30X50"]["Material"]
    sap.materiais["ACO"] = {k: v for k, v in sap.materiais[mat].items() if k not in ("tipo", "fck")}
    sap.secoes["P30X50"]["Material"] = "ACO"
    assert "material ACO: sem Fy" in validar(sap)


@pytest.fixture()
def janela(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._em_segundo_plano = lambda f, fim, *a, **kw: fim(f(*a, **kw))
    faulthandler.dump_traceback_later(120, exit=True)          # travou de novo: falha em vez de ficar para sempre
    yield j
    faulthandler.cancel_dump_traceback_later()
    j.modificado = False
    j.close()


def _escolher(d):
    d.marcar(d.nomes())
    d.cb_motor.setCurrentIndex(d.cb_motor.findData("interno"))
    d._ok()
    return True


def test_analisar_modelo_de_concreto_roda_sem_travar(janela, tmp_path):
    from nucleo.projeto import Projeto
    janela._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", _concreto()))
    assert janela.rodar(_escolher)
    assert janela.proj.rodadas


def test_modelo_incompleto_sem_tela_so_no_log(janela, tmp_path):
    from nucleo.projeto import Projeto
    sap = _concreto()
    sap.restricoes.clear()
    janela._carregar(Projeto(tmp_path / "c.$2k", tmp_path / "t", sap))
    linhas = []
    janela.log = linhas.append
    assert janela.rodar(_escolher) is None
    assert any("Modelo incompleto" in x and "nenhum apoio" in x for x in linhas)
