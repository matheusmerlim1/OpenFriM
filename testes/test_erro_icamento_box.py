"""Regressão (24/dez): as barras do içamento (nucleo/icamento_barras) não incluíam o tubo retangular Box/Tube — a
barra ficava fora da verificação ("Formas fora do capítulo verificado") e a corrosão não era descontada da parede.
Agora o Box entra, com a parede reduzida como o tubo circular (internas: t − c; todas: t − 2c e B, H − 2c)."""
import pytest

from nucleo import icamento_criterios as C
from nucleo.edicao.secoes import secao_parametrica
from nucleo.icamento_barras import secao_corroida
from testes.test_icamento_criterios import _modelo


def _area_box(d, b, tf, tw):
    return d * b - (d - 2 * tf) * (b - 2 * tw)


def test_corrosao_da_parede_do_tubo_retangular():
    s = secao_parametrica("R", "Box", "A36", 200.0, 100.0, 6.0, 5.0)
    r = secao_corroida(s, 1.0, "internas")
    assert r["Shape"] == "Box/Tube" and (r["t3"], r["t2"], r["tf"], r["tw"]) == (200.0, 100.0, 5.0, 4.0)
    assert r["Area"] == pytest.approx(_area_box(200.0, 100.0, 5.0, 4.0), rel=1e-9)
    t = secao_corroida(s, 1.0, "todas")
    assert (t["t3"], t["t2"], t["tf"], t["tw"]) == (198.0, 98.0, 4.0, 3.0)
    assert t["Area"] == pytest.approx(_area_box(198.0, 98.0, 4.0, 3.0), rel=1e-9)
    assert t["I33"] < r["I33"] < s["I33"]
    assert secao_corroida(s, 1.0, "nenhuma") is s
    with pytest.raises(ValueError, match="consome a parede"):
        secao_corroida(s, 5.0, "internas")


def test_catalogo_com_raio_e_tabelado_viram_canto_vivo():
    s = dict(secao_parametrica("R", "Box", "A36", 140.0, 80.0, 5.4, 5.4), FromFile="Yes")
    r = secao_corroida(s, 1.0, "internas")
    assert "FromFile" not in r and r["tf"] == pytest.approx(4.4)


def test_box_entra_na_verificacao_do_icamento_com_corrosao(tmp_path):
    p, _ = _modelo(tmp_path)
    p.sap.secoes["W"] = dict(secao_parametrica("W", "Box", "A36", 250.0, 150.0, 6.3, 6.3), SectionName="W")
    p.atualizar()
    sem = C.verificar(p, dict(C.opcoes(p.sap), verificacoes=["barras"], corrosao_mm=0.0))
    com = C.verificar(p, dict(C.opcoes(p.sap), verificacoes=["barras"], corrosao_mm=1.5,
                              corrosao_faces="internas"))
    b0, b1 = sem["verificacoes"]["barras"], com["verificacoes"]["barras"]
    assert len(b0["linhas"]) == 7 and "Formas fora" not in b0["nota"]
    assert "parede dos tubos" in b1["nota"]
    assert b1["razao_max"] > b0["razao_max"] > 0                        # parede mais fina → razão maior
