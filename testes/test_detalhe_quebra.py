"""Vista interrompida para conjuntos separados (nucleo/detalhe/quebra): dois patamares a 6,8 m um do outro saem
maiores (escala maior que sem a quebra), com as linhas de interrupção nas ortogonais e as cotas com a medida real;
modelos ligados não mudam; a prancha geral fica inteira."""
import pytest

from nucleo.detalhe import estado as E, folha as FO, projecao as P, quebra as Q
from testes.detalhe_modelos import portico
from testes.detalhe_modelos_tipicos import dois_patamares, galpao


def test_detecta_o_vao():
    g, qs = Q.aplicar(P.geo3d(dois_patamares(6800.0)))
    assert len(qs) == 1 and qs[0].eixo == 0
    assert qs[0].g1 - qs[0].g0 == pytest.approx(6800.0)
    assert g.xj[:, 0].max() < 1500 + 6800 + 1500 - 6000                      # encurtado
    for m in (portico(), galpao(), dois_patamares(800.0)):
        assert Q.calcular(P.geo3d(m)) == []


def test_escala_maior_e_cotas_reais():
    m = dois_patamares(6800.0)
    d = FO.gerar(m, E.novo(), pref={})
    fr = next(v for fo in d.folhas for v in fo.vistas if v.nome == "frontal" and not fo.tipo == "geral")
    assert fr.geo.quebras and fr.escala <= 50                                 # sem a quebra: 1:75
    textos = {c["texto"] for c in fr.cotas}
    assert "9800" in textos and "6800" in textos                              # total e vão reais
    from nucleo.detalhe import primitivas as PR
    k = next(i for i, fo in enumerate(d.folhas) if fr in fo.vistas)
    g = next(g for g in PR.grupos(d, k) if g.id == "vista:" + fr.id)
    assert sum(1 for p in g.prims if p[0] in ("ls", "le")) >= 4               # eixos, contorno e 2 linhas onduladas
    geral = [v for fo in d.folhas if fo.tipo == "geral" for v in fo.vistas]
    assert geral and not any(v.geo.quebras for v in geral)


def test_cota_do_usuario_no_no_deslocado():
    m = dois_patamares(6800.0)
    nos = sorted(m.juntas, key=lambda n: tuple(m.juntas[n]))
    a, b = nos[0], nos[-1]
    est = E.novo()
    d = FO.gerar(m, est, pref={})
    fr = next(v for fo in d.folhas for v in fo.vistas if v.nome == "frontal")
    est["cotas_usuario"].append({"id": 1, "vista": fr.id, "tipo": "lin", "nos": [a, b], "modo": "h"})
    d = FO.gerar(m, est, pref={})
    fr = next(v for fo in d.folhas for v in fo.vistas if v.id == fr.id)
    c = next(c for c in fr.cotas if c.get("usuario"))
    assert c["texto"] == "9800"
    assert abs(c["pts"][1][0] - c["pts"][0][0]) * fr.escala < 9800 - 1000      # desenhada encurtada
