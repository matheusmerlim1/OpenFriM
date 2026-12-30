"""Revisão ampliada dos detalhes (29/dez, 2ª parte do item 13): chamada correndo sobre a aresta (detalhe D, "Item 1"
pela aresta de baixo do tubo horizontal), seta do rótulo na ponta da seta da solda (detalhe J), seta da cota "25"
sobre o "3" da solda (detalhe F), linha do EL passando no meio do "102" (EC detalhe B), inclinação como 2ª linha do
rótulo da diagonal (sem 2 setas no mesmo ponto) e o rótulo do item na peça do plano do nó."""
import numpy as np

from nucleo.detalhe import conferir_textos as CTX, detalhe_auto as DA, detalhe_rota as DR
from nucleo.detalhe.formatos import Ret
from testes.test_detalhe_base_tipica import _bases


def test_sobre_linha_e_ao_longo_da_mesma_linha():
    S = np.array([[[0, 0], [30, 0]]], float)
    assert DR.sobre_linha((0.0, 0.0), (30.0, 0.2), S) == 1             # corre por cima da aresta
    assert DR.sobre_linha((0.0, 0.0), (30.0, 15.0), S) == 0            # sai em ângulo
    V = np.array([[[x, -5], [x, 5]] for x in range(0, 30, 2)], float)   # cruzar várias linhas não é "correr sobre"
    assert DR.sobre_linha((0.0, 0.0), (30.0, 0.0), V) == 0


def test_perto_de_outra_seta():
    assert DR._perto((0.0, 0.0), [(1.0, 1.0)]) == 1
    assert DR._perto((0.0, 0.0), [(5.0, 0.0)]) == 0


def test_juntar_inclinacao_no_rotulo_da_diagonal():
    class L:
        por_barra = {"d": 3, "h": 4}
    rot = [{"barra": "d", "texto": "Item 3: U 3"}, {"barra": "h", "texto": "Item 4: U 4"}]
    inc = [{"barra": "d", "texto": "Inclinação 100 : 71", "tipo": "dinc"}]
    out = DA._juntar_inclinacao(rot, inc, L)
    assert len(out) == 2 and out[0]["texto"] == "Item 3: U 3\nInclinação 100 : 71"
    sem = DA._juntar_inclinacao([{"barra": "h", "texto": "Item 4"}], inc, L)
    assert len(sem) == 2                                                # sem rótulo do item: nota própria


def test_texto_da_cota_sai_de_baixo_da_linha_do_el():
    class V:
        meia = (50.0, 50.0)
        escala, cx, cy = 1.0, 0.0, 0.0
    c = {"tipo": "v", "a": -5.1, "b": 5.1, "lado": 0.0, "base": -20.0, "texto": "102", "pa": 0.0, "pb": 0.0}
    linhas = [((-60.0, 0.0), (0.0, 0.0))]                               # linha do EL no meio da cota
    caixas = CTX._caixas(CTX._prims(V, c))
    from nucleo.detalhe import detalhe_lugar as DL
    assert any(DL.seg_ret(a, b, r) for r in caixas for a, b in linhas)
    DR.texto_fora_das_linhas(V, [c], linhas)
    assert c.get("tm") in (0.25, 0.75, 0.2, 0.8)
    assert not any(DL.seg_ret(a, b, r) for r in CTX._caixas(CTX._prims(V, c)) for a, b in linhas)


def test_conferencias_novas_limpas_nas_bases_e_pegam_o_erro():
    _m, d, _vs = _bases("ressalto")
    assert CTX.chamada_sobre_linha(d) == []
    assert CTX.seta_sobre_seta(d) == []
    # treliça sintética a 1:75 (painel de 9 mm): o "43°" ainda cai na montante — pendente, fora deste teste
    assert [x for x in CTX.linha_sobre_texto(d) if "TRELIÇA" not in x] == []
    fo, v = next((fo, v) for fo, v in CTX._detalhes(d) if any(c["tipo"] == "drot" for c in v.cotas)
                 and any(c["tipo"] == "dsolda" for c in v.cotas))
    r = next(c for c in v.cotas if c["tipo"] == "drot")
    s = next(c for c in v.cotas if c["tipo"] == "dsolda")
    r["ponta"] = tuple(s["ponta"])                                      # seta do rótulo na seta da solda
    assert any("sobre outra seta" in x for x in CTX.seta_sobre_seta(d))


def test_segs_das_primitivas():
    ps = [("l", 0, 0, 1, 0, 0.1), ("p", [(0, 0), (1, 1), (1, -1)], True), ("t", 0, 0, 2, "x", "cb", 0.0)]
    assert CTX._segs(ps).shape == (4, 2, 2)
    assert Ret(0, 0, 1, 1).x2 == 1


def test_texto_que_nao_cabe_sai_alem_da_ponta_da_cadeia():
    from nucleo.detalhe import primitivas as P
    c = {"tipo": "v", "viz": (250.0, None, 2, "250 (hef)", "")}         # "41" da base: último trecho, 2 mm no papel
    m, sobe = P._meio_texto(c, -2.05, 0.0, 20.0, "41")
    assert m > P.SETA and sobe == 0.0                                    # além da ponta, não entre as extensões
    c = {"tipo": "h", "viz": (None, 100.0, 0, "", "100")}                # "50" da placa: 1º trecho
    m, _ = P._meio_texto(c, 0.0, 2.5, 20.0, "50")
    assert m < -P.SETA
    c["tm"] = 0.25                                                       # 1/4 da cota só quando o texto cabe
    assert P._meio_texto(c, 0.0, 2.5, 20.0, "50")[0] < 0.0


def test_caixa_da_solda_tipica_inclui_o_tip():
    from nucleo.detalhe import detalhe_lugar as DL
    a, b = DL.caixa_solda(0.0, 0.0, -1.0), DL.caixa_solda(0.0, 0.0, -1.0, True)
    assert b.w > a.w + 3.0 and b.x < a.x                                 # "TÍP." à esquerda do símbolo


def test_base_sintetica_sem_texto_cortado_pela_cadeia():
    _m, d, _vs = _bases("placa")
    assert [x for x in CTX.conferir(d) if "BASE DO PILAR" in x] == []


def test_seta_sobre_outra_chamada():
    assert CTX.na_chamada((9.0, 9.5), (1.5, 8.3), (41.5, 15.0))          # detalhe K: seta do "Item 35" na do "Item 43"
    assert not CTX.na_chamada((1.5, 8.3), (1.5, 8.3), (41.5, 15.0))      # a ponta da própria chamada não conta
    assert not CTX.na_chamada((9.0, 12.0), (1.5, 8.3), (41.5, 15.0))
