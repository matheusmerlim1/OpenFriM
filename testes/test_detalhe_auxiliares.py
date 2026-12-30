"""Elementos de cálculo fora da lista do detalhamento (nucleo/detalhe/auxiliares): links rígidos, barras de material
sem peso e cabos/lingas de içamento não entram na lista de detalhamento, na consolidada, no peso do carimbo nem nos
balões; ficam numa linha do rodapé. A Lista de material das outras abas continua igual (lista tudo)."""
import pytest

from nucleo.detalhe import auxiliares as AX, consolidada as CO, estado as E, folha as FO, primitivas as PR
from nucleo.detalhe.lista import lista_corte
from nucleo.lista_material import lista
from testes.detalhe_modelos_tipicos import cesto, guarda_corpo


def test_criterio():
    m = guarda_corpo()
    assert AX.motivo_secao(m, "LINK") == "rigido"
    assert AX.motivo_secao(m, "PT") == "sem_peso"
    assert AX.motivo_secao(m, "ESLINGA") == "cabo"
    assert AX.motivo_secao(m, "T50") is None and AX.motivo_secao(m, "M60") is None
    m.materiais["mole"] = dict(m.materiais["A36"], E=0.21)          # barra fictícia (só distribui carga)
    m.secoes["X"] = dict(m.secoes["M60"], Material="mole")
    assert AX.motivo_secao(m, "X") == "ficticio"
    m.secoes["DUMMY"] = dict(m.secoes["M60"])
    assert AX.motivo_secao(m, "DUMMY") == "ficticio"
    m.secoes["T50"]["WMod"] = 0.0                       # só WMod 0 (degrau sem peso no cálculo) continua peça real
    assert AX.motivo_secao(m, "T50") is None


@pytest.mark.parametrize("eixo", [False, True])
def test_fora_da_lista_e_do_peso(eixo):
    m, limpo = guarda_corpo(), guarda_corpo(com_aux=False)
    ls, ref = lista_corte(m, eixo=eixo), lista_corte(limpo, eixo=eixo)
    assert [it.titulo for it in ls.itens] == [it.titulo for it in ref.itens]
    assert ls.massa_total == pytest.approx(ref.massa_total)
    assert {mt for _t, _q, mt in ls.auxiliares} == {"rigido", "sem_peso", "cabo"}
    assert sum(q for _t, q, mt in ls.auxiliares if mt == "rigido") == 5
    t = CO.tabela(m, ls)
    assert t["linhas"][-1][4] == CO.tabela(limpo, ref)["linhas"][-1][4]


def test_folha_sem_auxiliares():
    m = guarda_corpo()
    d = FO.gerar(m, E.novo(), pref={})
    fo = d.folhas[0]
    massa = f"{lista_corte(guarda_corpo(com_aux=False)).massa_total:.1f}".replace(".", ",")
    assert fo.campos["peso"].startswith(massa)
    aux = [b for b, bb in m.barras.items() if AX.motivo_barra(m, b) in ("cabo", "rigido")]
    for v in fo.vistas:
        assert not set(aux) & set(v.geo.meio)                    # links e cabo não são desenhados
        assert not any(b["barra"] in aux for b in v.baloes)
    rod = [ln for ln in d.linhas if isinstance(ln, str)]
    assert len(rod) >= 2 and any("Fora da lista" in r for r in rod[1:])
    txt = [p[4] for k in range(len(d.folhas)) for g in PR.grupos(d, k) if g.tipo == "tabela"
           for p in g.prims if p[0] == "t"]
    assert any("Fora da lista" in s for s in txt)


def test_cesto_lingas_fora():
    m = cesto()
    ls = lista_corte(m)
    assert not any("Linga" in it.titulo or "LINGA" in it.titulo for it in ls.itens)
    assert any(mt == "cabo" for _t, _q, mt in ls.auxiliares)


def test_lista_de_material_das_outras_abas_igual():
    m = guarda_corpo()
    secs = {it.get("secao") for it in lista(m)["itens"] if it["tipo"] == "perfil"}
    assert {"LINK", "PT", "ESLINGA"} <= secs
