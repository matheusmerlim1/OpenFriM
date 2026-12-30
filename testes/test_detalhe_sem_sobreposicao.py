"""Rodada 4 do detalhamento: nada sobreposto na folha (vistas, títulos, tabelas, notas, balões, chamadas, carimbo)
nem fora da moldura, e linhas de chamada dos balões sem se cruzar — em modelos sintéticos típicos (galpão, escada,
cesto, guarda-corpo, patamares afastados, pórtico), com notas gerais e detalhes A/B."""
import pytest

from nucleo.detalhe import baloes as B, formatos as F, ocupacao as OC, primitivas as PR
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos import portico
from testes.detalhe_modelos_tipicos import cesto, dois_patamares, escada, galpao, guarda_corpo

MODELOS = {"galpao": galpao, "escada": escada, "cesto": cesto, "guarda_corpo": guarda_corpo,
           "dois_patamares": dois_patamares, "portico": portico}


@pytest.mark.parametrize("nome", list(MODELOS))
@pytest.mark.parametrize("notas_antes", [True, False])
def test_nada_sobreposto_nem_cruzado(nome, notas_antes):
    d, _e = detalhar(MODELOS[nome](), notas_antes=notas_antes)
    for k in range(len(d.folhas)):
        assert OC.sobreposicoes(d, k) == [], (nome, k, d.folhas[k].tipo)
        assert OC.cruzamentos_baloes(d, k) == [], (nome, k)
        assert OC.cruzamentos_chamadas(d, k) == [], (nome, k, d.folhas[k].tipo)   # balões, notas, soldas, rótulos


def test_balao_nunca_no_titulo_da_iso():
    d, _e = detalhar(escada(), detalhes=False)
    for k in range(len(d.folhas)):
        es = OC.elementos(d, k)
        tits = [e for e in es if e.tipo == "titulo"]
        for b in (e for e in es if e.tipo == "balao"):
            assert not any(b.ret.cruza(t.ret) for t in tits)


def test_descruzar_troca_as_linhas():
    bs = [{"ponta": (0.0, 0.0), "pos": (10.0, 10.0)}, {"ponta": (0.0, 10.0), "pos": (10.0, 0.0)}]
    assert B.descruzar(bs) == 0
    assert bs[0]["pos"] == (10.0, 0.0) and bs[1]["pos"] == (10.0, 10.0)


def test_lado_cheio_nao_estoura_a_faixa():
    its = [(k, f"c{k}", [k]) for k in range(60)]
    meio = {k: (40.0, -20.0 + 40.0 * k / 59) for k in range(60)}         # todas as pontas perto do lado direito
    bs = B.automaticos(its, meio, 40.0, 20.0)
    for b in bs:
        x, y = b["pos"]
        assert abs(x) <= 40 + B.AFAST + 1e-6 and abs(y) <= 20 + B.AFAST + 1e-6
    for i, a in enumerate(bs):
        for c in bs[i + 1:]:
            assert max(abs(a["pos"][0] - c["pos"][0]), abs(a["pos"][1] - c["pos"][1])) >= B.ESPACO - 1e-6


def test_chamada_junto_da_borda_fica_dentro():
    m = portico()
    d, est = detalhar(m, detalhes=False)
    fo = next(f for f in d.folhas if any(v.id.endswith("frontal") for v in f.vistas))
    r = F.moldura(fo.formato, fo.modelo)
    for k, (px, py) in enumerate(((r.x + 3, r.y2 - 3), (r.x2 - 3, r.y2 - 3), (r.x + 3, r.y + 60))):
        est["chamadas"].append({"id": 50 + k, "folha": fo.id, "tipo": "detalhe", "ponta": [px, py],
                                "pos": [px + 14, py + 12], "raio": 7.0, "numero": "Z"})
        est["chamadas"].append({"id": 60 + k, "folha": fo.id, "tipo": "nota", "ponta": [px, py],
                                "pos": [px + 12, py + 12], "texto": "NOTA LONGA DE TESTE"})
    from nucleo.detalhe import folha as FO
    d = FO.gerar(m, est, pref={})
    k = d.folhas.index(next(f for f in d.folhas if f.id == fo.id))
    for g, (dx, dy) in PR.absolutas(PR.grupos(d, k)):
        if g.tipo == "chamada" and g.dados.get("id", 0) >= 50:
            c = OC._chamada(g, dx, dy)
            assert r.contem(c.ret, tol=0.01), g.id
            assert not c.ret.cruza(F.carimbo(fo.formato, fo.modelo))


def test_titulo_da_iso_mais_largo_que_a_vista_em_2_linhas():
    from nucleo.detalhe import estado as E
    est = E.novo()
    est["carimbo"]["titulo"] = "Conjunto de teste com um nome bem comprido para a isometrica"
    d, _e = detalhar(cesto(), est=est, detalhes=False)
    for fo in d.folhas:
        for v in fo.vistas:
            if v.nome == "iso" and " — " in v.titulo:
                tit = PR.titulo_vista(v)
                assert len(tit) == 2 and "ESC." in tit[0][4] and tit[1][4] == v.titulo.split(" — ", 1)[1]


def test_notas_gerais_largas_quebram_e_cabem_no_a4():
    from nucleo.detalhe import anotacoes as AN, folha as FO
    fo = FO.Folha(1, "A4R", "conjunto")
    t = AN.texto_padrao() + "\n7. " + "Texto muito comprido de nota geral que passa da largura da folha " * 3
    pos, t2 = AN.colocar_gerais(fo, t)
    w, h = AN.tamanho_gerais(t2)
    r = F.moldura("A4R")
    assert t2 != t and r.contem(F.Ret(pos[0], pos[1] + AN.H_TIT - h, w, h))
    assert all(AN.largura_texto(s, AN.H_NOTA) <= r.w for s in t2.split("\n"))


def test_pontas_amontoadas_apontam_outro_ponto_da_barra():
    """Skid denso: várias barras com o meio no mesmo lugar junto da borda → as linhas passariam por cima dos balões
    vizinhos; com o eixo da barra, o balão aponta outro ponto dela (sobre a barra) e nenhuma linha cobre balão."""
    import numpy as np
    its = [(k, f"c{k}", [f"a{k}"]) for k in range(8)]
    meio = {f"a{k}": (-39.0, 0.3 * k) for k in range(8)}
    eix = {f"a{k}": ((-39.0, -19.0 + 0.3 * k), (-39.0, 19.0 + 0.3 * k)) for k in range(8)}

    def ruins(bs):
        return B._ruins(np.array([b["ponta"] for b in bs]), np.array([b["pos"] for b in bs]))
    assert ruins(B.automaticos(its, meio, 40.0, 20.0)) > 0                 # só o meio: sobra linha sobre balão
    bs = B.automaticos(its, meio, 40.0, 20.0, eix)
    assert ruins(bs) == 0
    for b in bs:
        (x0, y0), (x1, y1) = eix[b["barra"]]
        assert abs(b["ponta"][0] - x0) < 1e-9 and min(y0, y1) - 1e-9 <= b["ponta"][1] <= max(y0, y1) + 1e-9
