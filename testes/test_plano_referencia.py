"""Plano de referência como no SOLIDWORKS e excluir plano (pedido de 10/dez: "permita excluir um plano. ao clicar
em algum dos planos já fixados e clicar no botão plano ele tem que se referenciar por esse plano… as relações de
plano aparecem na esquerda e o novo plano é mostrado na imagem")."""
import os

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo.esboco_modelo import plano_ref as PR
from nucleo.sap.modelo_sap import ModeloSAP

XY, XZ, YZ = PR.BASES


def _modelo():
    m = ModeloSAP(*[{} for _ in range(9)])
    m.juntas = {1: np.array([0.0, 0.0, 0.0]), 2: np.array([1000.0, 0.0, 0.0]), 3: np.array([0.0, 1000.0, 0.0]),
                4: np.array([0.0, 0.0, 2000.0]), 5: np.array([500.0, 300.0, 700.0])}
    return m


def _pl(nome):
    return {"tipo": "plano", "nome": nome}


def test_distancia_de_um_plano_e_varios_planos():
    m = _modelo()
    ps, msg = PR.resolver(m, [{"ref": _pl(XY), "rel": "distancia", "valor": 2500.0}])
    assert msg == "Totalmente definido" and len(ps) == 1 and ps[0].nome == "Plano 1"
    assert np.allclose(ps[0].origem, [0, 0, 2500]) and np.allclose(ps[0].normal, [0, 0, 1])
    ps, _ = PR.resolver(m, [{"ref": _pl(XZ), "rel": "distancia", "valor": 1000.0, "inverter": True, "n": 3}])
    assert [p.nome for p in ps] == ["Plano 1", "Plano 2", "Plano 3"]
    assert [round(abs(p.distancia(np.zeros(3))), 6) for p in ps] == [1000.0, 2000.0, 3000.0]
    assert all(p.origem[1] > 0 for p in ps)                                   # normal do XZ = −Y; invertido → +Y


def test_paralelo_por_um_no_e_plano_medio():
    m = _modelo()
    ps, _ = PR.resolver(m, [{"ref": _pl(XY), "rel": "paralelo"}, {"ref": {"tipo": "no", "id": 5}}])
    assert abs(ps[0].distancia(m.juntas[5])) < 1e-9 and np.allclose(ps[0].normal, [0, 0, 1])
    S.esboco_do_modelo(m)["planos"].append(S.plano_base("XY", 3000.0))
    ps, _ = PR.resolver(m, [{"ref": _pl(XY), "rel": "medio"}, {"ref": _pl("Plano XY (Z = 3000)")}])
    assert np.isclose(ps[0].origem[2], 1500.0)


def test_perpendicular_e_angulo_por_dois_nos():
    m = _modelo()
    itens = [{"ref": _pl(XY), "rel": "perpendicular"}, {"ref": {"tipo": "no", "id": 1}}, {"ref": {"tipo": "no", "id": 2}}]
    ps, _ = PR.resolver(m, itens)
    assert abs(ps[0].normal @ np.array([0, 0, 1])) < 1e-9                       # ⟂ ao XY
    assert all(abs(ps[0].distancia(m.juntas[k])) < 1e-9 for k in (1, 2))      # contém a reta 1–2
    itens[0] = {"ref": _pl(XY), "rel": "angulo", "valor": 30.0}
    ps, _ = PR.resolver(m, itens)
    assert np.isclose(np.degrees(np.arccos(abs(ps[0].normal @ [0, 0, 1]))), 30.0)
    assert all(abs(ps[0].distancia(m.juntas[k])) < 1e-9 for k in (1, 2))


def test_tres_nos_linha_e_ponto_e_perpendicular_a_linha():
    m = _modelo()
    ps, _ = PR.resolver(m, [{"ref": {"tipo": "no", "id": k}} for k in (1, 2, 4)])
    assert np.allclose(np.abs(ps[0].normal), [0, 1, 0])
    ln = S.nova_linha(S.esboco_do_modelo(m), [0, 0, 0], [0, 0, 3000], XZ)
    ps, _ = PR.resolver(m, [{"ref": {"tipo": "linha", "id": ln["id"]}}, {"ref": {"tipo": "no", "id": 3}}])
    assert np.allclose(np.abs(ps[0].normal), [1, 0, 0])
    ps, _ = PR.resolver(m, [{"ref": {"tipo": "linha", "id": ln["id"]}, "rel": "perpendicular"},
                            {"ref": {"tipo": "no", "id": 5}}])
    assert np.allclose(np.abs(ps[0].normal), [0, 0, 1]) and np.isclose(ps[0].origem[2], 700.0)


def test_mensagens_quando_falta_ou_nao_define():
    m = _modelo()
    assert PR.resolver(m, [])[1].startswith("Selecione")
    assert PR.resolver(m, [{"ref": _pl(XY), "rel": "paralelo"}])[1].startswith("Faltam")
    ps, msg = PR.resolver(m, [{"ref": {"tipo": "no", "id": k}} for k in (1, 2, 1)])
    assert ps == [] and "não definem" in msg
    ps, msg = PR.resolver(m, [{"ref": _pl("Plano 9")}])
    assert ps == [] and "não existe" in msg


