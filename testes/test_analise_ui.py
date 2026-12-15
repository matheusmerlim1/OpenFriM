"""Análise com várias combinações e casos L1, L2, L3… (09/dez: "ao clicar em análise, permita selecionar mais de uma
combinação e um botão para criar casos L1 L2 L3 … que são as combinações das cargas criadas")."""
import os

import pytest
from PySide6.QtCore import Qt

from nucleo import modelador as M
from nucleo.conversor_sap import Padrao, combos_analisaveis, expandir

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _m():
    m = M.novo_modelo()
    for p in ("LIVE", "VENTO"):
        m.padroes[p] = Padrao(p)
    return m


def test_combinacoes_das_cargas_com_permanente_em_todas():
    lista = M.combinacoes_das_cargas({"DEAD": 1.0, "LIVE": 1.5, "VENTO": 1.4}, sempre={"DEAD"})
    assert lista == [[("DEAD", 1.0)], [("DEAD", 1.0), ("LIVE", 1.5)], [("DEAD", 1.0), ("VENTO", 1.4)],
                     [("DEAD", 1.0), ("LIVE", 1.5), ("VENTO", 1.4)]]


def test_combinacoes_sem_permanente_nao_tem_caso_vazio():
    assert len(M.combinacoes_das_cargas({"A": 1, "B": 1, "C": 1})) == 7          # 2³ − 1
    assert M.combinacoes_das_cargas({"A": 1, "B": 0}) == [[("A", 1.0)]]         # fator zero fica de fora
    with pytest.raises(ValueError, match="casos"):
        M.combinacoes_das_cargas({f"P{k}": 1 for k in range(10)})


def test_gerar_casos_numera_substitui_e_nao_repete():
    m = _m()
    nomes = M.gerar_casos(m, {"DEAD": 1.0, "LIVE": 1.0, "VENTO": 1.0}, {"DEAD"})
    assert nomes == ["L1", "L2", "L3", "L4"]
    assert dict(expandir(m, "L4")) == {"DEAD": 1.0, "LIVE": 1.0, "VENTO": 1.0}
    assert set(nomes) <= set(combos_analisaveis(m))
    assert M.gerar_casos(m, {"DEAD": 1.2, "LIVE": 1.6}, {"DEAD"}) == ["L1", "L2"]   # substitui os L antigos
    assert set(m.combos) == {"L1", "L2"}
    m.combos["C1"] = {"tipo": "Linear Add", "aco": None, "casos": [("DEAD", 2.0)]}
    assert M.gerar_casos(m, {"DEAD": 2.0, "LIVE": 1.0}, {"DEAD"}, substituir=False) == ["L3"]   # DEAD×2 = C1
    m.combos["ENV"] = {"tipo": "Linear Add", "aco": None, "casos": [("L1", 1.0)]}    # L1 usado: fica
    M.gerar_casos(m, {"DEAD": 1.0}, ())
    assert "L1" in m.combos
    with pytest.raises(ValueError):
        M.gerar_casos(m, {"NADA": 1.0})


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j._em_segundo_plano = lambda f, fim, *a, **kw: fim(f(*a, **kw))                # sem thread no teste
    yield j
    j.modificado = False
    j.close()


def test_rodar_varias_combinacoes_de_uma_vez(j):
    m = j.proj.sap
    padroes = list(m.padroes)
    definir = M.definir_combinacao
    definir(m, "A1", [(padroes[0], 1.0)])
    definir(m, "A2", [(padroes[0], 2.0)])
    j._modelo_mudou()

    def escolher(d):
        assert {"A1", "A2"} <= set(d.nomes())
        d.marcar(["A1", "A2"])
        d.cb_motor.setCurrentIndex(d.cb_motor.findData("interno"))
        d._ok()
        return True

    assert j.rodar(escolher) == ["A1", "A2"]
    assert ("A1", "1a") in j.proj.rodadas and ("A2", "1a") in j.proj.rodadas
    d1 = abs(j.proj.rodadas[("A1", "1a")].final.desloc).max()
    d2 = abs(j.proj.rodadas[("A2", "1a")].final.desloc).max()
    assert d2 == pytest.approx(2 * d1, rel=1e-6)
    assert j.cb_combo.currentText() == "A1"


