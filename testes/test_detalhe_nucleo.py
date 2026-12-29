"""Detalhamento (aba 9, núcleo): vistas projetadas, escala automática, cotas características, lista de corte agrupada,
tabela dividida em colunas sem invadir o carimbo, balões, estado de edição gravado no .$2k e modelo alterado."""
import pytest

from nucleo.detalhe import baloes as B, cotas as C, estado as E, folha, formatos as F, projecao as P, tabela as T
from nucleo.detalhe.lista import lista_corte
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica


@pytest.fixture()
def m():
    return portico()


def test_vistas_projetadas(m):
    vs = P.vistas(m)
    fr, su, la = vs["frontal"], vs["superior"], vs["lateral"]
    assert len(fr.barras) == len(m.barras) == fr.eixos.shape[0]
    # pórtico 7000 × 2500 × 3000: eixos nas vistas ortogonais (contorno do perfil passa um pouco)
    ex = fr.eixos.reshape(-1, 2)
    assert ex[:, 0].min() == pytest.approx(0) and ex[:, 0].max() == pytest.approx(7000)
    assert ex[:, 1].min() == pytest.approx(0) and ex[:, 1].max() == pytest.approx(3000)
    assert su.eixos.reshape(-1, 2)[:, 1].max() == pytest.approx(2500)
    assert la.eixos.reshape(-1, 2)[:, 0].min() == pytest.approx(-2500)       # lateral esquerda: −Y à direita
    assert fr.largura > 7000 and fr.largura < 7300                           # contorno: + a mesa do I200
    assert len(fr.contorno) >= 2 * len(m.barras) - 6                         # 2 linhas por barra (de topo: anel)
    assert set(P.TIPOS) >= {"frontal", "superior", "lateral", "lateral_dir", "inferior", "posterior", "iso"}


def test_escala_automatica():
    assert F.escala_que_cabe(7000, 3000, 300, 200) == 25
    assert F.escala_que_cabe(70000, 3000, 300, 200) == 250
    assert F.escala_que_cabe(100, 100, 300, 200) == 10
    assert F.ler_escala("1:50") == 50 and F.ler_escala("2:1") == 0.5 and F.ler_escala("x") is None
    assert F.escala_texto(50) == "1:50"


def test_lista_de_corte_agrupa(m):
    ls = lista_corte(m, eixo=True)          # entre nós (o de corte: test_detalhe_comprimento_corte)
    tit = {(it.titulo, round(it.comprimento)): it.qtd for it in ls.itens}
    # peça física (como no SOLIDWORKS): a viga de 4000 + 3000 passa por cima do pilar do meio → 1 peça de 7000
    assert tit[("Pilar I200", 3000)] == 6 and tit[("Viga I200", 7000)] == 2 and tit[("Viga I200", 2500)] == 3
    assert sum(len(it.barras) for it in ls.itens) == len(m.barras)
    assert ls.massa_total == pytest.approx(sum(it.massa_total for it in ls.itens))
    assert set(ls.por_barra) == set(m.barras)
    assert ls.linhas()[-1][2] == "Total" and len(ls.linhas()) == len(ls.itens) + 1


def test_cotas_caracteristicas(m):
    vs = P.vistas(m)
    fr = {c["id"]: c for c in C.cotas_vista(m, vs["frontal"])}
    assert [c["texto"] for c in fr.values() if c["tipo"] == "h"] == ["4000", "3000", "7000"]
    assert fr["frontal:vT:0:3000"]["texto"] == "3000"
    assert {c["texto"] for c in fr.values() if c["tipo"] == "el"} == {"EL ±0", "EL +3000"}
    su = C.cotas_vista(m, vs["superior"])
    assert any(c["tipo"] == "v" and c["texto"] == "2500" for c in su)
    assert C.cotas_vista(m, vs["iso"]) == []


@pytest.mark.parametrize("fmt", ["A4", "A3", "A2", "A1"])
def test_tabela_nunca_invade_carimbo(fmt):
    mol, car = F.moldura(fmt), F.carimbo(fmt)
    folhas = T.distribuir(mol, [car], 900, 110.0)
    feitas = 0
    for blocos in folhas:
        for b in blocos:
            assert not b.ret.cruza(car), (fmt, b)
            assert mol.contem(b.ret)
            feitas += b.fim - b.ini
        for a in blocos:
            assert all(not a.ret.cruza(b.ret) for b in blocos if b is not a)
    assert feitas == 900 and len(folhas) >= 2                                # o que não cabe vai para continuação
    assert min(b.ret.x for b in folhas[0]) >= mol.x2 - T.LARG_MAX_TABELA * mol.w - 1e-6


