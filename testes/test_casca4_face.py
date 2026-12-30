"""Casca-4 (11): "Face da casca" na aba 7 Resultados (o usuário não achou o combo do painel Exibição: "no SOLIDWORKS dá
para ver a parte de baixo, a de cima e a do meio da casca").

- o combo fica na faixa da aba 7, só no modelo Cascas, junto do combo do painel (um muda o outro, uma escolha só);
- topo / fundo / meio mudam os valores desenhados, o cabeçalho e o título da legenda;
- × SAP2000 (erros36_sap.json, um elemento Shell-Thin com membrana + flexão): as componentes S11/S22/S12 Top e Bot
  do SAP2000 (média dos 4 nós) = as do programa no topo/fundo; o von Mises do programa é o das componentes no
  centro, igual ao von Mises das componentes médias do SAP2000 (o SVMTop/SVMBot do SAP2000 é o von Mises em cada
  nó e só depois a média — maior: 43,5 × 38,4 no tens_flex; é a diferença de onde se faz a conta, não de face)."""
import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import modelador as MD


def _vm(a, b, c):
    return float(np.sqrt(a * a - a * b + b * b + 3 * c * c))


@pytest.mark.parametrize("nome", ["tens_flex", "tens_quad", "tens_mod"])
def test_topo_e_fundo_iguais_aos_do_sap2000(nome, tmp_path):
    from testes.test_erro_tensoes_mod_area_sap import SAP, _rodar
    pj, _, r = _rodar(nome, tmp_path)
    cs = pj.cascas("DEAD", r)
    fb = 6.0 / 10.0 ** 2
    s = [float(cs[k][0]) for k in ("s11", "s22", "s12", "m11", "m22", "m12")]
    F = SAP[nome]["tensoes"]
    for face, sinal, chave in (("Top", 1, "vm_topo"), ("Bot", -1, "vm_fundo")):
        sap = [np.mean([x[f"S{c}{face}"] for x in F]) for c in ("11", "22", "12")]
        of = [s[i] + sinal * fb * s[i + 3] for i in range(3)]
        assert of == pytest.approx(sap, abs=2e-3), face
        assert float(cs[chave][0]) == pytest.approx(_vm(*sap), rel=1e-4)
    assert float(cs["vm_meio"][0]) == pytest.approx(_vm(*s[:3]), rel=1e-9)


def _laje(j):
    j.novo("plataforma")
    m = j.proj.sap
    MD.definir_secao_area(m, "CH8", "casca", "A36", 8.0)
    for c in MD.paineis_fechados(m):
        MD.adicionar_area(m, c, "CH8")
    j.editor.recarregar()
    j._modelo_mudou()


def test_face_na_aba_resultados_so_em_cascas_e_junto_do_painel(j):
    _laje(j)
    assert hasattr(j, "cb_face_res") and not j.col_face_casca.isVisibleTo(j.col_face_casca.parentWidget())
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    assert CC.em_cascas(j.proj.sap)
    assert j.col_face_casca.isVisibleTo(j.col_face_casca.parentWidget())
    assert [j.cb_face_res.itemText(k) for k in range(j.cb_face_res.count())] == \
        [j.cb_face.itemText(k) for k in range(j.cb_face.count())]
    j.cb_face_res.setCurrentText("Superior (topo)")
    assert j.cb_face.currentText() == "Superior (topo)" and j.face_casca() == "Superior (topo)"
    assert j.cfg.value("vista/face_casca") == "Superior (topo)"
    j.cb_face.setCurrentText("Meio (membrana)")
    assert j.cb_face_res.currentText() == "Meio (membrana)"
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("barras"))
    assert not j.col_face_casca.isVisibleTo(j.col_face_casca.parentWidget())


def test_face_muda_desenho_cabecalho_e_legenda(j):
    _laje(j)
    m = j.proj.sap
    rod, = analisar(j, [next(iter(m.combos))])
    cas = j.proj.cascas(rod.combo, rod)
    og = j.grafico
    vistos = {}
    for txt, chave in (("Superior (topo)", "vm_topo"), ("Inferior (fundo)", "vm_fundo"),
                       ("Meio (membrana)", "vm_meio"), ("Pior das faces", "vm")):
        j.cb_face_res.setCurrentText(txt)
        sv = j._valores_casca("Tensão de von Mises", cas, rod, -1)
        assert np.allclose(sv, og.converter(cas[chave], "tensao"))
        cab = j._desenhar(j.vista, "Tensão de von Mises", rod.combo, rod, -1)
        assert txt in cab
        tit = j._legenda_dados["titulo"]
        assert (txt in tit) == (txt != "Pior das faces"), tit
        vistos[txt] = float(np.max(sv))
    assert vistos["Meio (membrana)"] < vistos["Superior (topo)"]               # laje fletida: o meio é menor


from testes.test_simulacoes import analisar, app, j  # noqa: F401,E402
