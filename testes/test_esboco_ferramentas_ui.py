"""Ferramentas do SOLIDWORKS na tela (offscreen): círculo/arcos/retângulos por cliques, construção e linha de centro,
painel Adicionar relações, cota inteligente entre duas entidades, estado de definição, aparar, deslocar, espelhar,
padrões, membro curvo."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco_rel as R  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XZ = "Plano XZ (Y = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def esb(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    e = j.esb
    e.entrar(plano=XZ)
    e.pe.sp_grade.setValue(500)
    # enquadra uma área fixa (sem modelo a câmera não sabe o tamanho)
    j.vista.camera.focal_point = (2000, 0, 1500)
    j.vista.camera.position = (2000, -40000, 1500)
    j.vista.camera.up = (0, 0, 1)
    j.vista.camera.parallel_scale = 4000
    j.vista.render()
    yield e
    j.modificado = False
    j.close()


def _cliques(e, *pts):
    for p in pts:
        e.clique(*_tela(e.j, (p[0], 0, p[1])))


def test_todas_as_ferramentas_tem_botao_e_ajuda(esb):
    from interface.esboco_ui import ACOES, FERRAMENTAS
    e = esb
    for f in FERRAMENTAS:
        e.usar(f)
        assert e.pe.bt_ferr[f].isChecked() and e.pe.lb_ajuda.text()
    assert set(e.pe.bt_acao) == set(ACOES)


def test_circulo_arco_e_retangulo_pelo_centro_por_cliques(esb):
    e = esb
    m = e.m
    e.usar("circulo")
    _cliques(e, (1000, 1000))
    assert e.pts and not m.esboco["arcos"]                       # esperando o 2º clique
    e.mover(*_tela(e.j, (1500, 0, 1000)))                        # prévia elástica não cria nada
    assert not m.esboco["arcos"]
    _cliques(e, (1500, 1000))
    c = m.esboco["arcos"][0]
    assert c["circulo"] and R.raio(c) == pytest.approx(500)
    e.usar("arco_3p")
    _cliques(e, (3000, 0), (4000, 0), (3500, 500))
    assert len(m.esboco["arcos"]) == 2
    e.usar("ret_centro")
    _cliques(e, (2000, 2500), (3000, 3000))
    assert sum(ln.get("construcao") for ln in m.esboco["linhas"]) == 2   # diagonais
    e.j.desenhar()                                               # arcos, pontos, tracejado, glifos: sem erro


def test_construcao_e_linha_de_centro_nao_viram_membro(esb):
    e = esb
    e.usar("linha_centro")
    _cliques(e, (0, 0), (0, 3000))
    e.fim_cadeia()
    ln = e.linhas[-1]
    assert ln["centro"] and ln["construcao"]
    e.pe.ck_construcao.setChecked(True)
    e.usar("linha")
    _cliques(e, (1000, 0), (2000, 0))
    e.fim_cadeia()
    assert e.linhas[-1]["construcao"] and not e.linhas[-1]["centro"]
    e.pe.ck_construcao.setChecked(False)
    e.selecionar([len(e.linhas) - 1])
    e.acao_construcao()                                          # alterna: volta a ser geometria normal
    assert not e.linhas[-1]["construcao"]


def test_painel_relacoes_mostra_so_as_que_cabem_e_aplica(esb):
    e = esb
    e.usar("linha")
    e.pe.ck_hv.setChecked(False)
    _cliques(e, (0, 0), (2000, 500))
    e.fim_cadeia()
    _cliques(e, (0, 1500), (1500, 2500))
    e.fim_cadeia()
    e.selecionar([0, 1])
    vis = {t for t, b in e.pe.rel.bt_rel.items() if not b.isHidden()}
    assert vis == set(R.relacoes_possiveis(e.m, e.refs_sel())) and "paralela" in vis and "horizontal" not in vis
    assert e.adicionar_relacao("paralela")
    a, b = e.linhas[0], e.linhas[1]
    d1, d2 = b["b"] - b["a"], a["b"] - a["a"]
    assert abs(np.cross(d1, d2)[1]) / np.linalg.norm(d1) / np.linalg.norm(d2) < 1e-6
    assert not e.adicionar_relacao("paralela")                  # já existe → recusada, sem janela modal
    assert "já existe" in e.pe.rel.lb_sel.text()
    assert e.pe.rel.lista.count() == 1
    e.pe.rel.lista.setCurrentRow(0)
    assert e.apagar_relacao() and e.pe.rel.lista.count() == 0


def test_retangulo_totalmente_definido_fica_preto(esb, monkeypatch):
    e = esb
    m = e.m
    e.usar("retangulo")
    _cliques(e, (500, 500), (2500, 1500))
    assert [r["tipo"] for r in m.esboco["relacoes"]] == ["horizontal", "vertical"] * 2
    assert e.estado()["gl"] == 4 and "Subdefinido" in e.pe.rel.lb_estado.text()
    ids = [f"L{ln['id']}" for ln in e.linhas]
    assert e.cotar_selecao([ids[0]], "comprimento", 3000)
    assert e.cotar_selecao([ids[1]], "comprimento", 1500)
    assert e.cotar_selecao(["O", ids[0] + ".a"], "distancia_h", 500)
    assert e.cotar_selecao(["O", ids[0] + ".a"], "distancia_v", 500)
    e._painel_rel()
    assert e.pe.rel.lb_estado.text() == "Totalmente definido"
    assert set(e.estado()["linhas"].values()) == {"def"}
    assert not e.cotar_selecao([ids[2]], "comprimento", 2000)    # conflito → recusada
    monkeypatch.setattr("interface.esboco_ui.QInputDialog.getDouble", lambda *a, **k: (3200.0, True))
    assert e.editar_cota(0)                                      # duplo clique na cota da lista
    assert np.linalg.norm(e.linhas[0]["b"] - e.linhas[0]["a"]) == pytest.approx(3200)


def test_cota_inteligente_entre_dois_pontos_por_cliques(esb, monkeypatch):
    e = esb
    e.usar("ponto")
    _cliques(e, (0, 2000), (1500, 2000))
    pedidos = []

    class Falso:
        def __init__(self, pai, m, refs, base):
            pedidos.append((refs, R.cotas_possiveis(m, refs)))

        def exec(self):
            return QtWidgets.QDialog.Accepted

        def tipo(self):
            return "distancia"

        def valor(self):
            return 1200.0

    monkeypatch.setattr("interface.esboco_ui.DialogoCotaSel", Falso)
    e.usar("cota")
    _cliques(e, (0, 2000))
    assert e._cota_pend and not pedidos
    _cliques(e, (1500, 2000))
    assert pedidos[0][1] == ["distancia", "distancia_h", "distancia_v"]
    P = [o["p"] for o in e.m.esboco["pontos"]]
    assert np.linalg.norm(P[1] - P[0]) == pytest.approx(1200)


def test_aparar_por_clique(esb):
    e = esb
    e.usar("linha")
    _cliques(e, (0, 1000), (4000, 1000))
    e.fim_cadeia()
    _cliques(e, (1000, 0), (1000, 2000))
    e.fim_cadeia()
    _cliques(e, (3000, 0), (3000, 2000))
    e.fim_cadeia()
    n = len(e.linhas)
    e.usar("aparar")
    _cliques(e, (2000, 1000))
    assert len(e.linhas) == n + 1                               # tirou o meio: a horizontal virou dois trechos
    assert not any(ln["a"][2] == 1000 and ln["b"][2] == 1000 and min(ln["a"][0], ln["b"][0]) < 2000 <
                   max(ln["a"][0], ln["b"][0]) for ln in e.linhas)


def test_espelhar_deslocar_padroes(esb):
    e = esb
    e.usar("linha_centro")
    _cliques(e, (2000, 0), (2000, 3000))
    e.fim_cadeia()
    e.usar("linha")
    e.pe.ck_hv.setChecked(False)
    _cliques(e, (500, 500), (1500, 1500))
    e.fim_cadeia()
    e.selecionar([0, 1])
    novas = e.acao_espelhar()
    b = R.entidade(e.m.esboco, novas[0])
    assert {round(b["a"][0]), round(b["b"][0])} == {3500, 2500}
    e.selecionar([1])
    assert len(e.acao_deslocar({"distancia": 100})) == 1
    e.selecionar([1])
    assert len(e.acao_padrao_linear({"direcao": (1, 0), "passo": 100, "n": 3})) == 2
    e.selecionar([1])
    assert len(e.acao_padrao_circular({"centro_uv": (0, 0), "n": 4, "angulo_total": 360})) == 3
    e.selecionar([1])
    assert e.acao_espelhar() is None                           # sem eixo: aviso, nada muda
    assert "Espelhar" in e.pe.rel.lb_sel.text()


def test_arco_vira_membro_curvo(esb):
    e = esb
    e.usar("arco_centro")
    _cliques(e, (0, 0), (3000, 0), (0, 3000))
    e.sair(True)
    e.abrir_membro("W250X32.7")
    e.clique(*_tela(e.j, (3000 * np.cos(np.pi / 4), 0, 3000 * np.sin(np.pi / 4))))
    assert e.sel_ext == [f"A{e.m.esboco['arcos'][0]['id']}"]
    r = e.aplicar_membro()
    assert len(r["novas"]) == 9 and e.m.esboco["arcos"][0]["perfil"] == "W250X32.7"
