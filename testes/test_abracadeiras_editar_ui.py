"""Verificar abraçadeiras na interface (pedido de 17/dez): botão na aba 3, bolinhas de todas as abraçadeiras com a
contagem no alto da vista, clique na bolinha remove, clique em dois tubos adiciona, Ctrl+Z desfaz, Esc sai."""
import numpy as np
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent

from nucleo import abracadeiras_editar as AE
from nucleo import ligar_tubos as LT
from testes.test_ligar_tubos import _portico
from testes.test_simulacoes import _Clique, app, j  # noqa: F401


def _aberto(j, tmp_path):
    m, p = _portico(tmp_path)
    LT.ligar(m)
    p.salvar(tmp_path / "a.$2k")
    j.abrir(str(tmp_path / "a.$2k"))
    j.vista.ren_win.SetSize(1000, 700)
    logs = []
    j.log = lambda t, *a, **k: logs.append(str(t))
    j.camera("xz")
    return logs


def _clicar(j, p):
    j._clique_tela(_Clique(*j._na_tela(p)), None)


def test_botao_na_aba_do_andaime(j):
    assert j.ac_verificar_abrac.text() == "Verificar abraçadeiras"
    assert "remove" in j.ac_verificar_abrac.toolTip() or "remove" in j.ac_verificar_abrac.statusTip()


def test_modo_mostra_todas_com_contagem(j, tmp_path):
    logs = _aberto(j, tmp_path)
    assert j.verificar_abracadeiras() is True
    assert "abrac_edit" in j.vista.actors and "abrac_edit_feat" not in j.vista.actors
    assert j._cab_atual.startswith("Verificar abraçadeiras: 2 (2 editáveis)")
    assert any("2 abraçadeira(s) no modelo" in t for t in logs)
    P = [a["ponto"] for a in j.abrac_lista()]
    assert np.allclose(j._tela_pontos(P), [j._na_tela(q) for q in P], atol=0.5)    # mesma conta do VTK
    j.verificar_abracadeiras()                                                     # botão de novo: sai
    assert not j.abrac_edit and "abrac_edit" not in j.vista.actors


def test_clique_remove_e_dois_tubos_adicionam_ctrl_z_desfaz(j, tmp_path):
    logs = _aberto(j, tmp_path)
    j.verificar_abracadeiras()
    m = j.proj.sap
    alvo = next(a for a in j.abrac_lista() if a["ponto"][0] < 1000)
    _clicar(j, alvo["ponto"])
    assert alvo["ligacao"] not in j.proj.sap.barras and len(j.abrac_lista()) == 1
    assert j._cab_atual.startswith("Verificar abraçadeiras: 1 ")
    j.desfazer()                                                                   # Ctrl+Z
    assert alvo["ligacao"] in j.proj.sap.barras and len(j.abrac_lista()) == 2
    _clicar(j, alvo["ponto"])
    _clicar(j, (0, 0, 800))                                                        # montante
    assert j._abrac_pend is not None and "abrac_edit_pend" in j.vista.actors
    assert "1º tubo escolhido" in j._cab_atual
    _clicar(j, (1500, 48.3, 2000))                                                 # travessa
    m = j.proj.sap
    novas = [x for x in AE.lista(m) if x["ponto"][0] < 1000]
    assert len(novas) == 1 and novas[0]["ligacao"] is not None and j._abrac_pend is None
    assert any("abraçadeira adicionada" in t and "48.3 mm" in t for t in logs)


def test_esc_cancela_tubo_e_sai(j, tmp_path):
    _aberto(j, tmp_path)
    j.verificar_abracadeiras()
    _clicar(j, (0, 0, 800))
    assert j._abrac_pend is not None
    esc = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
    j.keyPressEvent(esc)
    assert j._abrac_pend is None and j.abrac_edit
    j.keyPressEvent(esc)
    assert not j.abrac_edit


def test_clique_longe_nao_e_usado_e_sem_modo_nada_muda(j, tmp_path):
    _aberto(j, tmp_path)
    n = len(j.proj.sap.barras)
    assert not j.clique_abrac_edit(5, 5)                                           # sem modo: não usa o clique
    j.verificar_abracadeiras()
    assert not j.clique_abrac_edit(5, 5)                                           # longe de tudo: a vista gira
    assert len(j.proj.sap.barras) == n


def test_tema_escuro_desenha(j, tmp_path):
    _aberto(j, tmp_path)
    j.definir_tema("escuro")
    try:
        j.verificar_abracadeiras()
        assert "abrac_edit" in j.vista.actors and j._cab_atual.startswith("Verificar abraçadeiras")
    finally:
        j.definir_tema("claro")                       # o tema fica salvo: não contaminar os testes seguintes


def test_seta_do_analisar_abracadeiras_abre_o_mesmo_modo(j, tmp_path):
    """Uma ferramenta só: a seta do Analisar abraçadeiras (aba Resultados) tem o Verificar abraçadeiras."""
    from interface.janela.abracadeiras import MODOS_ABRAC, menu_abracadeiras
    _aberto(j, tmp_path)
    itens = menu_abracadeiras(j, lambda ic, t, f, d: (t, f))
    assert len(itens) == len(MODOS_ABRAC) + 1 and itens[-1][0].startswith("Verificar abraçadeiras")
    itens[-1][1]()
    assert j.abrac_edit and "abrac_edit" in j.vista.actors
