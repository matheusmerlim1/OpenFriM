"""Rodada 6 (29/dez, folhas do galpão): a chamada de cada rótulo aponta o MEIO da peça que nomeia (DIAGONAL e
BANZO SUPERIOR apontavam o mesmo canto, MONTANTE apontava um nó, "Item 11" e "Item 1" o mesmo ponto) e a tabela
LOCAL das treliças diz eixos e níveis ("Eixo A, 1–2, EL +6,00") em vez de coordenadas ("X=-2500")."""
import re

from nucleo.detalhe import conferir_detalhe as CD, estado as E, trelicas_tipo as TT
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _d():
    m = galpao()
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    return m, detalhar(m, est)[0]


def test_rotulos_no_meio_da_peca_e_pontas_distintas():
    _m, d = _d()
    assert CD.chamada_meio(d) == []
    for fo in d.folhas:
        for v in fo.vistas:
            ps = [tuple(round(x, 1) for x in c["ponta"]) for c in v.cotas if c["tipo"] == "drot"]
            assert len(ps) == len(set(ps)), v.titulo


def test_local_da_trelica_por_eixo_e_nivel():
    assert TT.nome_eixo([(0.0, "A"), (3000.0, "B")], 3000.4) == "B"
    assert TT.nome_eixo([(0.0, "A"), (3000.0, "B")], 2500.0) == "500 antes de B"      # por extenso (29/dez)
    assert TT.nome_eixo([(0.0, "A"), (3000.0, "B")], 500.0) == "500 depois de A"
    assert TT.nome_eixo([(0.0, "A"), (3000.0, "B")], 3001.0) == "B"
    assert TT.nome_eixo([], 1500.0) == "1500"
    _m, d = _d()
    tabs = [c for fo in d.folhas for v in fo.vistas for c in v.cotas if c["tipo"] == "dtab" and v.id.startswith("tre")]
    assert tabs
    for t in tabs:
        for r in t["linhas"]:
            for ln in r[1].split("\n"):
                assert "=" not in ln and "Eixo" in ln and ", de " in ln and " até " in ln and "EL" in ln
                assert not re.search(r"[A-Z0-9][+\-]\d", ln.replace("EL +", "EL "))   # nada de "B-500" / "1+500"


def test_ligacao_com_angulo_sempre_tem_triangulo_de_inclinacao():
    _m, d = _d()
    n = 0
    for fo in d.folhas:
        for v in fo.vistas:
            if v.id.split("/")[-1].startswith("lig:") and any(c["tipo"] == "dang" for c in v.cotas):
                n += 1
                assert any(c["tipo"] == "dinc" or "INCLINAÇÃO" in c.get("cab", ())
                               or "Inclinação" in str(c.get("texto")) for c in v.cotas), v.titulo
    assert n
