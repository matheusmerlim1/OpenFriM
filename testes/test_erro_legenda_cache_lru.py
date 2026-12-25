"""Escalas de cores guardadas na sessão (nucleo.legenda_cache): ao chegar a MAX_MEMO (400) o _memo era apagado
inteiro — a memória seguinte refazia todas as escalas, inclusive as que acabavam de ser usadas. Agora descarta só as
usadas há mais tempo (LRU) e a leitura conta como uso (25/dez)."""
import threading

import pytest


@pytest.fixture
def lc(monkeypatch):
    from nucleo import legenda_cache as LC
    monkeypatch.setattr(LC, "MAX_MEMO", 5)
    LC._memo.clear()
    yield LC
    LC._memo.clear()


def test_descarta_so_as_mais_antigas(lc):
    for k in range(5):
        lc.gravar(f"k{k}", bytes([k]))
    assert lc.ler("k0") == b"\x00"                       # k0 usada agora: k1 passa a ser a mais antiga
    lc.gravar("k5", b"\x05")
    assert len(lc._memo) == 5
    assert lc.ler("k1") is None                          # só a mais antiga saiu
    assert [lc.ler(f"k{k}") for k in (0, 2, 3, 4, 5)] == [bytes([k]) for k in (0, 2, 3, 4, 5)]


def test_regravar_nao_duplica(lc):
    for _ in range(3):
        lc.gravar("a", b"1")
    lc.gravar("a", b"2")
    assert list(lc._memo) == ["a"] and lc.ler("a") == b"2"


def test_threads(lc):
    def trabalho(i):
        for k in range(300):
            lc.gravar(f"{i}-{k % 9}", b"x")
            lc.ler(f"{(i + 1) % 4}-{k % 9}")
    ts = [threading.Thread(target=trabalho, args=(i,)) for i in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(lc._memo) <= 5
