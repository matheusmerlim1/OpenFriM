"""Empacotamento das folhas de detalhe (nucleo/detalhe/empacotar): fila única de detalhes (treliça + tabela, bases,
ligações típicas, detalhes do usuário sem lugar), menor nº de folhas, escala normalizada por detalhe, INDICADA no
carimbo, sem sobreposição; conferência de aproveitamento."""
from nucleo.detalhe import empacotar as EP, estado as E, folha as FO, formatos as F, ocupacao as OC
from testes import detalhe_modelos_tipicos as MT


def _gerar(m):
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    return FO.gerar(m, est, pref={})


def test_galpao_detalhes_juntos_em_poucas_folhas():
    d = _gerar(MT.galpao())
    det = [fo for fo in d.folhas if fo.tipo == "detalhes"]
    vs = [v for fo in det for v in fo.vistas]
    assert vs and len(det) < len(vs)                         # mais de um detalhe por folha
    assert EP.conferir(d) == []
    for k, fo in enumerate(d.folhas):
        if fo.tipo == "detalhes":
            assert OC.sobreposicoes(d, k) == [], OC.sobreposicoes(d, k)
            r = F.moldura(fo.formato, fo.modelo)
            for v in fo.vistas:
                assert v.escala in F.ESCALAS
                assert r.contem(OC.unir(None, _ret(v)), tol=1.0), v.titulo
            esc = {v.escala for v in fo.vistas}
            assert fo.campos["escala"] == ("INDICADA" if len(esc) > 1 else F.escala_texto(esc.pop()))
            assert fo.titulo == "Detalhes"


def _ret(v):
    from nucleo.detalhe import ampliado as AM
    return AM._desenhado(v)


def test_tabela_da_trelica_junto_do_detalhe():
    d = _gerar(MT.galpao())
    for fo in d.folhas:
        for v in fo.vistas:
            if v.id.startswith("tre:") and getattr(v, "tabela", None):
                assert any(c["tipo"] == "dtab" for c in v.cotas)


def test_conferencia_acusa_folha_vazia_e_detalhe_sozinho():
    d = _gerar(MT.galpao())
    det = [fo for fo in d.folhas if fo.tipo == "detalhes"]
    v = next(v for fo in det for v in fo.vistas)
    from nucleo.detalhe.folha import Folha
    sozinha = Folha(0, det[0].formato, "detalhes", id="x", modelo=det[0].modelo)
    resto = Folha(0, det[0].formato, "detalhes", id="y", modelo=det[0].modelo)
    outro = next(x for fo in det for x in fo.vistas if x is not v)
    for fo in det:
        fo.vistas = [x for x in fo.vistas if x not in (v, outro)]
    sozinha.vistas, resto.vistas = [v], [outro]
    d.folhas += [sozinha, resto]
    for k, fo in enumerate(d.folhas):
        fo.numero = k + 1
    r = EP.conferir(d)
    assert any("área útil" in x for x in r) and any("caberia" in x for x in r)


def test_escala_cresce_com_espaco_e_reduz_para_nao_abrir_folha():
    assert EP._nivel(5, False, 1) == 2 and EP._nivel(5, False, -1) == 10 and EP._nivel(5, True, 1) == 5
    assert EP._nivel(20, False, -1) == 25 and EP._nivel(2, False, 1) == 2