def test_nenhuma_marcada_nao_roda(j):
    def escolher(d):
        d.marcar([])
        d._ok()
        assert "ao menos" in d.lb_erro.text()
        return False
    assert j.rodar(escolher) is None and not j.proj.rodadas


def test_botao_cria_casos_L_e_ja_marca(j):
    m = j.proj.sap
    p0 = next(iter(m.padroes))
    m.padroes.setdefault("EXTRA", Padrao("EXTRA"))

    def preencher(g):
        assert set(g.usar) == set(m.padroes)
        for p in g.usar:
            g.usar[p].setChecked(True)
            g.sempre[p].setChecked(p == p0)
        g.fator["EXTRA"].setValue(1.5)
        assert "L2 = 1·" in g.lb_previa.text() and "1,5·EXTRA" in g.lb_previa.text()
        g._ok()
        return True

    def escolher(d):
        criados = d.gerar_casos(preencher)
        assert criados and all(n.startswith("L") for n in criados)
        assert set(criados) <= set(d.marcadas())
        d.cb_motor.setCurrentIndex(d.cb_motor.findData("interno"))
        d._ok()
        return True

    cs = j.rodar(escolher)
    assert cs and all(("L" in c) for c in cs) and all((c, "1a") in j.proj.rodadas for c in cs)
    assert j.arvore.item_de(("combo", cs[0])) is not None                      # já na árvore


def test_erro_numa_combinacao_nao_para_as_outras(j):
    m = j.proj.sap
    M.definir_combinacao(m, "B1", [(next(iter(m.padroes)), 1.0)])
    real = j.proj.rodar

    def rodar(c, a, mt):
        if c == "B1":
            raise RuntimeError("falhou de propósito")
        return real(c, a, mt)
    j.proj.rodar = rodar
    logs = []
    j.log = logs.append
    outra = next(c for c in j.proj.combos if c != "B1")
    j._rodaram(j._rodar_varias(["B1", outra], "1a", "interno"))
    assert any("B1: ERRO" in t for t in logs) and (outra, "1a") in j.proj.rodadas


def test_erro_em_segundo_plano_aparece_na_linha_da_tela(tmp_path, monkeypatch):
    """Regressão (16/dez): a caixa "Erro" de uma falha no trabalho era aberta na linha do trabalho e travava."""
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    from PySide6.QtCore import QThread
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import analise as A
    linhas, msgs = [], []
    monkeypatch.setattr(A.QMessageBox, "warning",
                        lambda *a: (linhas.append(QThread.currentThread() is app.thread()), msgs.append(a[-1])))
    monkeypatch.setattr(A.R, "registrar_texto", lambda *a, **k: None)
    j = Janela(fora_da_tela=True)

    def quebra():
        raise TypeError("can't multiply sequence")
    j._em_segundo_plano(quebra, lambda r: None)
    for _ in range(300):
        app.processEvents()
        if msgs and not j._threads:
            break
        QThread.msleep(10)
    assert linhas == [True] and "multiply" in msgs[0]
    assert not j._threads and j.ac_rodar.isEnabled()
    j.close()


def test_fim_em_segundo_plano_com_lambda_roda_na_linha_da_tela(tmp_path):
    """Regressão (16/dez): ao_terminar passado como função local/lambda rodava na linha do trabalho."""
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    from PySide6.QtCore import QThread
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    linhas = []
    j._em_segundo_plano(lambda x: x + 1, lambda r: linhas.append((r, QThread.currentThread() is app.thread())), 1)
    for _ in range(300):
        app.processEvents()
        if linhas and not j._threads:
            break
        QThread.msleep(10)
    assert linhas == [(2, True)] and not j._threads
    j.close()
