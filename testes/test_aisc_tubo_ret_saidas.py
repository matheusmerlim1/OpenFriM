"""Tubo retangular (Box/Tube) nas saídas do programa: passo a passo da flambagem com os mesmos números da
verificação, ficha do SAP2000 com a parcela de torção (H3-6), detalhes da barra, memória, normas que verificam o
Box/Tube (só AISC 360 e DNV), aviso da conferência e sugestão de perfil do diagnóstico."""
import pytest

from testes import bateria_sap_box as B
from testes import test_simulacoes as _sim

app = _sim.app                                       # fixture da aplicação Qt (offscreen)

NORMAS_BOX = ("AISC 360-16", "AISC 360-22", "DNV-OS-C101 (LRFD)")


class Doc:
    """Documento mínimo (par/eq/tabela) que guarda o texto."""

    def __init__(self):
        self.txt = []

    def par(self, t, **_):
        self.txt.append(t)

    def eq(self, t, s=""):
        self.txt.append(t + s)

    def tabela(self, titulo, cab, linhas):
        self.txt.append(titulo + " " + " ".join(" ".join(map(str, linha)) for linha in linhas))

    def tudo(self):
        return "\n".join(self.txt)


@pytest.fixture(scope="module")
def pj(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = tmp_path_factory.mktemp("box")
    return Projeto.abrir(escrever_s2k(B.torcao_varias(), pasta / "m.$2k"), pasta / "t")


def _res(pj, norma="AISC 360-16", metodo=None):
    from nucleo.normas import NORMAS
    return pj.verificar_aisc("1a", motor="interno", combos=["C1"], norma=norma,
                             metodo=metodo or NORMAS[norma]["metodos"][0])


@pytest.mark.parametrize("norma", NORMAS_BOX)
def test_passo_a_passo_igual_a_verificacao(pj, norma):
    from nucleo import passo_a_passo as PP
    res = _res(pj, norma)
    assert set(res) == {1, 2, 3, 4}
    for f, r in res.items():
        doc = Doc()
        out = PP.flambagem(doc, pj, f, r)
        d = r["detalhes"]
        assert (out["Pc_c"] if d["Pr"] < 0 else out["Pc_t"]) == pytest.approx(abs(d["Pc"]))
        assert out["Mcx"] == pytest.approx(d["Mcx"]) and out["Mcy"] == pytest.approx(d["Mcy"])
        assert out["Tc"] == pytest.approx(d["Tc"]) and "F7" in doc.tudo() and "T.c = F.cr*C" in doc.tudo()


def test_ficha_detalhes_e_memoria_com_h3_6(pj):
    from nucleo import passo_a_passo as PP
    from nucleo.detalhes_verificacao import parcelas_norma
    from nucleo.memoria_calculo.detalhes import detalhe_barra
    from nucleo.passo.base import ficha_sap
    res = _res(pj)
    for f, r in res.items():
        assert r["eq"] == "H3-6", f                    # as 4 barras têm Tr > 0,2·Tc
        pc = parcelas_norma(r, PP._sec(pj, f)[3])
        assert sum(t["valor"] for t in pc["termos"]) == pytest.approx(r["razao"])
        assert "H3-6" in pc["formula"] and any("Tubo retangular" in n for n in pc["notas"])
        doc = Doc()
        ficha_sap(doc, pj, f, r)
        assert "Cortante + torção" in doc.tudo()
        doc = Doc()
        detalhe_barra(doc, pj, f, r)
        assert "(H3-6)" in doc.tudo() and "T.c = " in doc.tudo()


def test_so_aisc_e_dnv_verificam_o_tubo_retangular(pj):
    """NBR 8800 não verifica o tubo retangular; AISC ASD 89 / API desde a erros-13 (asd89_formas, como o SAP2000)."""
    assert _res(pj, "NBR 8800:2008") == {}
    assert all(r["eq"].startswith(("H1", "H2")) for r in _res(pj, "AISC ASD 1989").values())
    rl = _res(pj, "AISC 360-16", "LRFD")
    ra = _res(pj, "AISC 360-16", "ASD")
    assert all(rl[f]["razao"] < ra[f]["razao"] for f in ra)


def test_conferencia_nao_avisa_tubo_retangular():
    from nucleo.sap.conferencia import _conferir_modelo
    avisos = []
    _conferir_modelo(B.torcao_varias(), avisos.append)
    assert not any("SEM verificação" in a for a in avisos)
    m = B.torcao_varias()
    m.secoes["A"]["Shape"] = "General"              # erros-33: o T passou a ser verificado (AISC 360)
    _conferir_modelo(m, avisos.append)
    assert any("SEM verificação" in a and "General" in a for a in avisos)


def test_diagnostico_sugere_tubo_retangular_do_catalogo(pj, monkeypatch):
    """Barra de tubo retangular que não passa: o próximo perfil da mesma família (catálogo com forma "Box")."""
    from nucleo import diagnostico_sugestoes as SG
    from nucleo.edicao import secoes
    from testes.bateria_sap_modelos_r25 import tubo_ret
    fam = "TUBO TESTE"
    cat = {}
    for n, dims in (("TR 200x100x4", (200.0, 100.0, 4.0)), ("TR 250x150x8", (250.0, 150.0, 8.0))):
        s = tubo_ret(n, *dims)
        cat[n] = {"familia": fam, "forma": "Box", "A": s["Area"], "d": dims[0], "bf": dims[1],
                  "secao": {k: v for k, v in s.items() if k not in ("SectionName", "Material")}}
    monkeypatch.setattr(secoes, "catalogo", lambda: cat)
    pj.sap.secoes["A"]["SectionName"] = "TR 200x100x4"
    SG._CANDS.clear()
    try:
        r = _res(pj)[1]
        assert r["razao"] > 1
        sug = SG.proximo_perfil(pj, 1, r)
        assert sug is not None and sug["perfil"] == "TR 250x150x8" and sug["razao"] <= 1
    finally:
        pj.sap.secoes["A"]["SectionName"] = "A"
        SG._CANDS.clear()


def test_secao_parametrica_box_igual_a_do_sap2000():
    """Seção paramétrica "Box": as propriedades de canto vivo que o SAP2000 calcula (as da bateria)."""
    from nucleo.edicao.secoes import secao_parametrica
    from testes.bateria_sap_modelos_r25 import tubo_ret
    s, ref = secao_parametrica("T", "Box", "A36", 200.0, 100.0, 6.3, 6.3), tubo_ret("T", 200.0, 100.0, 6.3)
    for k in ("Area", "I33", "I22", "TorsConst", "AS2", "AS3", "Z33", "Z22"):
        assert s[k] == pytest.approx(ref[k]), k
    assert s["Shape"] == "Box/Tube" and s["S33Top"] == pytest.approx(ref["S33"])
    with pytest.raises(ValueError):
        secao_parametrica("T", "Box", "A36", 10.0, 100.0, 6.0, 6.0)


def test_aba_secoes_cria_tubo_retangular_parametrico(app):
    from interface.editor import EditorModelo
    from nucleo import modelador as M
    e = EditorModelo()
    e.definir_modelo(M.novo_modelo())
    e.e_sec_nome.setText("TR")
    e.cb_forma.setCurrentText("Box")
    for k, v in (("d", "150"), ("bf", "100"), ("tf", "5"), ("tw", "5")):
        e.e_dim[k].setText(v)
    e._secao_parametrica()
    assert e.m.secoes["TR"]["Shape"] == "Box/Tube" and e.m.secoes["TR"]["Area"] == pytest.approx(150 * 100 - 140 * 90)
