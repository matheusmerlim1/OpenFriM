"""Aparar/Estender de perfil na interface (18/dez): botão só com perfil modelado, painel com os grupos do SOLIDWORKS
(textos inteiros), cliques no SÓLIDO do perfil (corpo e face-limite), prévia antes do ✓, ✓ / Recarregar / ✗, Ctrl+Z,
feature na árvore (duplo clique edita, Del exclui)."""
import numpy as np
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QCheckBox, QRadioButton

from nucleo import aparar_perfil as AP
from nucleo import esboco as S
from nucleo import modelador as MD
from testes.test_chapas import app, j  # noqa: F401


def _pilar_viga(j):
    """Pilar W200 em x = 1000 (z 0–2000) e viga W200 em z = 1000 de x = 0 a 1500 (atravessa o pilar)."""
    from nucleo.edicao.secoes import secao_para
    m = j.proj.sap
    sec = secao_para(m, "W200X26.6", "A36")
    pil = MD.adicionar_barra(m, MD.adicionar_no(m, 1000, 0, 0), MD.adicionar_no(m, 1000, 0, 2000), sec)
    viga = MD.adicionar_barra(m, MD.adicionar_no(m, 0, 0, 1000), MD.adicionar_no(m, 1500, 0, 1000), sec)
    j.editor.recarregar()
    j._modelo_mudou()
    return m, pil, viga


def _raio(j, monkeypatch, r0, r1):
    """O próximo clique na vista vira o raio r0 → r1 (o sólido é testado de verdade em nucleo.perfil_raio)."""
    monkeypatch.setattr(j.esb, "_raio", lambda x, y: [np.asarray(r0, float), np.asarray(r1, float)])


def _x_max(m, f):
    from interface.perfil_ui import malha_modelo
    return malha_modelo(m, [f]).bounds[1]


def test_botao_so_com_perfil_modelado(j):
    assert not j.ac_aparar_perfil.isEnabled() and not j.ac_canto.isEnabled()     # modelo novo, sem perfil
    m, pil, viga = _pilar_viga(j)
    assert j.ac_aparar_perfil.isEnabled() and j.ac_canto.isEnabled()
    j.marco()
    MD.remover_barra(m, pil)
    MD.remover_barra(m, viga)
    j._modelo_mudou()
    assert not j.ac_aparar_perfil.isEnabled()
    j.desfazer()
    assert j.ac_aparar_perfil.isEnabled()


def test_painel_grupos_e_textos_inteiros(j):
    _pilar_viga(j)
    j.ac_aparar_perfil.trigger()
    w = j.esb.painel_aparo()
    assert j.esb.ferr_solda == "aparar_perfil" and j.canto.modo == "soldagem" and not w.isHidden()
    assert list(w.bt_tipo) == ["fim", "esquadria", "topo1", "topo2"] and w.tipo() == "fim"
    assert all(not b.icon().isNull() and b.toolTip() for b in w.bt_tipo.values())
    j.esb.area_pfs.resize(300, 900)
    j.esb.area_pfs.show()
    for b in w.findChildren(QCheckBox) + w.findChildren(QRadioButton):
        fm = QFontMetrics(b.font())
        assert b.sizeHint().width() >= fm.horizontalAdvance(b.text()) + 16, b.text()
        assert b.width() >= fm.horizontalAdvance(b.text()), b.text()
    j.esb.cancelar_pm("solda")
    assert j.esb.ferr_solda is None and w.isHidden()


def test_cliques_no_solido_previa_ok_e_desfazer(j, monkeypatch):
    m, pil, viga = _pilar_viga(j)
    j.ac_aparar_perfil.trigger()
    _raio(j, monkeypatch, (300, 0, 3000), (300, 0, -3000))                     # de cima, no sólido da viga
    assert j.esb.clique_solda(10, 10)
    assert j.esb._fs["corpos"] == [viga]
    w = j.esb.painel_aparo()
    w.rb_plano.setChecked(True)                                                # Face/plano: a caixa Limite fica ativa
    assert w.alvo == "limite"
    _raio(j, monkeypatch, (-2000, 0, 1500), (3000, 0, 1500))                   # de lado, acima da viga: face do pilar
    assert j.esb.clique_solda(10, 10)
    pl = j.esb._fs["plano"]
    assert pl["barra"] == pil and np.allclose(pl["n"], [-1, 0, 0]) and pl["o"][0] < 1000 - 50
    assert w.lista_limite.count() == 1 and "Face de Barra" in w.lista_limite.item(0).text()
    assert _x_max(m, viga) < 1000 - 50                                         # prévia: sólido já aparado
    assert np.allclose(m.juntas[m.barras[viga]["j"]], [1500, 0, 1000])         # ... e o modelo ainda não
    j.canto._ok()                                                              # ✓
    (a,) = AP.lista(S.esboco_do_modelo(m))
    assert not a.get("_previa") and np.allclose(m.juntas[m.barras[viga]["j"]], [1000, 0, 1000])
    assert j.arvore.item_de(("aparo", a["nome"])) is not None and j.esb.ferr_solda is None
    j.desfazer()
    m = j.proj.sap
    assert not AP.lista(S.esboco_do_modelo(m)) and np.allclose(m.juntas[m.barras[viga]["j"]], [1500, 0, 1000])


