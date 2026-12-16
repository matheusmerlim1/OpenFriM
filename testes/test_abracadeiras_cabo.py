"""Erro de 16/dez: barra marcada como cabo (nucleo.cabos, seção redonda "Pipe" maciça) e link-cinta eram tratados
como tubos do andaime — abraçadeira falsa no olhal/ponto de amarração e o cabo na equação (9). Cabo e cinta não são
tubos: ficam fora das abraçadeiras e da lista de tubos (nucleo.tubos_en12811.barras_tubo)."""
from nucleo import abracadeiras as AB
from nucleo import cabos as CB
from nucleo import cintas as CI
from nucleo import modelador as M
from nucleo import tubos_en12811 as TE
from nucleo.projeto import Projeto


def _andaime_com_cabo(cabo: bool = True):
    """Pórtico de tubos soltos (2 montantes, travessa e diagonal) e uma barra saindo do meio do montante até um olhal
    afastado (fora do plano): cabo (marcado) ou, com cabo=False, a mesma barra como tubo comum."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, *c) for c in [(0, 0, 0), (0, 0, 1500), (0, 0, 3000), (2000, 0, 0), (2000, 0, 3000)]]
    for a, b in [(0, 1), (1, 2), (3, 4), (2, 4), (3, 1)]:
        M.adicionar_barra(m, n[a], n[b], "T48")
    olhal = M.adicionar_no(m, 0, 2500, 1500)
    f = M.adicionar_barra(m, n[1], olhal, CB.secao_cabo(m, 12.0) if cabo else "T48")
    if cabo:
        CB.definir(m, f)
    for k in (0, 3):
        M.definir_apoio(m, n[k], M.APOIOS["Engaste"])
    M.definir_apoio(m, olhal, M.APOIOS["Rótula (fixo)"])
    return m, n, olhal, f


def test_cabo_nao_vira_abracadeira_nem_tubo():
    m, n, olhal, f = _andaime_com_cabo()
    assert str(m.secoes[m.barras[f]["secao"]]["Shape"]) == "Pipe"           # o cabo tem seção "Pipe": era a armadilha
    assert not AB.eh_tubo(m, f)
    abs_ = AB.abracadeiras(m)
    assert not [x for x in abs_ if x["no"] == olhal]                       # nada no olhal
    assert all(f not in x["tubo1"] and f not in [b for b, _ in x["tubo2"]] for x in abs_)
    meio = [x for x in abs_ if x["no"] == n[1]]
    assert len(meio) == 1 and meio[0]["papel2"] == "diagonal"              # só a diagonal de verdade no nó do cabo
    assert f not in TE.barras_tubo(m)                                      # fora da equação (9)
    assert all(f not in g for _, g in AB._tubos_soltos(m, set()))


def test_mesma_barra_sem_ser_cabo_continua_tubo():
    """Controle: sem a marca de cabo a barra é tubo e ganha abraçadeira no montante (o teste acima tem sentido)."""
    m, n, _, f = _andaime_com_cabo(cabo=False)
    assert AB.eh_tubo(m, f) and f in TE.barras_tubo(m)
    assert len([x for x in AB.abracadeiras(m) if x["no"] == n[1]]) == 2


def test_cinta_fora_das_abracadeiras_e_dos_tubos(tmp_path):
    """Link-cinta do nó do montante até o olhal: não cria abraçadeira; barra com a marca "cinta" também não é tubo."""
    m, n, olhal, f = _andaime_com_cabo()
    k = M.adicionar_link(m, n[2], olhal, M.prop_link_para(m, [True] * 6))
    CI.definir(m, k)
    assert CI.cintas(m) == [k]
    antes = {(x["no"], x["tipo"]) for x in AB.abracadeiras(m)}
    assert not [x for x in AB.abracadeiras(m) if x["no"] == olhal]
    g = M.adicionar_barra(m, n[2], olhal, "T48")
    m.barras[g]["cinta"] = True
    assert not AB.eh_tubo(m, g) and g not in TE.barras_tubo(m)
    assert {(x["no"], x["tipo"]) for x in AB.abracadeiras(m)} == antes


def test_verificacao_com_cabo_carregado(tmp_path):
    """A verificação roda com o cabo no modelo; nenhuma abraçadeira nem tubo é o cabo."""
    m, n, olhal, f = _andaime_com_cabo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["VENTO"] = M.Padrao("VENTO", 0.0)
    M.carga_nodal(m, "VENTO", n[1], (-3000.0, -2000.0, 0, 0, 0, 0))
    M.definir_combinacao(m, "W", [("VENTO", 1.0)])
    res = AB.verificar(Projeto(tmp_path / "k.$2k", tmp_path / "t", m), ["W"])
    assert not [x for x in res["abracadeiras"] if x["no"] == olhal or f in x["tubo2"]]
    assert res["tubos_en"] is None or all(x["barra"] != f for x in res["tubos_en"]["tubos"])
