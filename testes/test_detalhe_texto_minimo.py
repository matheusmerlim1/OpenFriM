"""Altura mínima de texto e "n × p = L" em toda cadeia (29/dez, coordenador: na prancha geral os nomes dos níveis
"TOPO / BANZO SUP." saíam a 1,6 mm, bem menores que o EL; "4 × 250" sem "= 1000" ao lado de "16 × 250 = 4000")."""
import re

from nucleo.detalhe import conferir_textos as CTX, primitivas as P
from testes.test_detalhe_base_tipica import _bases


def test_nenhum_texto_de_anotacao_abaixo_do_minimo():
    _m, d, _vs = _bases("ressalto")
    assert CTX.texto_minimo(d) == []


def test_minimo_pega_texto_pequeno(monkeypatch):
    _m, d, _vs = _bases("ressalto")
    monkeypatch.setattr(P, "H_NIVEL", 1.6)
    ruins = CTX.texto_minimo(d)
    assert ruins and all("< 2 mm" in r for r in ruins)


def test_cadeia_repetida_sempre_fecha_o_total(monkeypatch):
    from nucleo.detalhe import trelicas as TR
    orig = TR._cadeia

    def em_dois(v, pos):                       # painéis do galpão em 2 trechos: "2 × 750" + "4 × 750"
        return orig(v, pos[:3]) + orig(v, pos[2:])
    monkeypatch.setattr(TR, "_cadeia", em_dois)
    _m, d, _vs = _bases("ressalto")
    n = 0
    for fo in d.folhas:
        for v in fo.vistas:
            for c in v.cotas:
                t = str(c.get("texto") or "")
                if c.get("tipo") in ("h", "hs") and " × " in t and not t.startswith("n "):   # n × p = L (VER TABELA)
                    n += 1
                    g = re.match(r"^(\d+) × (\d+) = (\d+)$", t)
                    assert g, t
                    assert int(g[1]) * int(g[2]) == int(g[3])
    assert n
