"""Lista de material (nucleo/lista_material, pedido de 25/dez: "algo similar ao do SOLIDWORKS, com quantidade,
especificação, título, massa, comprimento, área"): pórtico pequeno de perfil I + tubo + chapa conferido à mão —
agrupamento (peças iguais a menos de 1 mm), trechos alinhados juntados, massa = γ·A·L/g, área de pintura = perímetro
externo × L, chapa = área da face, totais, e a soma das massas = peso próprio da análise (reações / g)."""
import math

import numpy as np
import pytest

from nucleo import acessorios as AC
from nucleo import lista_material as LM
from nucleo import lista_material_tabela as LT
from nucleo import modelador as MD
from nucleo.edicao.secoes import secao_parametrica

GAMA = 7.69729e-05                    # N/mm³ do A36 do modelo novo (o do SAP2000)
A_I = 2 * 100 * 8 + 184 * 5           # I 200 × 100 × 8 × 5 (sem raios) = 2 520 mm²
P_I = 2 * 200 + 4 * 100 - 2 * 5       # contorno externo do I = 790 mm


def _kg(area_mm2, L):
    return GAMA * area_mm2 * L / 9.80665


def _portico(viga_partida=True, folga=0.0):
    """Pilares I de 3 m (um com +folga), viga I de 4 m (partida no meio), diagonal tubo Ø 101,6 × 2 e chapa
    1 × 1 m de 8 mm."""
    m = MD.novo_modelo()
    m.secoes["I200"] = secao_parametrica("I200", "I", "A36", 200, 100, 8, 5)
    m.secoes["T100"] = secao_parametrica("T100", "Pipe", "A36", 101.6, tw=2.0)
    pts = [(0, 0, 0), (0, 0, 3000), (2000, 0, 3000), (4000, 0, 3000), (4000, 0, -folga)]
    n = [MD.adicionar_no(m, *p) for p in pts]
    viga = [(1, 2), (2, 3)] if viga_partida else [(1, 3)]
    for a, b, s in [(0, 1, "I200"), *[(a, b, "I200") for a, b in viga], (4, 3, "I200"), (0, 2, "T100")]:
        MD.adicionar_barra(m, n[a], n[b], s)
    MD.definir_secao_area(m, "CH8", "casca", "A36", 8.0)
    q = [MD.adicionar_no(m, *p) for p in [(0, 0, 0), (0, 1000, 0), (1000, 1000, 0), (1000, 0, 0)]]
    MD.adicionar_area(m, q, "CH8")
    return m, n, q


def _por_nome(res):
    return {it["nome"]: it for it in res["itens"]}


def test_portico_conferido_a_mao():
    m, _, _ = _portico()
    res = LM.lista(m)
    d = _por_nome(res)
    assert [it["item"] for it in res["itens"]] == [1, 2, 3, 4]
    pil, viga, tubo, ch = d["Pilar"], d["Viga"], d["Tubo"], d["Chapa"]
    assert pil["qtd"] == 2 and pil["L"] == pytest.approx(3000) and pil["comprimento_total"] == pytest.approx(6000)
    assert pil["massa"] == pytest.approx(_kg(A_I, 3000)) and pil["massa_total"] == pytest.approx(2 * _kg(A_I, 3000))
    assert pil["area"] == pytest.approx(P_I * 3000 / 1e6)                    # 2,37 m²
    assert viga["qtd"] == 1 and viga["L"] == pytest.approx(4000)             # os 2 trechos alinhados = 1 peça
    assert len(viga["barras"]) == 2
    Lt = math.hypot(2000, 3000)
    assert tubo["L"] == pytest.approx(Lt) and tubo["area"] == pytest.approx(math.pi * 101.6 * Lt / 1e6)
    At = math.pi / 4 * (101.6 ** 2 - 97.6 ** 2)
    assert tubo["massa"] == pytest.approx(_kg(At, Lt), rel=1e-6)
    assert ch["L"] is None and ch["area"] == pytest.approx(1.0) and ch["esp"] == 8.0
    assert ch["massa"] == pytest.approx(_kg(1e6, 8.0))                       # 62,8 kg
    tot = res["totais"]
    assert tot["massa"] == pytest.approx(2 * _kg(A_I, 3000) + _kg(A_I, 4000) + _kg(At, Lt) + _kg(1e6, 8))
    assert tot["area"] == pytest.approx((P_I * 10000 + math.pi * 101.6 * Lt) / 1e6 + 1.0)
    assert tot["qtd_perfis"] == 4 and tot["comprimento_perfis"] == pytest.approx(10000 + Lt)
    pp = {p["perfil"]: p for p in res["por_perfil"]}
    assert pp["I200"]["L"] == pytest.approx(10000) and pp["I200"]["qtd"] == 3
    assert pp["T100"]["L"] == pytest.approx(Lt)


