"""Tratamento de canto dos perfis (15/dez, como os Weldments do SOLIDWORKS): meia-esquadria, topo 1/2 e folga nos
perfis 3D; ligação rígida ou rotulada (M2/M3 liberados) na análise; gravar e abrir mantém."""
import numpy as np
import pytest

from nucleo import cantos as K
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo import perfil_3d as P3


def _portico():
    """Viga W200 de (0,0,0) a (1000,0,0) e pilar W200 de (1000,0,0) a (1000,0,1000): canto em L no nó do meio."""
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    a, b, c = (MD.adicionar_no(m, *p) for p in ((0, 0, 0), (1000, 0, 0), (1000, 0, 1000)))
    f1, f2 = MD.adicionar_barra(m, a, b, sec), MD.adicionar_barra(m, b, c, sec)
    return m, (a, b, c), (f1, f2)


def _pontas(m, f, lado):
    cortes = K.planos_de_corte(m, S.esboco_do_modelo(m))
    rs, vet = P3.solido(m, f)
    ai, aj = K.cortar(rs, vet, cortes.get((f, "i")), cortes.get((f, "j")))
    return np.vstack(ai if lado == "i" else aj)


def test_meia_esquadria_topo_e_folga():
    m, (a, b, c), (f1, f2) = _portico()
    e = S.esboco_do_modelo(m)
    meia = 103.5                                                         # metade da altura do W200X26.6 (207 mm)
    K.definir(m, e, b, "esquadria")
    p = _pontas(m, f1, "j")                                              # corte a 45° do canto de fora ao de dentro: x − 1000 = −z
    assert np.allclose(p[:, 0] - 1000, -p[:, 2], atol=1e-6) and p[:, 0].max() == pytest.approx(1000 + meia, abs=0.5)
    K.definir(m, e, b, "topo1")                                          # a viga passa, o pilar apoia nela
    assert np.allclose(_pontas(m, f1, "j")[:, 0], 1000 + meia, atol=0.5)
    assert np.allclose(_pontas(m, f2, "i")[:, 2], meia, atol=0.5)
    K.definir(m, e, b, "topo2", folga=3.0)                               # o pilar passa; a viga para com folga
    assert np.allclose(_pontas(m, f2, "i")[:, 2], -meia, atol=0.5)
    assert np.allclose(_pontas(m, f1, "j")[:, 0], 1000 - meia - 3.0, atol=0.5)
    K.definir(m, e, b, "esquadria", folga=4.0)                           # folga ⟂ ao corte entre as duas peças
    d = (_pontas(m, f2, "i") - _pontas(m, f1, "j")) @ (np.array([1.0, 0, 1]) / np.sqrt(2))
    assert np.allclose(np.abs(d), 4.0, atol=1e-6)
    with pytest.raises(ValueError):
        K.definir(m, e, a, "esquadria")                                  # só uma barra chega: não é encontro


def test_rotulada_libera_so_a_barra_que_chega():
    m, (a, b, c), (f1, f2) = _portico()
    e = S.esboco_do_modelo(m)
    K.definir(m, e, b, "nenhum", ligacao="rotulada", ordem=[f1, f2])
    assert m.barras[f1]["rel_j"] == () and set(m.barras[f2]["rel_i"]) == {"M2I", "M3I"}
    K.definir(m, e, b, "nenhum", ligacao="rotulada", ordem=[f2, f1])     # outra contínua
    assert set(m.barras[f1]["rel_j"]) == {"M2J", "M3J"} and m.barras[f2]["rel_i"] == ()
    K.remover(m, e, b)
    assert m.barras[f1]["rel_j"] == () and m.barras[f2]["rel_i"] == () and not K.lista(e)


def test_gravar_e_abrir_mantem_o_canto(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, (a, b, c), (f1, f2) = _portico()
    K.definir(m, S.esboco_do_modelo(m), b, "topo2", folga=2.5, ligacao="rotulada", ordem=[f2, f1])
    arq = tmp_path / "canto.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    c2 = K.do_no(S.esboco_do_modelo(m2), b)
    assert (c2["tratamento"], c2["folga"], c2["ligacao"], c2["ordem"]) == ("topo2", 2.5, "rotulada", [f2, f1])
    assert set(m2.barras[f1]["rel_j"]) == {"M2J", "M3J"}


def test_malha_dos_perfis_sai_cortada():
    from interface.perfil_ui import malha_modelo
    m, (a, b, c), (f1, f2) = _portico()
    antes = malha_modelo(m, [f1])
    K.definir(m, S.esboco_do_modelo(m), b, "topo2")
    depois = malha_modelo(m, [f1])
    assert antes.bounds[1] == pytest.approx(1000, abs=0.5) and depois.bounds[1] == pytest.approx(896.5, abs=0.5)


from testes.test_chapas import app, j  # noqa: F401,E402


def test_botao_canto_clique_no_no_e_painel(j):
    m = j.proj.sap
    from nucleo.edicao.secoes import secao_para
    sec = secao_para(m, "W200X26.6", "A36")
    a, b, c = (MD.adicionar_no(m, *p) for p in ((0, 0, 0), (1000, 0, 0), (1000, 0, 1000)))
    f1, f2 = MD.adicionar_barra(m, a, b, sec), MD.adicionar_barra(m, b, c, sec)
    j.editor.recarregar()
    j._modelo_mudou()
    j.ac_canto.trigger()
    assert j.esb.escolhendo_canto
    assert j.esb.canto_clicado(a) is False and j.esb.escolhendo_canto       # nó com uma barra só: continua esperando
    assert j.esb.canto_clicado(b) and j.esb.canto_pm and j.canto.modo == "canto_perfil"
    pc = j.esb.pcn
    pc.cb_trat.setCurrentIndex(pc.cb_trat.findData("esquadria"))           # prévia ao vivo
    assert K.do_no(S.esboco_do_modelo(m), b)["tratamento"] == "esquadria"
    j.esb.fechar_canto()                                                    # ✗ desfaz a prévia
    assert K.do_no(S.esboco_do_modelo(m), b) is None and not j.esb.canto_pm
    j.esb.escolher_canto()
    j.esb.canto_clicado(b)
    pc.cb_trat.setCurrentIndex(pc.cb_trat.findData("topo1"))
    pc.sp_folga.setValue(2.0)
    pc.cb_ligacao.setCurrentIndex(pc.cb_ligacao.findData("rotulada"))
    j.desenhar()
    j.canto._ok()                                                           # ✓
    k = K.do_no(S.esboco_do_modelo(m), b)
    assert (k["tratamento"], k["folga"], k["ligacao"]) == ("topo1", 2.0, "rotulada") and not j.esb.canto_pm
    assert set(m.barras[f2]["rel_i"]) == {"M2I", "M3I"}
    j.desfazer()                                                            # Ctrl+Z volta a sem canto
    assert K.do_no(S.esboco_do_modelo(j.proj.sap), b) is None
