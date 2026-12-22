"""Regressões de QA da Análise otimizada (22/dez)."""
import pytest

from nucleo import idioma as I


@pytest.fixture()
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_secao_de_concreto_nao_finge_que_varia(app):
    """Bug: seções de concreto (sem família no catálogo) apareciam com caixa e barra de faixa ativas, mas sempre
    rodavam só o valor atual (1 valor) — controle morto e enganoso. Agora a caixa fica desligada e diz por quê."""
    from interface.otimizada_faixa import LinhaVariavel
    var = {"chave": "secao:P30X50", "tipo": "perfil", "rotulo": "Seção P30X50 (4 barras)", "grupo": "Seções",
           "atual": "P30X50", "unidade": "", "alvo": ("secao", "P30X50"), "barras": [1]}
    ln = LinhaVariavel(var)
    assert not ln.ck.isEnabled() and "concreto" in ln.ck.toolTip() and "sem perfis vizinhos" in ln.lb.text()
    aco = dict(var, chave="secao:W", atual="W310X38.7")
    assert LinhaVariavel(aco).ck.isEnabled()


@pytest.mark.parametrize("cod", ["en", "es"])
def test_fica_traduzido(cod):
    tr = I._ler(cod)
    assert not tr.t("fica 500 mm").startswith("fica ") and "fica" not in tr.t("fica P30X50 (sem perfis vizinhos)")


def test_salvar_como_cada_formato_tem_dica_traduzida(app):
    """Bug: as caixas do Salvar como (Word, SMath, PowerPoint, Excel, SAP2000, andaime) não tinham dica nem balão."""
    from interface.janela.salvar_como import FORMATOS, DialogoSalvarComo
    d = DialogoSalvarComo(None, ["word"])
    for k in FORMATOS:
        dica = d.ck[k].toolTip()
        assert dica, k
        for cod in ("en", "es"):
            assert I._ler(cod).t(dica) != dica, (cod, k)
    d.close()