def test_sem_juntar_cada_barra_e_uma_peca():
    m, _, _ = _portico()
    d = _por_nome(LM.lista(m, juntar=False))
    assert d["Viga"]["qtd"] == 2 and d["Viga"]["L"] == pytest.approx(2000)
    assert LM.lista(m, juntar=False)["totais"]["massa"] == pytest.approx(LM.lista(m)["totais"]["massa"])


@pytest.mark.parametrize("folga, iguais", [(0.6, True), (1.5, False)])
def test_tolerancia_de_1_mm_no_comprimento(folga, iguais):
    m, _, _ = _portico(folga=folga)
    pilares = [it for it in LM.lista(m)["itens"] if it["nome"] == "Pilar"]
    assert len(pilares) == (1 if iguais else 2)
    assert sum(it["qtd"] for it in pilares) == 2


def test_cruzamento_com_tres_barras_da_mesma_secao_nao_junta():
    m, n, _ = _portico(viga_partida=True)
    extra = MD.adicionar_no(m, 2000, 0, 6000)
    MD.adicionar_barra(m, n[2], extra, "I200")                 # 3 barras I200 no nó do meio da viga
    vigas = [it for it in LM.lista(m)["itens"] if it["nome"] == "Viga"]
    assert sum(it["qtd"] for it in vigas) == 2


def test_material_com_norma_e_titulos():
    m, _, _ = _portico()
    tab, perfis = LT.tabelas(m)
    nome, cols, lin = tab
    assert nome == "Lista de material" and cols[:4] == ["Item", "Quantidade", "Especificação", "Título"]
    assert lin[0][2] == "I200 — ASTM A36" and lin[0][3] == "Pilar I200"
    assert any(l[3] == "Tubo Ø 101,6 × 2" for l in lin)
    assert any(l[2] == "Chapa 8 mm — ASTM A36" for l in lin)
    assert lin[-1][2] == "Total" and lin[-1][7] == pytest.approx(sum(l[7] for l in lin[:-1]))
    assert perfis[2][-1][0] == "Total" and perfis[2][-1][2] == 4
    assert "kg" in LT.resumo(LM.lista(m))


def test_massa_igual_ao_peso_proprio_da_analise():
    """Σ massa da lista × g = Σ reações verticais do peso próprio (barras, chapa, tampa e solda)."""
    from nucleo.conversor_sap import montar_mastan
    from nucleo.saida_sap import mastan_para_sap6
    from nucleo.solver import resolver_1a_ordem
    m, n, q = _portico()
    for j in (n[0], n[4], q[1], q[2], q[3]):
        MD.definir_apoio(m, j, (True,) * 6)
    f_pilar = next(f for f, b in m.barras.items() if {b["i"], b["j"]} == {n[0], n[1]})
    AC.tampa(m, m.esboco, f_pilar, "j", 12.0)
    res = LM.lista(m)
    assert _por_nome(res)["Tampa de extremidade"]["esp"] == 12.0
    mod, mapa = montar_mastan(m, "DEAD")
    r = resolver_1a_ordem(mod)
    Rz = sum(mastan_para_sap6(r.reacoes[k - 1])[2] for k in mapa["juntas"].values())
    assert res["totais"]["massa"] * 9.80665 == pytest.approx(Rz, rel=1e-6)


def test_ingles_sem_portugues(monkeypatch):
    from nucleo import idioma as I
    m, _, _ = _portico()
    monkeypatch.setenv("OPENFRIM_IDIOMA", "en")
    I.carregar()
    try:
        tab, perfis = LT.tabelas(m)
        txt = " ".join(map(str, [tab[0], *tab[1], *np.ravel([l[2:4] for l in tab[2]]), perfis[0], *perfis[1]]))
        txt += LT.resumo(LM.lista(m))
        for pt in ("Pilar", "Viga", "Tubo", "Chapa", "Quantidade", "Especificação", "Massa", "Comprimento", "peça"):
            assert pt not in txt, (pt, txt)
        assert "101.6" in txt
    finally:
        monkeypatch.delenv("OPENFRIM_IDIOMA")
        I.carregar()
