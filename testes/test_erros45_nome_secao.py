"""Erros 45 (2): nome de seção NOVA com aspas/;/|/só número (Editar perfil, Pilar/Viga de concreto).

Antes os dois diálogos aceitavam qualquer nome (só o Renomear da árvore conferia): 'TUBO 2" A' ia para o .$2k
entre aspas, e ao reabrir a seção virava "TUBO 2" — as barras ficavam com uma seção que não existe."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nucleo import modelador as M  # noqa: E402
from nucleo.renomear import motivo_nome  # noqa: E402

RUINS = ('TUBO 2" A', "V;1", "A|B", "300", "x" * 81, "A\tB")


def test_motivo_nome():
    assert all(motivo_nome(n) for n in RUINS)
    assert not motivo_nome("TUBO 2 pol A") and not motivo_nome("P30X50-C30")


def test_aspas_no_arquivo_voltam_iguais(tmp_path):
    """Era o motivo da recusa (o leitor não sabia onde terminava um texto entre aspas com aspas dentro); desde o
    erros-46 a aspa de dentro vai dobrada ("") e o nome volta igual — o teste afirmava o defeito e falhava."""
    from nucleo.edicao.exportar_sap_tabelas import _linha
    from nucleo.leitor_s2k import ler_tabelas
    arq = tmp_path / "x.$2k"
    arq.write_text('TABLE:  "X"\n' + _linha(Frame=1, AnalSect='TUBO 2" A') + "\n", encoding="utf-8")
    assert ler_tabelas(arq)["X"][0]["AnalSect"] == 'TUBO 2" A'


def test_concreto_criar_recusa_nome_novo_ruim():
    from nucleo.concreto import armadura as AR, materiais as MA, secoes as SC
    from nucleo.conversor_sap import ModeloSAP
    m = ModeloSAP(*[{} for _ in range(9)])
    mat = MA.garantir_concreto(m, 30)
    with pytest.raises(ValueError, match="aspas"):
        SC.criar(m, 'V 20"', "Rectangular", 200, 400, mat, AR.padrao("viga"))
    assert SC.criar(m, "V20X40", "Rectangular", 200, 400, mat, AR.padrao("viga")) == "V20X40"


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_editar_perfil_recusa_aspas(app):
    from interface.perfil_editar_ui import editar_perfil
    nome = "W250X32.7"
    d = editar_perfil(None, M.secao_catalogo(nome, "A36"), nome, "A36", M.catalogo()[nome], exec_=False)
    d.ed_nome.setText('VIGA 10" A')
    d._ok()
    assert d.resultado is None and "aspas" in d.lb_erro.text()
    d.ed_nome.setText("VIGA 10 pol A")
    d._ok()
    assert d.resultado[0] == "VIGA 10 pol A"


def test_dialogo_concreto_nao_fecha_com_nome_ruim(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from interface.concreto_ui import DialogoSecaoConcreto
    from nucleo.concreto import materiais as MA
    from nucleo.conversor_sap import ModeloSAP
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a[-1]))
    m = ModeloSAP(*[{} for _ in range(9)])
    MA.garantir_concreto(m, 30)
    d = DialogoSecaoConcreto(None, m, "pilar")
    d.ed_nome.setText("P;1")
    d.accept()
    assert avisos and "ponto e vírgula" in avisos[0] and d.result() != d.DialogCode.Accepted
    d.ed_nome.setText("P1")
    d.accept()
    assert d.result() == d.DialogCode.Accepted
