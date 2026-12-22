"""Pedidos de 19/dez (demonstração de 18/dez): Incluir tubo por coordenada X; Y; Z digitada (ou "X, Y, Z" colado) e
com a feature de destino escolhida; campos de comprimento das ferramentas de andaime com decimais (vírgula ou ponto);
botão "Membro por coordenadas" na faixa (abre a caixa da aba Barras). Núcleo e interface, sem texto cortado."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo.unidades_texto import ponto_mm
from testes.test_andaime_ui import _andaime, _barra, _cliques, _no
from testes.test_chapas import app, j  # noqa: F401


# ---- núcleo ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("txt, p", [("1000, 0, 2500", (1000, 0, 2500)), ("1000,5, 0, 2,5", (1000.5, 0, 2.5)),
                                    ("1000;0;2500", (1000, 0, 2500)), ("1000\t-50\t2500", (1000, -50, 2500)),
                                    ("1000 0 2500", (1000, 0, 2500)), ("1000,0,2500", (1000, 0, 2500)),
                                    ("(1m; -0,5m; 2500.5)", (1000, -500, 2500.5)), ("[1.5, 2, 3]", (1.5, 2, 3))])
def test_ponto_digitado(txt, p):
    assert ponto_mm(txt) == pytest.approx(p)


@pytest.mark.parametrize("txt", ["", "1,2", "1; 2", "a, b, c", "1;2;3;4"])
def test_ponto_invalido(txt):
    with pytest.raises(ValueError):
        ponto_mm(txt)


def _modelo_andaime():
    from nucleo import modelador as M
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    ret = [(0, 0, 0), (2500, 0, 0), (2500, 1200, 0), (0, 1200, 0)]
    for k in range(4):
        S.nova_linha(e, ret[k], ret[(k + 1) % 4])
    t = T3.nova(m, "andaime", [e["linhas"][0]["id"]], altura=2000.0, nivel=2000.0, afastados=False)
    return m, t


def test_incluir_tubo_solto_ou_na_feature_escolhida():
    m, t = _modelo_andaime()
    n = len(t["barras"])
    a, b = (0, 0, 2000), (2500, 1200, 2000)                                    # cantos do andaime (nós dele)
    assert T3.incluir_tubo(m, a, b, "planta", solta=True) is None           # escolhido "fora das features"
    assert len(t["barras"]) == n and not t["extras"]
    assert m.barras[_barra(m, a, b)]["secao"].startswith("TUBO")
    assert T3.incluir_tubo(m, (0, 0, 1000), (0, 1200, 1000), "travessa", nome=t["nome"]) == t["nome"]
    assert t["extras"] == [["0_0_1000/0_1200_1000", "travessa"]]
    with pytest.raises(ValueError, match="não existe"):
        T3.incluir_tubo(m, a, b, nome="Andaime-9")
    with pytest.raises(ValueError, match="coincidem"):
        T3.incluir_tubo(m, a, a)


def test_valor_decimal_grava_e_le_no_s2k_e_arquivo_antigo_inteiro():
    m, t = _modelo_andaime()
    T3.editar(m, t["nome"], vao_c=1250.5, nivel=1999.5)
    (r,) = T3.linhas_s2k(S.esboco_do_modelo(m))
    (lido,) = T3.ler_s2k([r])
    assert lido["vao_c"] == 1250.5 and lido["nivel"] == 1999.5
    antigo = dict(r, Vao_c="2500", Nivel="2000")                             # .$2k de antes: mm inteiros
    (lido,) = T3.ler_s2k([antigo])
    assert lido["vao_c"] == 2500.0 and lido["nivel"] == 2000.0


# ---- interface: Incluir tubo -----------------------------------------------------------------------------------------
def _incluir(j, monkeypatch):
    t = _andaime(j, monkeypatch)
    j.ac_incluir_tubo.trigger()
    return t, j.esb.pfs


def test_incluir_tubo_digitando_as_coordenadas(j, monkeypatch):
    t, pfs = _incluir(j, monkeypatch)
    assert {"destino", "ponto_a", "ponto_b"} <= set(pfs.campos)
    cb = pfs.campos["destino"]
    assert [cb.itemData(k) for k in range(cb.count())] == ["auto", "Andaime-1", "nova", "solta"]   # nova: Tubos-N
    n = len(t["barras"])
    pfs.definir("ponto_a", "0; 0; 2000")
    pfs.definir("ponto_b", "2500, 1200, 2000")                                # "X, Y, Z" colado
    assert len(j.esb._fs["pontos"]) == 2 and pfs.lb_sel.text() == "(0; 0; 2000) → (2500; 1200; 2000)"
    assert "tubo_novo" in j.vista.renderer.actors                             # a prévia aparece com o digitado
    pfs.definir("papel", "planta")
    assert j.esb.aplicar_solda()
    assert len(t["barras"]) == n + 1 and t["extras"][-1][1] == "planta"
    j.desfazer()
    assert not S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["extras"]


def test_incluir_tubo_clique_preenche_e_campo_invalido_fica_vermelho(j, monkeypatch):
    m = j.proj.sap
    _incluir(j, monkeypatch)
    pfs = j.esb.pfs
    n0 = _no(m, (0, 0, 2000))
    _cliques(j, monkeypatch, [], [n0])
    j.esb.clique_tubo(0, 0)
    assert pfs.campos["ponto_a"].text() == "0; 0; 2000" and pfs.campos["ponto_b"].text() == ""
    assert pfs.lb_sel.text() == f"nó {n0}"
    pfs.definir("ponto_b", "2500; 1200; 2000")                                # o clicado continua "nó N"
    assert pfs.lb_sel.text() == f"nó {n0} → (2500; 1200; 2000)"
    pfs.definir("ponto_b", "2500; abc")
    assert "c62828" in pfs.campos["ponto_b"].styleSheet() and "X, Y, Z" in pfs.campos["ponto_b"].toolTip()
    assert len(j.esb._fs["pontos"]) == 2                                      # o erro não apaga a ponta
    pfs.definir("ponto_b", "")
    assert len(j.esb._fs["pontos"]) == 1 and pfs.campos["ponto_b"].styleSheet() == ""


def test_incluir_tubo_destino_solto_e_campos_limpos_no_recarregar(j, monkeypatch):
    m = j.proj.sap
    t, pfs = _incluir(j, monkeypatch)
    n = len(t["barras"])
    pfs.definir("destino", "solta")
    pfs.definir("ponto_a", "0; 0; 2000")
    pfs.definir("ponto_b", "2500; 1200; 2000")
    from interface.esboco.recarregar_aplicar import _solda
    assert _solda(j.esb)                                                     # Recarregar: aplica e fica aberto
    assert len(t["barras"]) == n and not t["extras"]
    f = _barra(m, (0, 0, 2000), (2500, 1200, 2000))
    assert T3.da_barra(m, f) is None and m.barras[f]["secao"].startswith("TUBO")
    assert pfs.campos["ponto_a"].text() == "" and not j.esb._fs.get("pontos")


# ---- interface: decimais nos campos de comprimento ------------------------------------------------------------------
MODOS = ("trelica", "torre", "andaime", "envolve", "plataforma", "mao", "pegaviga", "contrav", "incluir_tubo")


@pytest.mark.parametrize("modo", MODOS)
def test_campos_em_mm_aceitam_decimal_e_contagens_continuam_inteiras(j, modo):
    from interface.spin_unidades import SpinComprimento
    j.esb.iniciar_solda(modo)
    cs = j.esb.pfs.campos
    mm = {k: w for k, w in cs.items() if hasattr(w, "suffix") and w.suffix().strip() == "mm"}
    assert mm
    for k, w in mm.items():
        assert isinstance(w, SpinComprimento) and w.decimals() >= 1, k
    for k in ("tubos", "montantes", "plat_n_t", "mf_qtd", "pv_n"):
        if k in cs:
            assert cs[k].decimals() == 0, k


def test_vao_maximo_com_virgula_ou_ponto(j, monkeypatch):
    t = _andaime(j, monkeypatch)
    j.ac_trelica.trigger()
    _cliques(j, monkeypatch, [], [t["barras"][0]])
    j.esb.clique_trelica(0, 0)                                                 # abre a feature para editar
    w = j.esb.pfs.campos["vao_c"]
    for txt, v in (("1250,5", 1250.5), ("1250.5", 1250.5), ("1,25m", 1250.0)):
        w.lineEdit().setText(txt)
        w.interpretText()
        assert w.value() == pytest.approx(v), txt
    j.esb.pfs.definir("vao_c", 1250.5)
    j.esb.aplicar_solda()
    assert S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["vao_c"] == 1250.5


# ---- interface: Membro por coordenadas -------------------------------------------------------------------------------
def test_membro_por_coordenadas_pela_faixa(j):
    m = j.proj.sap
    bt = j.cm.paginas["2 Perfil"].botoes["Membro por coordenadas"]
    from interface import dica_animada as DA
    assert DA.chave_de(bt) == "generico:tabela"                              # não a cena do Membro estrutural
    j.ac_membro_coord.trigger()
    ed = j.editor
    assert j.edicao_modelo_aberta() == "Barras"                              # painel da esquerda (22/dez)
    assert ed.paineis["Barras"].isAncestorOf(ed.cx_barra_nova)
    ed.e_p1[0].setText("0, 0, 0")
    ed.e_p1[0].editingFinished.emit()                                        # colado num campo: vai para os três
    assert [e.text() for e in ed.e_p1] == ["0", "0", "0"]
    ed.e_p2[0].setText("1000; 0; 2500,5")                                    # sem sair do campo: o botão espalha
    ed.cb_secao_nova.setCurrentText("W150X29.8")
    n = len(m.barras)
    ed._nova_barra()
    assert len(m.barras) == n + 1
    f = max(m.barras)
    assert np.allclose(m.juntas[m.barras[f]["j"]], (1000, 0, 2500.5)) and m.barras[f]["secao"] == "W150X29.8"
    assert [e.text() for e in ed.e_p1] == ["1000", "0", "2500,5"]            # a próxima começa onde esta acabou
    j.desfazer()
    assert len(j.proj.sap.barras) == n


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_sem_texto_cortado(j, monkeypatch, tema):
    from PySide6.QtWidgets import QApplication, QLabel
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        _incluir(j, monkeypatch)
        QApplication.processEvents()
        pfs = j.esb.pfs
        for lb in pfs.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
                assert lb.height() >= lb.heightForWidth(lb.width()) - 1 if lb.wordWrap() else True, lb.text()
        for k in ("destino", "ponto_a", "ponto_b"):
            w = pfs.campos[k]
            assert w.isVisible() and w.width() >= 60, k
        assert pfs.minimumSizeHint().width() < 520
        j.cm.mostrar("2 Perfil")
        QApplication.processEvents()
        bt = j.cm.paginas["2 Perfil"].botoes["Membro por coordenadas"]
        assert bt.text() == "Membro por\ncoordenadas"                        # 2 linhas, nada de "Membro…nadas"
        assert bt.minimumSizeHint().width() >= bt.fontMetrics().horizontalAdvance("coordenadas")
    finally:
        j.definir_tema(antes)
