"""Conferência lógica das medidas (nucleo/detalhe/cotas_coerencia): cadeias que somam o total na mesma referência
(a dimensão fora a fora à parte), EL com o Z exato do modelo e o nome da peça do nível, cotas do detalhe só com
pontos dentro do recorte — nos modelos típicos com detalhes A/B e ligações."""
import pytest

from nucleo.detalhe import cotas as C, cotas_coerencia as CC, eixos as EX
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos import portico
from testes.detalhe_modelos_tipicos import cesto, dois_patamares, escada, galpao, guarda_corpo

MODELOS = {"galpao": galpao, "escada": escada, "cesto": cesto, "guarda_corpo": guarda_corpo,
           "dois_patamares": dois_patamares, "portico": portico}


@pytest.mark.parametrize("nome", list(MODELOS))
def test_medidas_coerentes(nome):
    m = MODELOS[nome]()
    d, _e = detalhar(m)
    assert CC.conferir(m, d) == []


def test_cadeia_soma_o_total_e_fora_a_fora_a_parte():
    cs = C._cadeia("frontal", "h", [-3000.0, 0.0, 6000.0], (-3125.0, 6125.0), 8.0)
    parc = [c for c in cs if ":h:" in c["id"]]
    tot = next(c for c in cs if ":hT:" in c["id"])
    fora = next(c for c in cs if ":hF:" in c["id"])
    assert sum(c["b"] - c["a"] for c in parc) == tot["b"] - tot["a"] == 9000.0
    assert fora["texto"] == "9250" and fora["lado"] > tot["lado"] > parc[0]["lado"]


def test_nivel_exato_em_mm():
    assert EX.texto_m(6680.0).replace(",", ".") == "+6.68"
    assert EX.texto_m(4584.0).replace(",", ".") == "+4.584"
    assert EX.texto_m(6700.0).replace(",", ".") == "+6.70"


def test_banzos_da_trelica_com_nome():
    from nucleo.detalhe import niveis as NV
    from types import SimpleNamespace
    m = SimpleNamespace(juntas={}, barras={}, restricoes={})
    for k, x in enumerate(range(0, 4001, 1000)):              # treliça Pratt: banzos em 5000 e 6000
        m.juntas[f"i{k}"] = (float(x), 0.0, 5000.0)
        m.juntas[f"s{k}"] = (float(x), 0.0, 6000.0)
    m.juntas["p0"], m.juntas["p4"] = (0.0, 0.0, 0.0), (4000.0, 0.0, 0.0)
    n = 0

    def barra(a, b):
        nonlocal n
        n += 1
        m.barras[str(n)] = {"i": a, "j": b, "secao": "S"}
    for k in range(4):
        barra(f"i{k}", f"i{k + 1}")
        barra(f"s{k}", f"s{k + 1}")
        barra(f"s{k}", f"i{k + 1}")
    for k in range(1, 4):
        barra(f"i{k}", f"s{k}")
    barra("p0", "i0"), barra("i0", "s0"), barra("p4", "i4"), barra("i4", "s4")
    m.restricoes = {"p0": (1, 1, 1, 0, 0, 0), "p4": (1, 1, 1, 0, 0, 0)}
    nomes = dict(NV.nomeados(m, list(m.barras)))
    assert nomes[0.0] == NV.BASE
    assert NV.BINF in nomes[5000.0] and NV.BSUP in nomes[6000.0] and NV.TOPO in nomes[6000.0]


def test_celula_vazia_vira_traco_em_todas_as_tabelas():
    from nucleo.detalhe import consolidada as CO, formatos as F, geral as GE, tabela as T
    assert T.celula("") == "-" and T.celula(None) == "-" and T.celula(" 2,5 ") == " 2,5 "
    pr = GE._coluna(0.0, 90.0, 40.0, [["Abraçadeira (1487 pç)", "", ""]], [{}], None, True, (0.5, 0.75))
    assert [p[4] for p in pr if p[0] == "t"][-2:] == ["-", "-"]
    tab = {"cab": ["Qtd", "Perfil", "Comprimento", "Material", "Massa"], "larguras": [10, 40, 20, 20, 20],
           "linhas": [["36", "Chumbador", "", "", ""]]}
    g = CO.grupo(F.Ret(0, 0, 110, 20), tab)
    assert [p[4] for p in g.prims if p[0] == "t"][-3:] == ["-", "-", "-"]


def test_carimbo_escala_indicada_com_vistas_em_escalas_diferentes():
    m = galpao()
    d, _e = detalhar(m)
    for fo in d.folhas:
        escs = {round(v.escala, 6) for v in fo.vistas}
        if len(escs) > 1 and not fo.escala:
            assert fo.campos["escala"] in ("INDICADA", "AS INDICATED")
