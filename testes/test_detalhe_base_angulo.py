"""Base do pilar (30/dez, CT A, Item 17): a seta do rótulo da diagonal não fica junto da seta do ângulo; o arco
passa para outro raio (arco_livre.afastar também no detalhe típico da base)."""
from nucleo.detalhe import arco_livre as AL, conferir_chamadas as CC
from testes.test_detalhe_base_tipica import _bases


def test_base_afasta_o_arco_da_seta_do_rotulo(monkeypatch):
    chamadas = []
    orig = AL.afastar

    def espiao(v, rots, sols, angs, ocup=(), cotas=()):
        chamadas.append(str(v.id))
        return orig(v, rots, sols, angs, ocup, cotas)
    monkeypatch.setattr(AL, "afastar", espiao)
    _m, d, vs = _bases("ressalto")
    assert vs and any(c.startswith("base:") for c in chamadas)
    assert [x for x in CC.seta_perto(d) if "BASE DO PILAR" in x] == []
