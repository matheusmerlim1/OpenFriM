"""Bolinha de canto durante o Membro estrutural (22/dez, como o SOLIDWORKS): com o painel aberto, cada encontro das
linhas do membro ganha uma bolinha; clicar abre o popup de canto (o mesmo do botão Canto); a escolha vale na prévia e
o ✓ grava em e["cantos"] — o mesmo dado do botão Canto e da árvore, nos dois sentidos; o padrão do grupo vale nos
cantos sem escolha; Ctrl+Z volta."""
import numpy as np

from nucleo import cantos as K
from nucleo import esboco as S
from nucleo.esboco_modelo import membro_grupos as MG
from testes.test_chapas import app, j  # noqa: F401

XZ = "Plano XZ (Y = 0)"
U = [((0, 0, 0), (0, 0, 1000)), ((0, 0, 1000), (1000, 0, 1000)), ((1000, 0, 1000), (1000, 0, 0))]
C1, C2 = (0.0, 0.0, 1000.0), (1000.0, 0.0, 1000.0)
PIX = {C1: (200.0, 450.0), C2: (600.0, 450.0)}


def _abrir(j, monkeypatch):
    m = j.proj.sap
    for a, b in U:
        S.adicionar_linha(m, np.array(a, float), np.array(b, float), XZ)
    j.editor.recarregar()
    j._modelo_mudou()
    j.vista.resize(800, 600)
    monkeypatch.setattr(j.esb, "_tela", lambda P: np.array([PIX.get(MG.chave_ponto(p), (-999.0, -999.0))
                                                             for p in P], float).reshape(-1, 2))
    j.esb.abrir_membro("W200X26.6", modo="linhas")
    j.esb._membro_sel([0, 1, 2])
    return m, j.esb, j.esb.pmb


def _canto_coberto(j) -> bool:
    """A prévia tem ponto no canto de fora, em cima (x = −103,5, z = 1103,5): a viga passa por cima do pilar."""
    j.desenhar()
    P = np.asarray(j.vista.renderer.actors["previa_perfil"].mapper.dataset.points)
    return bool(((P[:, 0] < -100) & (P[:, 2] > 1100)).any())


def test_bolinhas_nos_encontros_com_o_painel_aberto(j, monkeypatch):
    m, esb, pm = _abrir(j, monkeypatch)
    assert [MG.chave_ponto(p) for p, _ in esb.bolinhas_membro()] == [C1, C2]
    j.desenhar()
    assert "membro_bolas" in j.vista.renderer.actors
    esb._membro_sel([0])                                          # uma linha só: sem encontro, sem bolinha
    j.desenhar()
    assert not esb.bolinhas_membro() and "membro_bolas" not in j.vista.renderer.actors
    esb.gr_novo()                                                 # encontro entre grupos diferentes também tem
    esb._membro_sel([1])
    assert [MG.chave_ponto(p) for p, _ in esb.bolinhas_membro()] == [C1]
    esb.cancelar_pm("membro")
    j.desenhar()
    assert not esb.bolinhas_membro() and "membro_bolas" not in j.vista.renderer.actors


def test_clicar_na_bolinha_topo2_previa_ok_e_botao_canto(j, monkeypatch):
    m, esb, pm = _abrir(j, monkeypatch)
    assert not _canto_coberto(j)                                  # sem canto: perfis até o nó
    esb.clique(10, 10)                                            # longe: não abre
    assert getattr(esb, "_pc_membro", None) is None or esb._pc_membro.isHidden()
    esb.clique(*PIX[C1])                                          # clique na bolinha (o handler da vista)
    pc = esb._pc_membro
    assert not pc.isHidden() and pc.tratamento() == "nenhum" and pc.parentWidget() is j.vista
    assert "membro_bola_ativa" in j.vista.renderer.actors
    pc.bt_tipo["topo2"].click()                                   # prévia: a viga (2ª) passa, o pilar encurta
    assert esb._cantos_membro[C1]["tratamento"] == "topo2"
    assert _canto_coberto(j)                                      # a viga (2ª) passa e cobre o pilar
    pc.bt_ok.click()
    assert pc.isHidden() and len(m.barras) == 0                   # ainda não gravou no modelo
    n_hist = len(esb.historico)
    esb.aplicar_membro()
    e = S.esboco_do_modelo(m)
    no = MG.no_em(m, C1)
    c = K.do_no(e, no)
    assert c["tratamento"] == "topo2" and not c.get("auto")
    assert [MG.barra_da_linha_no(m, e["linhas"][k], no) for k in (0, 1)] == c["ordem"]
    j.ac_canto.trigger()                                          # botão Canto: a mesma escolha
    assert esb.escolher_canto(no) and esb.popup_canto().tratamento() == "topo2"
    esb.sair_canto()
    j.arvore.carregar(m)
    assert j.arvore.item_de(("canto", no)) is not None and "Topo 2" in j.arvore.item_de(("canto", no)).text(0)
    j.desfazer()                                                  # Ctrl+Z: sem barras e sem o canto
    assert len(esb.historico) == n_hist and not j.proj.sap.barras and not K.lista(S.esboco_do_modelo(j.proj.sap))


def test_padrao_do_grupo_e_escolha_do_botao_canto_aparece_na_bolinha(j, monkeypatch):
    m, esb, pm = _abrir(j, monkeypatch)
    pm.ck_canto.setChecked(True)
    pm.bt_canto_tipo["esquadria"].click()
    pm.sp_g1.setValue(2.0)
    esb.aplicar_membro()
    e = S.esboco_do_modelo(m)
    n1, n2 = MG.no_em(m, C1), MG.no_em(m, C2)
    for no in (n1, n2):                                           # padrão do grupo nos dois cantos (auto)
        c = K.do_no(e, no)
        assert (c["tratamento"], c["folga"], c.get("auto")) == ("esquadria", 2.0, True)
    K.definir(m, e, n2, "topo1")                                  # botão Canto muda um deles (específico)
    j.arvore.carregar(m)
    it = next(i for i in j.arvore._todos() if "Grupo1" in i.text(0))
    j.arvore.itemDoubleClicked.emit(it, 0)                        # editar o membro pela árvore
    assert esb.membro and pm.ck_canto.isChecked() and pm.sp_g1.value() == 2.0
    esb.clique(*PIX[C2])
    assert esb._pc_membro.tratamento() == "topo1"                 # a bolinha mostra o que o botão Canto fez
    esb._pc_membro.bt_x.click()
    pm.bt_canto_tipo["topo2"].click()                             # padrão novo: só o canto "auto" acompanha
    esb.aplicar_membro()
    assert K.do_no(e, n1)["tratamento"] == "topo2" and K.do_no(e, n2)["tratamento"] == "topo1"


def test_popup_cancelar_volta_a_previa(j, monkeypatch):
    m, esb, pm = _abrir(j, monkeypatch)
    esb.clique(*PIX[C2])
    esb._pc_membro.bt_tipo["topo1"].click()
    assert esb._cantos_membro[C2]["tratamento"] == "topo1"
    esb._pc_membro.bt_x.click()
    assert C2 not in esb._cantos_membro and esb._pc_membro.isHidden()
    esb.cancelar_pm("membro")
    assert not m.barras