def test_limite_corpos_recarregar_cancelar_e_editar_pela_arvore(j, monkeypatch):
    m, pil, viga = _pilar_viga(j)
    j.ac_aparar_perfil.trigger()
    _raio(j, monkeypatch, (300, 0, 3000), (300, 0, -3000))
    j.esb.clique_solda(10, 10)
    w = j.esb.painel_aparo()
    w.definir_alvo("limite")
    _raio(j, monkeypatch, (1000, 3000, 1800), (1000, -3000, 1800))             # o pilar (de frente)
    j.esb.clique_solda(10, 10)
    assert j.esb._fs["limites"] == [pil] and j.esb.recarregar_aceso()
    assert j.esb.recarregar()                                                  # aplica, painel continua
    e = S.esboco_do_modelo(j.proj.sap)
    (a,) = AP.lista(e)
    assert j.esb.ferr_solda == "aparar_perfil" and "editar " + a["nome"] in j.esb.pfs.lb_titulo.text()
    w.ck_folga.setChecked(True)
    w.sp_folga.setValue(4.0)
    assert j.esb.recarregar()
    (a,) = AP.lista(S.esboco_do_modelo(j.proj.sap))                           # trocou, não duplicou
    assert a["folga"] == 4.0
    j.esb.cancelar_pm("solda")                                                 # ✗: volta ao que era antes do painel
    m = j.proj.sap
    assert not AP.lista(S.esboco_do_modelo(m)) and np.allclose(m.juntas[m.barras[viga]["j"]], [1500, 0, 1000])
    # cria pelo ✓ e reabre pela árvore
    j.ac_aparar_perfil.trigger()
    _raio(j, monkeypatch, (300, 0, 3000), (300, 0, -3000))
    j.esb.clique_solda(10, 10)
    j.esb.painel_aparo().definir_alvo("limite")
    _raio(j, monkeypatch, (1000, 3000, 1800), (1000, -3000, 1800))
    j.esb.clique_solda(10, 10)
    j.esb.aplicar_solda()
    nome = AP.lista(S.esboco_do_modelo(m))[0]["nome"]
    j.arvore.carregar(m)
    it = j.arvore.item_de(("aparo", nome))
    j.arvore.itemDoubleClicked.emit(it, 0)
    w = j.esb.painel_aparo()
    assert j.esb.ferr_solda == "aparar_perfil" and j.esb._fs["corpos"] == [viga] and w.modo() == "corpos"
    w.bt_tipo["topo2"].setChecked(True)                                        # a viga passa: o pilar encosta nela
    assert _x_max(m, viga) > 1000 + 50                                         # prévia com o tipo novo
    assert [x["Tipo"] for x in AP.linhas_s2k(S.esboco_do_modelo(m))] == ["fim"]   # salvar agora grava a de antes
    j.esb.cancelar_pm("solda")                                                 # ✗ sem recarregar: feature como era
    (a,) = AP.lista(S.esboco_do_modelo(m))
    assert a["tipo"] == "fim" and _x_max(m, viga) < 1000 - 50
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("aparo", nome)))
    next(x for x in mn.actions() if x.text().startswith("Excluir")).trigger()
    assert not AP.lista(S.esboco_do_modelo(j.proj.sap))
    assert np.allclose(j.proj.sap.juntas[j.proj.sap.barras[viga]["j"]], [1500, 0, 1000])


def test_sem_previa_nao_corta_antes_do_ok(j, monkeypatch):
    m, pil, viga = _pilar_viga(j)
    j.ac_aparar_perfil.trigger()
    w = j.esb.painel_aparo()
    w.ck_previa.setChecked(False)
    _raio(j, monkeypatch, (300, 0, 3000), (300, 0, -3000))
    j.esb.clique_solda(10, 10)
    w.definir_alvo("limite")
    _raio(j, monkeypatch, (1000, 3000, 1800), (1000, -3000, 1800))
    j.esb.clique_solda(10, 10)
    assert not AP.lista(S.esboco_do_modelo(m)) and _x_max(m, viga) > 1400
    j.esb.cancelar_pm("solda")
