"""Abrir modelo grande rápido (17/dez: um andaime de 17 000 barras e 100 000 cargas nodais levava ~15 min para abrir):
tabelas pesadas do editor só quando a aba aparece, cargas da árvore só quando a pasta abre, caixas adiadas, barra de
progresso. Conferido por contagem (itens, caixas, abas preenchidas), não por segundos."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QComboBox  # noqa: E402

from nucleo import modelador as M  # noqa: E402
from nucleo.modelador import escrever_s2k  # noqa: E402
from testes.modelos_grandes import andaime_grande  # noqa: E402


def _grande(tmp_path, n_nodais=6000):
    m = andaime_grande(10, 3, 6, n_combos=3)
    nos = list(m.juntas)
    for k in range(n_nodais):                                  # muitas cargas nodais (como o andaime real)
        m.padroes["LIVE"].nos.append((nos[k % len(nos)], np.array([0.0, 0.0, -10.0 - k % 7, 0, 0, 0])))
    return escrever_s2k(m, tmp_path / "grande.$2k")


@pytest.fixture()
def j():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.modificado = False
    j.close()


def _caixas(t):
    return sum(isinstance(t.cellWidget(i, k), QComboBox) for i in range(t.rowCount()) for k in range(t.columnCount()))


def test_abas_pesadas_so_quando_vistas(j, tmp_path):
    j.abrir(str(_grande(tmp_path)))
    ed = j.editor
    assert {"Nós", "Barras", "Cargas"} <= set(ed._pendentes)       # nada preenchido com o painel fora da tela
    assert ed.t_cn.rowCount() == 0
    j.show()
    j.mostrar_aba("Cargas")
    QtWidgets.QApplication.processEvents()
    n = sum(len(p.nos) for p in j.proj.sap.padroes.values())
    assert "Cargas" not in ed._pendentes and ed.t_cn.rowCount() == n
    assert _caixas(ed.t_cn) == 0                                   # caixas do padrão adiadas (texto na célula)
    assert ed.t_cn.texto(0, 0) == "LIVE"
    ed.t_cn.setCurrentCell(5, 0)                                   # tabela só de consulta (22/dez): sem caixa
    assert ed.t_cn.cellWidget(5, 0) is None
    assert "Barras" in ed._pendentes                               # a aba que não apareceu continua para depois
    j.mostrar_aba("Barras")
    assert "Barras" not in ed._pendentes and ed.t_barras.rowCount() == len(j.proj.sap.barras)


def test_editar_carga_em_tabela_adiada_nao_perde_cargas(j, tmp_path):
    j.abrir(str(_grande(tmp_path, 400)))
    j.show()
    j.mostrar_aba("Cargas")
    ed = j.editor
    antes = sum(len(p.nos) for p in j.proj.sap.padroes.values())
    chave = ed._cn_chaves[3]                                       # 4ª carga nodal: duplo clique → painel de cargas
    no = j.proj.sap.padroes[chave[1]].nos[chave[2]][0]
    ed.t_cn.doubleClicked.emit(ed.t_cn.model().index(3, 0))
    assert j.cc_editando == chave
    j.pcc.campos["direcao"].setCurrentIndex(j.pcc.campos["direcao"].findData("Gravity"))
    j.pcc.campos["valor"].setValue(7.0)
    assert j.cc_aplicar(False)
    assert sum(len(p.nos) for p in j.proj.sap.padroes.values()) == antes
    assert any(n == no and F[2] == pytest.approx(-7000.0) for n, F in j.proj.sap.padroes[chave[1]].nos)


def test_modelo_pequeno_preenche_tudo_na_hora(j, tmp_path):
    from testes.modelos_grandes import portico
    j.abrir(str(escrever_s2k(portico(), tmp_path / "p.$2k")))
    assert not j.editor._pendentes and j.editor.t_barras.rowCount() == 3


def test_arvore_cria_cargas_ao_abrir_a_pasta(j, tmp_path):
    j.abrir(str(_grande(tmp_path)))
    arv = j.arvore
    n_itens = sum(1 for _ in arv._todos())
    assert n_itens < 1000                                          # antes: um item por carga nodal (> 6 000)
    g = next(it for it in arv._todos() if it.data(0, Qt.UserRole) == ("grupos_padrao", "LIVE"))   # por grupo (23/dez)
    assert g.childCount() == 1 and g.child(0).data(0, Qt.UserRole)[0] == "adiado"
    g.setExpanded(True)
    pad = j.proj.sap.padroes["LIVE"]
    n = len(pad.nos) + len(pad.barras) + len(pad.pontos)
    grupos = [g.child(i) for i in range(g.childCount())]
    assert grupos and all(c.data(0, Qt.UserRole)[0] == "grupo_carga" for c in grupos)
    assert sum(c.childCount() for c in grupos) == n                # cada carga num grupo, uma vez
    j.arvore.carregar(j.proj.sap)                                  # recarregar: a pasta aberta continua aberta
    g = arv.item_de(("grupos_padrao", "LIVE"))
    assert g.isExpanded() and sum(g.child(i).childCount() for i in range(g.childCount())) == n


def test_item_de_acha_carga_em_pasta_fechada(j, tmp_path):
    j.abrir(str(_grande(tmp_path)))
    it = j.arvore.item_de(("nodal", "LIVE", 4321))
    assert it is not None and "nó" in it.text(0).lower()


def test_barra_de_progresso_ao_abrir(j, tmp_path):
    arq = _grande(tmp_path, 500)
    j.abrir(str(arq))
    fr = [f for f, _ in j._prog.chamadas]
    etapas = [e for _, e in j._prog.chamadas]
    assert fr == sorted(fr) and fr[-1] == pytest.approx(1.0)
    assert "Lendo as tabelas" in etapas and "Montando o modelo" in etapas and "Desenhando" in etapas
    assert not j._prog.barra.isVisibleTo(j)


def test_mesmo_modelo_que_a_leitura_direta(j, tmp_path):
    """Janela.abrir (com barra) e Projeto.abrir (sem) leem o mesmo modelo."""
    from nucleo.projeto import Projeto
    arq = _grande(tmp_path, 300)
    j.abrir(str(arq))
    p = Projeto.abrir(arq)
    a, b = j.proj.sap, p.sap
    assert a.juntas.keys() == b.juntas.keys() and all(np.array_equal(a.juntas[k], b.juntas[k]) for k in a.juntas)
    assert {f: (d["i"], d["j"], d["secao"]) for f, d in a.barras.items()} == \
        {f: (d["i"], d["j"], d["secao"]) for f, d in b.barras.items()}
    assert [(j_, F.tolist()) for j_, F in a.padroes["LIVE"].nos] == [(j_, F.tolist()) for j_, F in b.padroes["LIVE"].nos]


def test_criar_janela_nao_le_o_catalogo(monkeypatch):
    """Criar a janela não lê o catálogo de perfis (lento, do SOLIDWORKS): as listas de perfis das abas Seções e
    Barras são montadas quando usadas. (Abrir um modelo pode ler, p. ex. para o contorno 3D dos perfis.)"""
    n = {"cat": 0}
    orig = M.catalogo

    def conta():
        n["cat"] += 1
        return orig()
    monkeypatch.setattr(M, "catalogo", conta)
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        assert n["cat"] == 0
        j.editor.cb_secao_nova.count()                   # usar a lista monta (lê o catálogo)
        j.editor.cb_perfil.count()
        assert n["cat"] == 2
    finally:
        j.modificado = False
        j.close()


def test_aba_barras_texto_so_ao_mostrar(j, tmp_path):
    from interface.editor_abas.tabela_modelo import TabelaModelo
    from interface.editor_abas.util import fmt
    j.abrir(str(_grande(tmp_path, 50)))
    j.show()
    j.mostrar_aba("Barras")
    t = j.editor.t_barras
    assert isinstance(t, TabelaModelo) and _caixas(t) == 0
    f = int(t.texto(4, 0))
    b = j.proj.sap.barras[f]
    L = float(np.linalg.norm(j.proj.sap.juntas[b["j"]] - j.proj.sap.juntas[b["i"]]))
    assert t.texto(4, 7) == fmt(L, 0) and t.texto(4, 3) == b["secao"]
    from interface.editor_abas.nos_barras import ROTULAS
    for i in range(0, t.rowCount(), max(t.rowCount() // 300, 1)):   # rótulas: o mesmo nome do next() antigo
        b = j.proj.sap.barras[int(t.texto(i, 0))]
        ri = next((k for k, v in ROTULAS.items() if tuple(x + "I" for x in v) == tuple(b["rel_i"])), "—")
        rj = next((k for k, v in ROTULAS.items() if tuple(x + "J" for x in v) == tuple(b["rel_j"])), "—")
        assert (t.texto(i, 4), t.texto(i, 5)) == (ri, rj)
