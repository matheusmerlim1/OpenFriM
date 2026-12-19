"""Incluir tubo › "Nova feature" (19/dez): o tubo incluído cria a feature Tubos-N (tipo "tubos" do nucleo.trelica3d,
parâmetros = a lista de tubos incluídos, "extras"), que aparece na árvore, recebe mais tubos (escolhida como destino),
é editada/renomeada/apagada como as outras, grava e relê no .$2k, vai para o SOLIDWORKS (membros por seção) e o
Ctrl+Z desfaz. Núcleo e interface, sem texto cortado."""
import pytest

from nucleo import abracadeiras as AB
from nucleo import esboco as S
from nucleo import trelica3d as T3
from testes.test_andaime_coordenadas import _incluir, _modelo_andaime
from testes.test_andaime_ui import _barra, _cliques
from testes.test_chapas import app, j  # noqa: F401

A, B = (0, 0, 2000), (2500, 1200, 2000)                                   # cantos do topo do andaime de teste
C, D = (0, 0, 1000), (0, 1200, 1000)


def _tubos(m):
    return [t for t in T3.lista(S.esboco_do_modelo(m)) if t["tipo"] == T3.TUBOS]


# ---- núcleo ----------------------------------------------------------------------------------------------------------
def test_nova_feature_criada_com_o_tubo_e_recebe_mais():
    m, anda = _modelo_andaime()
    n = len(anda["barras"])
    assert T3.incluir_tubo(m, A, B, "planta", nova_feature=True) == "Tubos-1"
    (t,) = _tubos(m)
    assert t["extras"] == [["0_0_2000/2500_1200_2000", "planta"]] and not t["ajustes"] and not t["linhas"]
    assert len(t["barras"]) == 1 and T3.da_barra(m, t["barras"][0]) is t and len(anda["barras"]) == n
    assert m.barras[t["barras"][0]]["secao"] == "TUBO 48.3x3.2" and not t["rotuladas"] and not t["afastados"]
    assert T3.incluir_tubo(m, C, D, "travessa", 2, 60.3, 3.9, nome="Tubos-1") == "Tubos-1"   # mais um, outra seção
    assert len(t["barras"]) == 2 and t["ajustes"] == {"0_0_1000/0_1200_1000": [2, 60.3, 3.9]}
    assert m.barras[_barra(m, C, D)]["secao"].startswith("TUBO") and "60.3" in m.barras[_barra(m, C, D)]["secao"]
    assert T3.incluir_tubo(m, (0, 0, 500), (0, 0, 800), nova_feature=True) == "Tubos-2"
    assert [x["nome"] for x in _tubos(m)] == ["Tubos-1", "Tubos-2"]
    with pytest.raises(ValueError):                                          # seção inválida: nada é criado
        T3.incluir_tubo(m, A, B, D=1.0, tw=5.0, nova_feature=True)
    assert len(_tubos(m)) == 2


def test_refazer_editar_renomear_remover_e_apagar():
    from nucleo.renomear import renomear
    m, _ = _modelo_andaime()
    T3.incluir_tubo(m, A, B, "planta", nova_feature=True)
    T3.incluir_tubo(m, C, D, "travessa", nome="Tubos-1")
    t = _tubos(m)[0]
    T3.gerar(m, t)                                                           # refazer: os mesmos tubos
    assert len(t["barras"]) == 2
    T3.editar(m, "Tubos-1", material=t["material"])
    assert len(t["barras"]) == 2
    assert "Tubos-1" in renomear(m, ("trelica", "Tubos-1"), "Travessas") and t["nome"] == "Travessas"
    T3.remover_tubos(m, [_barra(m, C, D)])                                   # tira um: a feature fica com o outro
    assert len(t["barras"]) == 1 and len(t["extras"]) == 1
    T3.remover_tubos(m, list(t["barras"]))                                   # tira o último: a feature sai
    assert not _tubos(m)
    T3.incluir_tubo(m, A, B, nova_feature=True)
    nb = len(m.barras)
    T3.apagar(m, "Tubos-1")
    assert not _tubos(m) and len(m.barras) == nb - 1