def test_baloes_um_por_item_fora_da_vista(m):
    d = folha.gerar(m, E.novo(), {})
    v = d.folhas[0].vistas[0]
    assert v.nome == "iso"
    nums = sorted(b["numero"] for b in v.baloes)
    assert nums == [it.numero for it in d.lista.itens]
    hw, hh = v.meia
    for b in v.baloes:
        x, y = b["pos"]
        assert abs(x) >= hw + B.AFAST - 1e-6 or abs(y) >= hh + B.AFAST - 1e-6
        assert d.lista.por_barra[b["barra"]] == b["numero"]
    for a in v.baloes:
        for b in v.baloes:
            if a is not b:
                assert abs(a["pos"][0] - b["pos"][0]) + abs(a["pos"][1] - b["pos"][1]) >= B.D_BALAO - 1e-6


def test_folhas_e_carimbo(m):
    m.titulo = "PORTICO DE TESTE"
    d = folha.gerar(m, E.novo(), {"carimbo": {"desenhado": "Fulano", "peso": "999"}})
    assert [f.tipo for f in d.folhas] == ["conjunto", "vistas", "geral"]
    assert [v.nome for v in d.folhas[1].vistas] == ["frontal", "superior", "lateral"]
    c = d.folhas[1].campos
    assert c["folha"] == "2 de 3" and c["numero"] == "02"
    assert c["desenhado"] == "Fulano" and c["peso"].endswith("kg")   # peso: automático
    assert c["escala"] == F.escala_texto(d.folhas[1].vistas[0].escala)
    assert "PORTICO DE TESTE" in d.folhas[0].vistas[0].titulo
    fr, su, la = d.folhas[1].vistas
    assert fr.escala == su.escala == la.escala
    assert fr.centro[0] == pytest.approx(su.centro[0]) and fr.centro[1] == pytest.approx(la.centro[1])  # alinhadas
    car = F.carimbo("A3")
    for v in d.folhas[1].vistas:
        hw, hh = v.meia
        r = F.Ret(v.centro[0] - hw, v.centro[1] - hh, 2 * hw, 2 * hh)
        assert not r.cruza(car) and F.moldura("A3").contem(r)


def test_estado_gravado_no_s2k_e_modelo_alterado(m, tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.modelador import escrever_s2k
    est = E.do_modelo(m)
    est["formato"] = "A2"
    est["carimbo"]["projeto"] = 'Projeto "X" 100% ~ teste'
    est["vistas"]["iso"] = {"pos": [150.0, 160.0], "escala": 25}
    est["cotas"]["frontal:h:0:4000"] = {"lado": 20.0, "texto": "4000 (eixo)"}
    est["cotas"]["frontal:el:0"] = {"oculta": True}
    f = sorted(m.barras)[0]
    est["baloes_usuario"].append({"id": 1, "vista": "iso", "barra": f, "pos": [10.0, 20.0]})
    est["notas"].append({"id": 1, "folha": 2, "pos": [40.0, 40.0], "texto": "NOTA 1\nlinha 2"})
    arq = escrever_s2k(m, tmp_path / "p.$2k")
    m2 = ler_sap(arq)
    assert E.normalizar(m2.detalhamento) == E.normalizar(est)
    d = folha.gerar(m2, None, {})
    assert d.folhas[0].formato == "A2" and d.folhas[0].vistas[0].escala == 25
    assert d.folhas[0].vistas[0].centro == (150.0, 160.0)
    cs = {c["id"]: c for c in d.folhas[1].vistas[0].cotas}
    assert cs["frontal:h:0:4000"]["lado"] == 20.0 and cs["frontal:h:0:4000"]["texto"] == "4000 (eixo)"
    assert cs["frontal:el:0"]["oculta"]
    assert d.folhas[1].notas[0]["texto"] == "NOTA 1\nlinha 2"
    u = [b for b in d.folhas[0].vistas[0].baloes if b["usuario"]][0]
    assert not u["orfao"] and u["numero"] == d.lista.por_barra[f]
    from nucleo.modelador import remover_barra                         # modelo mudou: a barra do balão sumiu
    remover_barra(m2, f)
    d2 = folha.gerar(m2, None, {})
    u2 = [b for b in d2.folhas[0].vistas[0].baloes if b["usuario"]][0]
    assert u2["orfao"] and u2["numero"] is None
    assert {c["id"]: c for c in d2.folhas[1].vistas[0].cotas}["frontal:h:0:4000"]["texto"] == "4000 (eixo)"


def test_estado_limpo_nao_grava_e_texto_invalido(m):
    assert E.linhas_s2k(m) == []
    E.ler_s2k(m, [{"Parte": 1, "Dados": "~%7Bquebrado"}])
    assert E.vazio(m.detalhamento)


def test_prefs_no_arquivo_do_usuario(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_DETALHE_PREFS", str(tmp_path / "p.json"))
    E.gravar_prefs({"carimbo": {"desenhado": "A"}})
    assert E.prefs()["carimbo"]["desenhado"] == "A"
