"""Organização r17: cópias iguais unidas — o resumo {papel: nº de tubos} do andaime envolvendo objeto, da plataforma
e da mão francesa é o do guarda-corpo; o texto dos pontos (x; y; z) do guarda-corpo é o dos tubos; o rótulo lido do
.$2k (1.0 → "1") da cinta é o do chumbador. Mesmos resultados de antes."""
import pytest


def _resumo_antes(segs):
    out: dict = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def test_resumo_dos_tubos_e_um_so():
    from nucleo import andaime_envolve, andaime_plataforma, guarda_corpo, mao_francesa
    assert andaime_envolve.resumo is andaime_plataforma.resumo is mao_francesa.resumo is guarda_corpo.resumo
    segs = [(0, 1, "poste"), (1, 2, "corrimao"), (2, 3, "poste"), (3, 4, "diagonal")]
    assert guarda_corpo.resumo(segs) == _resumo_antes(segs) == {"poste": 2, "corrimao": 1, "diagonal": 1}
    assert list(guarda_corpo.resumo(segs)) == ["poste", "corrimao", "diagonal"]        # mesma ordem
    assert guarda_corpo.resumo([]) == {}


def test_rotulo_do_s2k_e_um_so():
    from nucleo import chumbadores_s2k
    rot = chumbadores_s2k.rotulo
    assert not hasattr(chumbadores_s2k, "_diam")
    for v, txt in ((1.0, "1"), (2.5, "2.5"), (" L3 ", "L3"), (7, "7"), ("12", "12")):
        assert rot(v) == txt


def test_cintas_le_o_nome_do_link_pelo_rotulo():
    """ler_s2k acha o link pelo nome mesmo quando o leitor devolveu o nome como 1.0."""
    import inspect

    from nucleo import cintas
    fonte = inspect.getsource(cintas.ler_s2k)
    assert "from nucleo.chumbadores_s2k import rotulo as nome" in fonte and "is_integer" not in fonte


def test_texto_dos_pontos_e_um_so():
    pytest.importorskip("PySide6")
    from interface.esboco import acoes_guarda_corpo, acoes_tubos
    assert acoes_guarda_corpo._fmt is acoes_tubos._fmt
