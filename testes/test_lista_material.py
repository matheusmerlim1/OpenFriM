"""Lista de material (nucleo/lista_material, pedido de 25/dez: "algo similar ao do SOLIDWORKS, com quantidade,
especificação, título, massa, comprimento, área"): pórtico pequeno de perfil I + tubo + chapa conferido à mão —
agrupamento (peças iguais a menos de 1 mm), trechos alinhados juntados, massa = γ·A·L/g, área de pintura = perímetro
externo × L, chapa = área da face, totais, e a soma das massas = peso próprio da análise (reações / g). Lista
completa (uma linha por peça, com a barra) e consolidada (por perfil; chapas por espessura): somas iguais."""
import math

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
    pp = {g["perfil"]: g for g in res["consolidada"] if g["tipo"] == "perfil"}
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
    cons, compl, corte = LT.tabelas(m)
    assert [cons[0], compl[0], corte[0]] == ["Lista consolidada", "Lista completa", "Lista de corte"]
    nome, cols, lin = corte
    assert cols[:4] == ["Item", "Quantidade", "Especificação", "Título"]
    assert lin[0][2] == "I200 — ASTM A36" and lin[0][3] == "Pilar I200"
    assert any(l[3] == "Tubo Ø 101,6 × 2" for l in lin)
    assert any(l[2] == "Chapa 8 mm — ASTM A36" for l in lin)
    assert lin[-1][2] == "Total" and lin[-1][7] == pytest.approx(sum(l[7] for l in lin[:-1]))
    assert "kg" in LT.resumo(LM.lista(m))


def test_completa_uma_linha_por_peca_com_a_barra():
    m, _, _ = _portico()
    nome, cols, lin = LT.tabelas(m)[1]
    assert cols == ["Item", "Peça no modelo", "Especificação", "Título", "Comprimento (mm)", "Massa (kg)",
                    "Área (m²)"]
    assert [l[1] for l in lin[:-1]] == ["Barra 1", "Barras 2, 3", "Barra 4", "Barra 5", "Área 1"]
    assert [l[0] for l in lin[:-1]] == [1, 2, 3, 4, 5]                 # 2 pilares iguais = 2 linhas
    assert lin[0][3] == "Pilar I200" and lin[0][4] == pytest.approx(3000) and lin[2][3] == "Pilar I200"
    assert lin[-1][2] == "Total" and LT.e_total(lin[-1]) and not LT.e_total(lin[0])
    sem = LT.tabelas(m, juntar=False)[1][2]                            # sem juntar: os 2 trechos da viga separados
    assert [l[1] for l in sem[:-1]][:3] == ["Barra 1", "Barra 2", "Barra 3"] and len(sem) == len(lin) + 1


def test_consolidada_por_perfil_e_chapa_por_espessura():
    m, _, _ = _portico()
    MD.definir_secao_area(m, "CH8b", "placa", "A36", 8.0)            # outra seção de área, mesma espessura
    q = [MD.adicionar_no(m, *p) for p in [(0, 0, 3000), (0, 500, 3000), (500, 500, 3000), (500, 0, 3000)]]
    MD.adicionar_area(m, q, "CH8b")
    nome, cols, lin = LT.tabelas(m)[0]
    assert cols == ["Especificação", "Título", "Quantidade de peças", "Comprimento total (mm)",
                    "Comprimento total (m)", "Massa total (kg)", "Área total (m²)"]
    d = {l[0]: l for l in lin}
    assert d["I200 — ASTM A36"][1:5] == ["Perfil I200", 3, pytest.approx(10000), pytest.approx(10.0)]
    assert d["I200 — ASTM A36"][5] == pytest.approx(_kg(A_I, 10000))
    assert d["Chapa 8 mm — ASTM A36"][2] == 2 and d["Chapa 8 mm — ASTM A36"][6] == pytest.approx(1.25)
    tp = d["Total de perfis"]
    assert tp[2] == 4 and tp[3] == pytest.approx(10000 + math.hypot(2000, 3000))
    assert [l[0] for l in lin].index("Total de perfis") == 2 and lin[-1][0] == "Total geral" and lin[-1][2] == 6


@pytest.mark.parametrize("juntar", [True, False])
def test_soma_completa_igual_consolidada_igual_total(juntar):
    m, n, _ = _portico()
    AC.tampa(m, m.esboco, next(iter(m.barras)), "j", 12.0)
    res = LM.lista(m, juntar)
    cons, compl, corte = LT.tabelas(m, juntar, res)
    tot = res["totais"]
    for col_c, col_k in ((5, 5), (6, 6)):                              # massa e área (mesmas colunas)
        s_compl = sum(l[col_c] for l in compl[2] if not LT.e_total(l))
        s_cons = sum(l[col_k] for l in cons[2] if not LT.e_total(l) and l[col_k] != "")
        assert s_compl == pytest.approx(s_cons) == pytest.approx(cons[2][-1][col_k])
        assert s_compl == pytest.approx(compl[2][-1][col_c])
    assert compl[2][-1][5] == pytest.approx(tot["massa"]) == pytest.approx(corte[2][-1][7])
    assert sum(g["qtd"] for g in res["consolidada"]) == len(res["pecas"]) == sum(it["qtd"] for it in res["itens"])
    perf = [l for l in compl[2] if l[4] != "" and not LT.e_total(l)]
    assert sum(l[4] for l in perf) == pytest.approx(next(l for l in cons[2] if l[0] == "Total de perfis")[3])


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
    cons, compl, _ = LT.tabelas(m, True, res)                           # Total geral e Σ da completa também
    assert cons[2][-1][0] == "Total geral" and cons[2][-1][5] * 9.80665 == pytest.approx(Rz, rel=1e-6)
    assert sum(l[5] for l in compl[2][:-1]) * 9.80665 == pytest.approx(Rz, rel=1e-6)


def test_chumbadores_uma_linha_por_unidade():
    from nucleo import chumbadores as CH
    m, n, _ = _portico()
    m.chumbadores = {n[0]: CH.normalizar({}), n[4]: CH.normalizar({})}
    res = LM.lista(m)
    ch = [p for p in res["pecas"] if p["nome"] == "Chumbador"]
    k = CH.n_chumbadores(m.chumbadores[n[0]])
    assert len(ch) == 2 * k and {p["no"] for p in ch} == {n[0], n[4]}
    g = [g for g in res["consolidada"] if g.get("nome") == "Chumbador"]
    assert len(g) == 1 and g[0]["qtd"] == 2 * k
    assert LT.especificacao(g[0]).startswith("M16") and "×" not in LT.especificacao(g[0])


def test_ingles_sem_portugues(monkeypatch):
    from nucleo import chumbadores as CH
    from nucleo import idioma as I
    m, n, _ = _portico()
    m.chumbadores = {n[0]: CH.normalizar({})}
    monkeypatch.setenv("OPENFRIM_IDIOMA", "en")
    I.carregar()
    try:
        txt = ""
        for nome, cols, lin in LT.tabelas(m):
            txt += " ".join(map(str, [nome, *cols, *[v for l in lin for v in l if isinstance(v, str)]]))
        txt += LT.resumo(LM.lista(m))
        for pt in ("Pilar", "Viga", "Tubo", "Chapa", "Quantidade", "Especificação", "Massa", "Comprimento", "peça",
                   "Barra", "Área", "Total geral", "perfis", "Lista", "Chumbador", "instalado"):
            assert pt not in txt, (pt, txt)
        assert "101.6" in txt
    finally:
        monkeypatch.delenv("OPENFRIM_IDIOMA")
        I.carregar()
