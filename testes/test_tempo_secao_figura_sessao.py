"""Rodada 29 de tempo — desenho cotado das seções da memória (secao_memoria.figura) guardado na sessão: a mesma
seção (nome, propriedades, desenvolvimento) e o mesmo idioma não vão de novo ao matplotlib (~50 ms → 0,5 ms por
figura); os mesmos bytes; seção ou idioma diferentes desenham de novo."""
from nucleo import idioma
from nucleo import modelador as M
from nucleo.memoria_calculo import secao_memoria as SM, secao_props as SP


def test_mesma_secao_nao_redesenha(tmp_path, monkeypatch):
    SM._FEITAS.clear()
    feitos = []
    orig = SM._desenhar
    monkeypatch.setattr(SM, "_desenhar", lambda *a: (feitos.append(a[0]), orig(*a))[1])
    s = dict(M.secao_catalogo("W310X52", "A36"), SectionName="W310X52")
    a = SM.figura("W310X52", s, SP.desenvolver(s), tmp_path / "a.png")
    b = SM.figura("W310X52", s, SP.desenvolver(s), tmp_path / "b.png")
    assert feitos == ["W310X52"] and a.read_bytes() == b.read_bytes()
    SM._FEITAS.clear()
    c = SM.figura("W310X52", s, SP.desenvolver(s), tmp_path / "c.png")
    assert c.read_bytes() == a.read_bytes()                          # o desenho de novo: os mesmos bytes
    s2 = {**s, "t3": s["t3"] + 10.0}
    SM.figura("W310X52", s2, SP.desenvolver(s2), tmp_path / "d.png")
    assert len(feitos) == 3
    antes = idioma.atual()
    try:
        idioma.definir("en")
        SM.figura("W310X52", s, SP.desenvolver(s), tmp_path / "e.png")
    finally:
        idioma.definir(antes)
    assert len(feitos) == 4
    SM._FEITAS.clear()