def test_inverter_normal_e_nome():
    m = _modelo()
    ps, _ = PR.resolver(m, [{"ref": _pl(XY), "rel": "distancia", "valor": 100.0}], inverter_normal=True, nome="Topo")
    assert ps[0].nome == "Topo" and np.allclose(ps[0].normal, [0, 0, -1])


def test_excluir_plano_com_e_sem_o_esboco():
    m = _modelo()
    e = S.esboco_do_modelo(m)
    e["planos"].append(S.plano_base("XY", 3000.0))
    e["planos"].append(S.plano_base("XY", 0.0))                       # duplicado do XY (o "(2)" da árvore)
    e["planos"][-1].nome = "Plano XY (Z = 0) (2)"
    S.nova_linha(e, [100, 100, 3000], [1000, 200, 3000], "Plano XY (Z = 3000)")   # fora dos planos da origem
    S.nova_linha(e, [0, 0, 0], [1000, 0, 0], "Plano XY (Z = 0) (2)")
    with pytest.raises(ValueError):
        PR.excluir_plano(m, XY)
    assert PR.entidades_orfas(m, "Plano XY (Z = 0) (2)")["linhas"] == []      # a linha também está no XY
    PR.excluir_plano(m, "Plano XY (Z = 0) (2)")
    assert len(e["linhas"]) == 2 and e["linhas"][1]["plano"] == XY
    r = PR.excluir_plano(m, "Plano XY (Z = 3000)", com_entidades=False)
    assert r["linhas"] == 0 and len(e["linhas"]) == 2 and e["linhas"][0]["plano"] == "Esboço 3D"
    e["planos"].append(S.plano_base("XY", 3000.0))
    e["linhas"][0]["plano"] = "Plano XY (Z = 3000)"
    r = PR.excluir_plano(m, "Plano XY (Z = 3000)")
    assert r["linhas"] == 1 and len(e["linhas"]) == 1 and [p.nome for p in e["planos"]] == []


# ---- janela ------------------------------------------------------------------------------------------------------
@pytest.fixture()
def j(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def test_plano_marcado_na_arvore_vira_1a_referencia_com_previa(j):
    j.arvore.escolheu.emit(("plano", XZ))                       # clicou no plano na árvore
    j.esb.abrir_plano_pm()                                       # botão Plano
    e, p = j.esb, j.esb.pmp
    assert e.criando_plano and j.pilha.currentWidget() is e.area_pmp and j.canto.modo == "plano_pm"
    assert p.refs[0].campo.text() == XZ and p.refs[0].rel() == "distancia"
    assert "Totalmente definido" in p.lb_msg.text() and len(e.previa_planos) == 1      # prévia na vista
    p.refs[0].sp_valor.setValue(2500.0)
    assert np.isclose(abs(e.previa_planos[0].origem[1]), 2500.0)
    p.refs[0].sp_n.setValue(2)
    assert len(e.previa_planos) == 2
    novos = e.aplicar_plano_pm()
    assert [q.nome for q in novos] == ["Plano 1", "Plano 2"] and not e.criando_plano
    assert {"Plano 1", "Plano 2"} <= {q.nome for q in S.planos_do_modelo(j.proj.sap)}
    assert j.arvore.item_de(("plano", "Plano 1")) is not None
    j.desfazer()
    assert "Plano 1" not in {q.nome for q in S.planos_do_modelo(j.proj.sap)}


def test_referencias_pela_arvore_e_cancelar(j):
    j.esb.abrir_plano_pm()
    p = j.esb.pmp
    assert p.lb_msg.text().startswith("Selecione")
    j.arvore.escolheu.emit(("plano", XY))
    p.refs[0].bt_rel["paralelo"].setChecked(True)
    assert p.lb_msg.text().startswith("Faltam") and p.ativo == 1
    j.esb.fechar_plano_pm()
    assert not j.esb.criando_plano and j.canto.modo is None and j.pilha.currentIndex() == 0


def test_excluir_plano_pela_arvore_e_desfazer(j, monkeypatch):
    from interface.esboco import plano_pm
    avisos = []
    monkeypatch.setattr(plano_pm.QMessageBox, "information", lambda *a, **k: avisos.append(a[2]))
    S.esboco_do_modelo(j.proj.sap)["planos"].append(S.plano_base("XY", 3000.0))
    j.arvore.carregar(j.proj.sap)
    assert j.esb.excluir_plano("Plano XY (Z = 3000)", com_entidades=True) is not None
    assert "Plano XY (Z = 3000)" not in {q.nome for q in S.planos_do_modelo(j.proj.sap)}
    assert j.arvore.item_de(("plano", "Plano XY (Z = 3000)")) is None
    j.desfazer()
    assert "Plano XY (Z = 3000)" in {q.nome for q in S.planos_do_modelo(j.proj.sap)}
    assert j.esb.excluir_plano(XY) is None and "não podem ser excluídos" in avisos[0]   # base: só avisa
    assert XY in {q.nome for q in S.planos_do_modelo(j.proj.sap)}
