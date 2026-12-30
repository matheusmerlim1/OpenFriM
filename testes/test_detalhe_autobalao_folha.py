"""Achados do cenário de usuário (testes/test_detalhe_cenario_usuario): o Autobalão numa folha cheia (folha única
do galpão sintético) punha balões fora da moldura e sobre outras vistas; a chamada de detalhe criada depois caía
em cima de balões. Agora: só os balões que cabem (ocupacao.baloes_livres) e a chamada evita o que já está na folha
(chamadas.dentro com evitar)."""
from nucleo.detalhe import baloes as B, chamadas as CH, estado as E, folha as FO, formatos as F
from nucleo.detalhe import ocupacao as OC
from testes.detalhe_modelos_tipicos import galpao


def test_autobalao_so_com_os_que_cabem():
    d = FO.gerar(galpao(), E.novo(), pref={})
    fo = d.folhas[0]
    mol = F.moldura(fo.formato, fo.modelo)
    tot = 0
    for v in fo.vistas:
        if v.nome == "iso":
            continue
        loc = {f: v.local(*p) for f, p in v.geo.meio.items()}
        bs = B.automaticos([(it.numero, it.chave, it.barras) for it in d.lista.itens], loc, *v.meia)
        ok = OC.baloes_livres(fo, v, bs)
        tot += len(ok)
        for b in ok:
            x, y = v.centro[0] + b["pos"][0], v.centro[1] + b["pos"][1]
            assert mol.contem(F.Ret(x - 4, y - 4, 8, 8))
            for o in fo.vistas:
                if o is not v:
                    hw, hh = o.meia
                    assert not F.Ret(x - 4, y - 4, 8, 8).cruza(F.Ret(o.centro[0] - hw, o.centro[1] - hh, 2 * hw,
                                                                     2 * hh))
    assert tot > 0


def test_chamada_evita_o_que_ja_esta_na_folha():
    d = FO.gerar(galpao(), E.novo(), pref={})
    fo = d.folhas[0]
    r = F.moldura(fo.formato, fo.modelo)
    c = {"tipo": "detalhe", "ponta": [r.x + 100.0, r.y + 100.0], "pos": [r.x + 116.0, r.y + 112.0]}
    livre = CH.dentro(fo, c)
    assert livre == [r.x + 116.0, r.y + 112.0]
    obst = F.Ret(livre[0] - 6, livre[1] - 6, 12, 12)
    outra = CH.dentro(fo, c, [obst])
    x0, y0, x1, y1 = CH._area(c, outra)
    assert not F.Ret(x0, y0, x1 - x0, y1 - y0).cruza(obst)
