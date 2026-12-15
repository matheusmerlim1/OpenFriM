"""Chapa (Ressalto extrudado do SOLIDWORKS, 15/dez): contorno do esboço × espessura → sólido na vista e casca na
análise, ligada às vigas ao longo de toda a borda."""
import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.esboco_modelo import esbocos as ES
from nucleo.solver import resolver_1a_ordem

XY = "Plano XY (Z = 0)"


def _esboco_ret(m, x1=2000.0, y1=2000.0, furo=None):
    e = S.esboco_do_modelo(m)
    nome = ES.novo(e, XY)
    P = [(0, 0), (x1, 0), (x1, y1), (0, y1)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), XY)
    if furo:
        (a, b), (c, d) = furo
        Q = [(a, b), (c, b), (c, d), (a, d)]
        for k in range(4):
            S.adicionar_linha(m, np.array([*Q[k], 0.0]), np.array([*Q[(k + 1) % 4], 0.0]), XY)
    ES.marcar(e, nome, XY)
    return nome


def test_chapa_cria_area_com_furo_solido_e_faces():
    m = MD.novo_modelo()
    nome = _esboco_ret(m, 1000, 600, furo=((300, 200), (500, 400)))
    c = CH.nova(m.esboco, nome, 12.5, "A36", "cego")
    novas = CH.reconstruir(m)[c["nome"]]
    assert len(novas) == 1
    a = m.areas[novas[0]]
    assert len(a["nos"]) == 4 and len(a["furos"]) == 1 and a["chapa"] == "Chapa1"
    s = m.secoes_area[a["secao"]]
    assert s["tipo"] == "casca" and s["espessura"] == 12.5
    assert CH.faixa(c) == (0.0, 12.5)
    assert CH.faixa({**c, "inverter": True}) == (-12.5, 0.0) and CH.faixa({**c, "direcao": "medio"}) == (-6.25, 6.25)
    P, F = CH.malha_solido(m, c)
    assert P[:, 2].min() == pytest.approx(0) and P[:, 2].max() == pytest.approx(12.5)
    fs = CH.faces(m, c)
    cima = next(f for f in fs if "de cima" in f["nome"])
    assert np.allclose(cima["normal"], [0, 0, 1]) and cima["origem"][2] == pytest.approx(12.5)
    assert sum("lateral" in f["nome"] for f in fs) == 4
    c["espessura"] = 20.0                                         # editar: refaz a área, troca a seção
    novas2 = CH.reconstruir(m)[c["nome"]]
    assert len(m.areas) == 1 and m.secoes_area[m.areas[novas2[0]]["secao"]]["espessura"] == 20.0


def _laje_sobre_vigas(malha):
    m = MD.novo_modelo()
    from nucleo.edicao.secoes import secao_para
    sec = secao_para(m, "W200X26.6", "A36")
    c = [MD.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (2000, 0), (2000, 2000), (0, 2000))]
    for a, b in zip(c, c[1:] + c[:1]):
        MD.adicionar_barra(m, a, b, sec)
    for k in c:
        MD.definir_apoio(m, k, (True,) * 3 + (False,) * 3)
    nome = _esboco_ret(m)
    CH.nova(m.esboco, nome, 8.0, "A36", malha=malha)
    CH.reconstruir(m)
    mod, mapa = montar_mastan(m, "DEAD")
    r = resolver_1a_ordem(mod)
    return mod, np.abs(np.array(r.desloc)[:, :3]).max()


def test_chapa_fica_ligada_as_vigas_em_toda_a_borda():
    """Antes: a chapa só se ligava onde os nós coincidiam por acaso — flecha 2,9 / 12,5 / 3,1 mm conforme a malha.
    Agora sai igual com qualquer malha, entre a placa engastada (1,35 mm) e a apoiada (4,35 mm) de Timoshenko."""
    ws = [_laje_sobre_vigas(t)[1] for t in (500, 300, 250)]
    assert max(ws) / min(ws) < 1.08
    assert 1.0 < ws[-1] < 4.6


def test_tamanho_do_elemento_por_chapa():
    n500 = len(_laje_sobre_vigas(500)[0].cascas)
    n250 = len(_laje_sobre_vigas(250)[0].cascas)
    assert n250 > 2.5 * n500


def test_gravar_e_abrir_mantem_a_chapa(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = MD.novo_modelo()
    nome = _esboco_ret(m, 1000, 600, furo=((300, 200), (500, 400)))
    c = CH.nova(m.esboco, nome, 12.5, "A36", "medio", True, "placa", None, 120.0)
    k = CH.reconstruir(m)[c["nome"]][0]
    MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", 0.002)
    arq = tmp_path / "chapa.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    c2 = CH.lista(m2.esboco)[0]
    assert {x: c2[x] for x in c} == c
    (k2, a2), = m2.areas.items()
    assert a2["chapa"] == "Chapa1" and len(a2["furos"]) == 1 and a2["malha"] == 120.0
    assert [x.q for x in m2.padroes["DEAD"].areas if x.area == k2] == [pytest.approx(0.002)]


@pytest.fixture(scope="module")
def app():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtWidgets
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def test_painel_chapa_cria_edita_e_exclui(j):
    m = j.proj.sap
    j._arvore_editar(("plano", XY))                              # Esboço1 com um retângulo
    P = [(0, 0), (1500, 0), (1500, 800), (0, 800)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), XY)
    j.ac_chapa.trigger()                                          # botão Chapa dentro do esboço: usa ele
    assert j.esb.chapa_pm and not j.esb.ativo and j.canto.modo == "chapa"
    assert j.esb.pch.lb_esboco.text() == "Esboço1" and j.esb.pch.lista.count() == 1
    j.esb.pch.sp_t.setValue(15.0)
    j.esb.pch.sp_malha.setValue(200.0)
    j.esb.pch.bt_inverter.setChecked(True)
    j.desenhar()                                                  # prévia laranja sem erro
    j.canto._ok()                                                 # ✓
    c = CH.lista(m.esboco)[0]
    assert (c["nome"], c["espessura"], c["inverter"], c["malha"]) == ("Chapa1", 15.0, True, 200.0)
    assert len(m.areas) == 1 and not j.esb.chapa_pm
    itens = [j.arvore.topLevelItem(i).data(0, 0x0100) for i in range(j.arvore.topLevelItemCount())]
    assert ("chapa", "Chapa1") in itens
    j._arvore_editar(("chapa", "Chapa1"))                         # duplo clique: editar
    assert j.esb.pch.sp_t.value() == 15.0 and "editar Chapa1" in j.esb.pch.lb_titulo.text()
    j.esb.pch.sp_t.setValue(25.0)
    j.esb.fechar_chapa()                                          # ✗ não muda nada
    assert CH.lista(m.esboco)[0]["espessura"] == 15.0
    j._arvore_editar(("chapa", "Chapa1"))
    j.esb.pch.sp_t.setValue(25.0)
    j.esb.aplicar_chapa()
    assert m.secoes_area[next(iter(m.areas.values()))["secao"]]["espessura"] == 25.0
    j._arvore_excluir(("chapa", "Chapa1"))
    assert not CH.lista(m.esboco) and not m.areas


def test_chapa_sem_contorno_fechado_avisa(j):
    j._arvore_editar(("plano", XY))
    S.adicionar_linha(j.proj.sap, np.zeros(3), np.array([1000.0, 0, 0]), XY)
    assert j.esb.abrir_chapa() is False and not j.esb.chapa_pm
