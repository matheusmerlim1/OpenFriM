"""Recarregar (Ctrl+B) nos outros PropertyManagers: Membro estrutural, Chapa / Área, Plano, Esboço (com o Furo),
Corte/Chanfro, Treliça e as ferramentas de tubo — apagado ao abrir, aceso depois de uma alteração, aplica sem fechar,
de novo não duplica, ✓ depois só fecha, ✗ depois volta ao que era antes do painel abrir."""
import numpy as np

from nucleo import chapas as CH
from nucleo import esboco as S
from testes.test_andaime_ui import _cliques
from testes.test_chapas import XY, _esboco_ret, app, j  # noqa: F401
from testes.test_furo_hole_wizard import _chapa_com_furo


def test_membro_recarregar_cria_continua_e_x_desfaz(j):
    m = j.proj.sap
    S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (0, 0, 3000))
    esb = j.esb
    esb.abrir_membro()
    bt = esb.pmb.bt_recarregar
    assert not bt.isEnabled()
    esb._membro_sel([0])                                                     # linha clicada: acende
    assert bt.isEnabled()
    bt.click()
    assert esb.membro and len(m.barras) == 1 and esb.sel == [0] and not bt.isEnabled()
    esb.pmb.sp_ang.setValue(90.0)
    assert bt.isEnabled() and esb.recarregar()
    (f,) = m.barras                                                          # trocou, não duplicou
    assert m.barras[f].get("ang") == 90.0
    j.canto._x()
    assert not esb.membro and not j.proj.sap.barras


def test_membro_ok_depois_de_recarregar_um_passo_no_desfazer(j):
    m = j.proj.sap
    S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (3000, 0, 0))
    esb = j.esb
    n = len(esb.historico)
    esb.abrir_membro()
    esb._membro_sel([0])
    assert esb.recarregar() and esb.recarregar()
    assert esb.aplicar_membro() and not esb.membro and len(m.barras) == 1
    assert len(esb.historico) == n + 1
    j.desfazer()
    assert not j.proj.sap.barras


def test_chapa_recarregar_edita_a_mesma(j):
    m = j.proj.sap
    _esboco_ret(m, 1000, 600)
    esb = j.esb
    assert esb.abrir_chapa() and not esb.pch.bt_recarregar.isEnabled()
    esb.pch.sp_t.setValue(12.0)
    assert esb.pch.bt_recarregar.isEnabled() and esb.recarregar()
    (c,) = CH.lista(S.esboco_do_modelo(m))
    assert c["espessura"] == 12.0 and esb.chapa_pm and esb._chapa_def["nome"] == c["nome"] and "editar" in esb.pch.lb_titulo.text()
    esb.pch.mudou.emit()
    assert esb.recarregar() and len(CH.lista(S.esboco_do_modelo(m))) == 1
    assert esb.aplicar_chapa() == c["nome"] and not esb.chapa_pm
    assert len(CH.lista(S.esboco_do_modelo(m))) == 1


def test_chapa_x_depois_de_recarregar(j):
    m = j.proj.sap
    _esboco_ret(m, 1000, 600)
    j.esb.abrir_chapa()
    j.esb.pch.mudou.emit()
    assert j.esb.recarregar() and CH.lista(S.esboco_do_modelo(m))
    j.esb.pch.cancelar.emit()
    assert not j.esb.chapa_pm and not CH.lista(S.esboco_do_modelo(j.proj.sap))
    assert not any(a.get("chapa") for a in j.proj.sap.areas.values())


def _planos(j):
    return [q.nome for q in S.esboco_do_modelo(j.proj.sap)["planos"]]


def test_plano_recarregar_refaz_o_mesmo_e_x_tira(j):
    j.arvore.escolheu.emit(("plano", XY))
    esb = j.esb
    esb.abrir_plano_pm()
    p = esb.pmp
    assert not p.bt_recarregar.isEnabled()
    p.refs[0].sp_valor.setValue(1200.0)
    assert p.bt_recarregar.isEnabled() and esb.recarregar()
    assert _planos(j) == ["Plano 1"] and esb.criando_plano and [q.nome for q in esb.previa_planos] == ["Plano 1"]
    p.refs[0].sp_valor.setValue(2000.0)
    assert esb.recarregar() and _planos(j) == ["Plano 1"]
    assert np.isclose(abs(S.esboco_do_modelo(j.proj.sap)["planos"][0].origem[2]), 2000.0)
    j.canto._x()
    assert not esb.criando_plano and _planos(j) == []