def test_grava_e_rele_no_s2k_e_vai_para_o_solidworks(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.modelador import escrever_s2k
    from nucleo.sw_gravar import planejar
    m, _ = _modelo_andaime()
    T3.incluir_tubo(m, A, B, "planta", nova_feature=True)
    T3.incluir_tubo(m, C, D, "travessa", 2, 60.3, 3.9, nome="Tubos-1")
    arq = tmp_path / "m.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    (t2,) = _tubos(m2)
    t = _tubos(m)[0]
    assert (t2["nome"], t2["extras"], t2["ajustes"], t2["rotuladas"]) == (t["nome"], t["extras"], t["ajustes"], False)
    assert sorted(m2.barras[f]["secao"] for f in t2["barras"]) == sorted(m.barras[f]["secao"] for f in t["barras"])
    T3.gerar(m2, t2)                                                         # relido, refaz igual
    assert len(t2["barras"]) == 2
    T3.incluir_tubo(m2, (0, 0, 500), (0, 0, 800), nome="Tubos-1")            # e recebe mais tubos
    assert len(t2["barras"]) == 3
    plano = planejar(m)                                                      # SOLIDWORKS: membros por seção, como
    gravadas = {f for fs in plano["barras"].values() for f in fs}           # as barras do Andaime
    assert set(t["barras"]) <= gravadas


def test_abracadeiras_e_modelo_antigo():
    m, anda = _modelo_andaime()
    antes = len(AB.abracadeiras(m))
    T3.incluir_tubo(m, A, B, "planta", solta=True)                          # tubo solto entra nas abraçadeiras…
    soltas = len(AB.abracadeiras(m))
    m2, _ = _modelo_andaime()
    T3.incluir_tubo(m2, A, B, "planta", nova_feature=True)                  # …e na feature Tubos também
    assert "tubos" in AB.FEATURES and len(AB.abracadeiras(m2)) == soltas >= antes
    (r,) = T3.linhas_s2k(S.esboco_do_modelo(_modelo_andaime()[0]))          # arquivo sem Tubos: lido igual
    (lido,) = T3.ler_s2k([r])
    assert lido["tipo"] == "andaime" and lido["rotuladas"] and lido["extras"] == []


# ---- interface -------------------------------------------------------------------------------------------------------
def test_interface_nova_feature_arvore_destino_e_desfazer(j, monkeypatch):
    m = j.proj.sap
    t, pfs = _incluir(j, monkeypatch)
    cb = pfs.campos["destino"]
    assert [cb.itemData(k) for k in range(cb.count())] == ["auto", "Andaime-1", "nova", "solta"]
    pfs.definir("destino", "nova")
    pfs.definir("ponto_a", "0; 0; 2000")
    pfs.definir("ponto_b", "2500; 1200; 2000")
    from interface.esboco.recarregar_aplicar import _solda
    assert _solda(j.esb)                                                     # Recarregar: cria e continua aberto
    (tb,) = _tubos(m)
    assert tb["nome"] == "Tubos-1" and len(tb["barras"]) == 1
    assert cb.currentData() == "Tubos-1"                                     # os próximos vão para ela
    assert [cb.itemData(k) for k in range(cb.count())] == ["auto", "Andaime-1", "Tubos-1", "nova", "solta"]
    nomes = [j.arvore.topLevelItem(k).data(0, 256) for k in range(j.arvore.topLevelItemCount())]
    assert ("trelica", "Tubos-1") in [tuple(x) for x in nomes if x]          # na árvore, como as outras
    pfs.definir("ponto_a", "0; 0; 1000")
    pfs.definir("ponto_b", "0; 1200; 1000")
    pfs.definir("papel", "travessa")
    assert j.esb.aplicar_solda()
    tb = _tubos(j.proj.sap)[0]
    assert len(tb["barras"]) == 2 and len(_tubos(j.proj.sap)) == 1
    j.desfazer()                                                             # o 2º tubo sai
    assert len(_tubos(j.proj.sap)[0]["barras"]) == 1
    j.desfazer()                                                             # a feature sai
    assert not _tubos(j.proj.sap)


def test_interface_abrir_pela_arvore_ou_clique_e_excluir(j, monkeypatch):
    m = j.proj.sap
    t, pfs = _incluir(j, monkeypatch)
    pfs.definir("destino", "nova")
    pfs.definir("ponto_a", "0; 0; 2000")
    pfs.definir("ponto_b", "2500; 1200; 2000")
    assert j.esb.aplicar_solda()                                             # ✓ fecha
    (tb,) = _tubos(m)
    j._arvore_editar(("trelica", "Tubos-1"))                                 # duplo clique na árvore
    assert j.esb.ferr_solda == "incluir_tubo" and j.esb.pfs.campos["destino"].currentData() == "Tubos-1"
    assert "Editando Tubos-1" in j.esb.pfs.lb_sel.text()
    j.esb.fechar_solda()
    j.ac_trelica.trigger()                                                   # outra ferramenta, clique num tubo dela
    _cliques(j, monkeypatch, [], [tb["barras"][0]])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == "incluir_tubo" and j.esb.pfs.campos["destino"].currentData() == "Tubos-1"
    j.esb.fechar_solda()
    n = len(m.barras)
    j._arvore_excluir(("trelica", "Tubos-1"))                                # Del: sai com as barras
    assert not _tubos(j.proj.sap) and len(j.proj.sap.barras) == n - 1
    j.desfazer()
    assert len(_tubos(j.proj.sap)) == 1


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_sem_texto_cortado(j, monkeypatch, tema):
    from PySide6.QtWidgets import QApplication
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        _incluir(j, monkeypatch)
        QApplication.processEvents()
        cb = j.esb.pfs.campos["destino"]
        cb.setCurrentIndex(cb.findData("nova"))
        QApplication.processEvents()
        fm = cb.fontMetrics()
        assert cb.isVisible() and cb.width() >= 60
        largura = max(fm.horizontalAdvance(cb.itemText(k)) for k in range(cb.count()))
        assert max(cb.view().minimumWidth(), cb.width()) >= largura         # a lista aberta mostra o texto inteiro
        assert cb.width() - 24 >= fm.horizontalAdvance(cb.currentText())    # "Nova feature (Tubos-N)" inteiro
        assert cb.toolTip() == cb.currentText()
        lb = j.esb.pfs.lb_sel
        j.esb.editar_tubos({"nome": "Tubos-1"})
        QApplication.processEvents()
        assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1
    finally:
        j.definir_tema(antes)
