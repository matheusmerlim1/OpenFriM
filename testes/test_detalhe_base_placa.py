"""Placa de base configurável + nº do item nas peças da base + famílias de ligação + piso de legibilidade
(29/dez, coordenador: placa de base com 16 mm fixos; "CH:"/"PB:" sem nº do item; detalhes H, J, D e E iguais a menos
do ângulo; detalhe D reduzido a 1:10 ilegível)."""
import re
from types import SimpleNamespace

import numpy as np
import pytest

from nucleo import chumbadores_base as BS
from nucleo.detalhe import empacotar as EM, ligacoes_familia as LF
from testes.test_detalhe_base_tipica import _bases


def _ch(**kw):
    c = {"ligacao": "placa", "linhas": 2, "colunas": 2, "sx": 200.0, "sy": 200.0, "bx": 400.0, "by": 500.0,
         "hp": 300.0, "laje": 150.0}
    c.update(kw)
    return c


def test_placa_automatica_e_digitada():
    assert BS.placa(_ch()) == (300.0, 300.0, 16.0)                     # grade + 50 de cada lado, 16 mm
    assert BS.placa(_ch(tp=25, placa_bx=450, placa_by=380)) == (450.0, 380.0, 25.0)


def test_base_sobre_bloco_calcula_borda_e_ha():
    c = _ch(base_sobre="bloco")
    BS.normalizar(c)
    assert c["borda"] == pytest.approx(100.0)                          # (400 − 200) / 2, o menor lado livre
    assert c["ha"] == pytest.approx(450.0)                             # bloco 300 + laje 150


def test_base_sobre_laje_e_ressalto():
    c = _ch(base_sobre="laje")
    BS.normalizar(c)
    assert c["ha"] == pytest.approx(150.0)
    assert BS.base_sobre({"ligacao": "ressalto", "base_sobre": "laje"}) == "bloco"
    assert BS.base_sobre(_ch(base_sobre="xyz")) == "nada"


@pytest.mark.parametrize("kw", [{"tp": -3}, {"placa_bx": 100}, {"base_sobre": "bloco", "bx": 150}])
def test_base_invalida(kw):
    with pytest.raises(ValueError):
        BS.normalizar(_ch(**kw))


def test_topo_do_concreto_desce_placa_e_graute():
    assert BS.topo_concreto(_ch(tp=20, graute=True), 0.0) == pytest.approx(-45.0)
    assert BS.topo_concreto({"ligacao": "ressalto"}, 0.0) == 0.0


def test_mesma_placa_na_lista_e_no_desenho(monkeypatch):
    import testes.test_detalhe_base_tipica as T
    orig = T._com_chumbadores

    def com(m, ligacao="ressalto"):
        m = orig(m, ligacao)
        for ch in m.chumbadores.values():
            ch.update(tp=25.0, placa_bx=420.0, placa_by=360.0)
        return m
    monkeypatch.setattr(T, "_com_chumbadores", com)
    _m, d, vs = _bases("placa")
    it = next(i for i in d.lista.itens if i.titulo.startswith("Placa de base"))
    assert it.titulo == "Placa de base 420 × 360 × 25"
    txt = " ".join(c["texto"] for v in vs for c in v.cotas if c["tipo"] == "drot")
    assert re.search(rf"Item {it.numero}: Placa de base 420 × 360 × 25", txt.replace("\n", " "))
    assert "PB:" not in txt and "CH:" not in txt


def test_ressalto_vira_bloco_da_lista():
    _m, d, vs = _bases("ressalto")
    it = next(i for i in d.lista.itens if i.titulo.startswith("Bloco de concreto"))
    assert it.massa is None and "Concreto" in it.material
    txt = " ".join(c["texto"] for v in vs for c in v.cotas if c["tipo"] == "drot").replace("\n", " ")
    assert f"Item {it.numero}: " in txt


def _tipo(ang, nos, sec=("U", "T", "D")):
    return SimpleNamespace(assinatura=[(sec[0], 0.0), (sec[1], 90.0), (sec[2], ang)], no=nos[0], barras=[1, 2, 3],
                           nos=list(nos))


def test_familia_junta_so_o_angulo_diferente():
    a, b, c = _tipo(52.0, [1, 2, 3]), _tipo(60.4, [4]), _tipo(58.0, [5, 6], sec=("U", "T", "X"))
    out = LF.juntar([a, b, c])
    assert out[0] is a and len(a.nos) == 4 and len(a.variantes) == 2
    assert c in out and c.variantes == []                              # outra seção: outro detalhe
    assert LF.chave(SimpleNamespace(assinatura=[("U", 0.0), ("T", 90.0)])) is None   # sem diagonal: não junta


def test_galpao_familia_com_tabela_e_marcas():
    _m, d, _vs = _bases("ressalto")
    vs = [v for fo in d.folhas for v in fo.vistas]
    fam = [v for v in vs if v.id.startswith("lig:") and any(c["tipo"] == "dtab" for c in v.cotas)]
    assert fam
    for v in fam:
        tab = next(c for c in v.cotas if c["tipo"] == "dtab")
        assert tab["cab"] == list(LF.COLUNAS) and len(tab["linhas"]) >= 2
        assert [c["texto"] for c in v.cotas if c["tipo"] == "dang"] == ["α"]     # um α só, valores na tabela
        letra = v.titulo.split()[1]
        marcas = {c["texto"] for w in vs for c in w.cotas if c["tipo"] == "dmarca"}
        assert {r[0] for r in tab["linhas"]} <= marcas                          # toda marca aparece na vista
        assert all(r[0].startswith(letra) for r in tab["linhas"])


def test_detalhe_reduzido_nao_fica_ilegivel():
    v = SimpleNamespace(circulo=150.0)
    assert EM._legivel(v, 20.0, 10.0) == 10.0                         # 150/20 = 7,5 mm < MIN_CIRCULO: fica 1:10
    assert EM._legivel(v, 5.0, 10.0) == 5.0                           # ampliar: sempre pode
    assert EM._legivel(SimpleNamespace(circulo=600.0), 20.0, 10.0) == 20.0


def test_titulo_de_detalhe_em_duas_linhas():
    from nucleo.detalhe import primitivas as P
    v = SimpleNamespace(meia=(200.0, 100.0), titulo="DETALHE D — LIGAÇÃO — TÍPICO 3 LOCAIS", escala=10.0,
                        id="lig:1", cotas=[], estilo="", nome="lig", circulo=80.0, baloes=[])
    ts = [p for p in P.titulo_vista(v) if p[0] == "t"]
    assert [t[4] for t in ts] == ["DETALHE D  ESC. 1:10", "LIGAÇÃO — TÍPICO 3 LOCAIS"]


def test_laje_com_linha_de_interrupcao_nas_pontas():
    from nucleo.detalhe import blocos as BL
    _m, _d, vs = _bases("ressalto")
    v = vs[0]
    assert v.geo.abertos == (len(v.geo.blocos) - 1,)                # a laje é o último polígono
    q = np.array([(0, 0), (100, 0), (100, 20), (0, 20)], float)
    fechado = BL.prims([q], 0, 0, 1, False)
    aberto = BL.prims([q], 0, 0, 1, False, (0,))
    assert len(fechado[0][1]) == 4                                   # 4 lados
    assert len(aberto[0][1]) == 2                                    # só topo e fundo cheios
    zig = [p for p in aberto if p[0] == "l"]
    assert len(zig) == 2 * 5 and {round(p[1]) for p in zig} >= {0, 100}
    assert min(p[2] for p in zig) < 0 and max(p[4] for p in zig) > 20   # passa além das faces
