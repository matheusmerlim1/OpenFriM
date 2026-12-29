"""Lista consolidada do detalhamento (nucleo/detalhe/consolidada): uma linha por especificação (perfil + material,
nunca repetida), comprimento total em metros, massa somada igual à do carimbo, colocada junto da lista de
detalhamento sem cruzar o carimbo nem os blocos — núcleo (interface: test_detalhe_consolidada_ui)."""
import pytest

from nucleo.detalhe import consolidada as CO, estado as E, folha as FO, formatos as F, primitivas as PR
from nucleo.detalhe import unica as UN
from nucleo.detalhe.lista import lista_corte
from testes.detalhe_modelos import portico


def test_linhas_por_especificacao():
    m = portico()
    ls = lista_corte(m, eixo=True)                                    # comprimento entre nós
    qs = CO.itens(m, ls)
    esp = [q["espec"] for q in qs]
    assert len(esp) == len(set(esp)) == 2                             # I200 (pilar e viga juntos) e o tubo
    i200 = next(q for q in qs if "I200" in q["espec"])
    assert i200["L"] == pytest.approx((6 * 3000 + 2 * 7000 + 3 * 2500) / 1000)          # metros
    assert "Pilar" not in i200["espec"] and "Viga" not in i200["espec"]
    lin = CO.linhas(qs)
    assert lin[-1][1] == "Total" and lin[0][0] == "1"
    assert lin[-1][4] == f"{ls.massa_total:.1f}".replace(".", ",")
    assert lin[-1][2] == f"{sum(q['L'] for q in qs):.2f}".replace(".", ",")
    t = CO.tabela(m, ls)
    assert len(t["larguras"]) == len(CO.COLUNAS) and t["h"] > 0


@pytest.mark.parametrize("unica", [True, False])
def test_junto_da_lista_sem_cruzar(unica):
    m = portico()
    est = E.novo()
    est["opcoes"]["unica"] = unica
    d = FO.gerar(m, est, pref={})
    fo = d.folhas[0]
    rc, _t = fo.extras["consolidada"]
    car = F.carimbo(fo.formato)
    assert F.moldura(fo.formato).contem(rc) and not rc.cruza(car)
    assert not any(rc.cruza(b) for b in UN.ocupados(fo.blocos))
    assert abs(rc.x2 - fo.blocos[0].ret.x2) < 1e-6                   # embaixo da lista, alinhada à direita
    for v in fo.vistas:
        hw, hh = v.meia
        assert not rc.cruza(F.Ret(v.centro[0] - hw, v.centro[1] - hh, 2 * hw, 2 * hh))
    g = next(g for g in PR.grupos(d, 0) if g.id == "tabela:consolidada")
    assert any(p[0] == "t" and p[4] == "LISTA CONSOLIDADA" for p in g.prims)
    assert not [g for k in range(1, len(d.folhas)) for g in PR.grupos(d, k) if g.id == "tabela:consolidada"]


def test_colocar_a_esquerda_quando_nao_cabe_embaixo():
    r, car = F.Ret(20, 7, 393, 283), F.Ret(223, 7, 190, 42)
    alto = [F.Ret(280, 60, 129, 226)]                                   # lista até perto do carimbo
    q = CO.colocar(r, car, alto, 100, 40)
    assert q.x2 <= 280 - 4 + 1e-6 and q.y2 == pytest.approx(r.y2 - 4)
    assert CO.colocar(r, car, alto, 400, 40) is None