def test_plano_ok_depois_de_recarregar(j):
    j.arvore.escolheu.emit(("plano", XY))
    j.esb.abrir_plano_pm()
    j.esb.pmp.refs[0].sp_valor.setValue(1500.0)
    assert j.esb.recarregar()
    novos = j.esb.aplicar_plano_pm()
    assert [q.nome for q in novos] == ["Plano 1"] and _planos(j) == ["Plano 1"] and not j.esb.criando_plano


def test_esboco_recarrega_sem_sair_e_x_descarta(j):
    m = j.proj.sap
    esb = j.esb
    esb.entrar(plano=XY, ferramenta="selecionar")
    assert esb.ativo and not esb.pe.bt_recarregar.isEnabled()
    esb.marco()                                                              # uma operação do esboço
    S.adicionar_linha(m, np.array([0.0, 0.0, 0.0]), np.array([1000.0, 0.0, 0.0]), XY)
    assert esb.pe.bt_recarregar.isEnabled()
    esb.pe.recarregar.emit()
    assert esb.ativo and not esb.pe.bt_recarregar.isEnabled() and j.canto.modo == "esboco"
    j.canto._x()                                                             # ✗ do esboço: descarta como sempre
    assert not esb.ativo and not S.esboco_do_modelo(j.proj.sap)["linhas"]


def test_furo_recarregar_grava_o_furo_sem_sair_do_esboco(j, monkeypatch):
    m = _chapa_com_furo(j, monkeypatch)
    esb = j.esb
    assert esb.ativo and esb.furo_ativo and not esb.pe.bt_recarregar.isEnabled()   # o esboço do furo abre apagado
    monkeypatch.setattr(esb, "_tela", lambda P: np.array([np.asarray(q, float)[:2] for q in P]))
    esb.pe.ck_grade.setChecked(False)
    esb.clique(200.0, 150.0)                                                 # um furo
    assert esb.recarregar() and esb.ativo
    c = CH.lista(m.esboco)[0]
    assert [fe["nome"] for fe in c["furos_esboco"]] == ["Furo1"] and esb.furo_ativo["nome"] == "Furo1"
    assert any(a.get("furos") for a in m.areas.values() if a.get("chapa"))       # a chapa já furada no modelo
    assert esb.recarregar()
    j.canto._ok()
    assert [fe["nome"] for fe in CH.lista(m.esboco)[0]["furos_esboco"]] == ["Furo1"]    # um furo só


def test_chanfro_recarregar_de_novo_troca_nao_repete(j):
    m = j.proj.sap
    CH.nova(m.esboco, _esboco_ret(m, 1000, 600), 10.0, "A36")
    CH.reconstruir(m)
    c = CH.lista(m.esboco)[0]
    j.esb._raio = lambda x, y: [np.array([5.0, 595.0, 900.0]), np.array([5.0, 595.0, -900.0])]
    j.ac_chanfro.trigger()
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("d", 30.0)
    assert j.esb.recarregar() and c["chanfros"] == [[0.0, 600.0, 0.0, 30.0]]
    j.esb.pfs.definir("d", 40.0)
    assert j.esb.recarregar() and c["chanfros"] == [[0.0, 600.0, 0.0, 40.0]]
    assert len(j.esb.volume_removido()) == 0 and j.esb.chapa_prevista()["chanfros"] == [[0.0, 600.0, 0.0, 40.0]]
    j.canto._ok()
    assert c["chanfros"] == [[0.0, 600.0, 0.0, 40.0]] and j.esb.ferr_solda is None


def test_trelica_e_remover_tubo(j, monkeypatch):
    m = j.proj.sap
    S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (6000, 0, 0))
    j.ac_trelica.trigger()
    _cliques(j, monkeypatch, [0])
    assert j.esb.clique_trelica(0, 0) and j.esb.recarregar()
    (t,) = S.esboco_do_modelo(m)["trelicas"]
    assert j.esb._fs["editar"] == t["nome"]
    j.esb.pfs.definir("tubos", 4)
    assert j.esb.recarregar() and len(S.esboco_do_modelo(m)["trelicas"]) == 1
    j.esb.aplicar_solda()
    n = len(m.barras)
    j.ac_remover_tubo.trigger()
    _cliques(j, monkeypatch, [], [t["barras"][0]])
    assert j.esb.clique_trelica(0, 0) and j.esb.recarregar_aceso()
    assert j.esb.recarregar() and len(m.barras) < n and not j.esb._fs and j.esb.ferr_solda == "remover_tubo"
    assert not j.esb.pfs.bt_recarregar.isEnabled()
    j.esb.cancelar_pm()
    assert len(j.proj.sap.barras) == n                                       # ✗ volta o tubo
