"""Selo HMAC dos caches em disco (nucleo/seguranca/selo): pickle de fora (outra chave, sem selo, adulterado) não é
lido — nem chega ao pickle.loads; o que o programa gravou volta igual."""
import os
import pickle

import pytest

from nucleo import cache_disco as CD
from nucleo import pacote_cache as PK
from nucleo.seguranca import selo


class _Bomba:
    """pickle que, se carregado, registra a "execução" (no lugar de um comando de verdade)."""
    rodou = []

    def __reduce__(self):
        return (_Bomba.rodou.append, ("executou",))


class _P:
    pass


@pytest.fixture()
def proj(tmp_path):
    p = _P()
    CD.ativar(p, tmp_path / "cache")
    return p


def test_selar_abrir():
    d = os.urandom(1000)
    s = selo.selar(d)
    assert selo.abrir(s) == d and selo.abrir(bytearray(s)) == d
    assert selo.abrir(d) is None and selo.abrir(b"") is None
    ruim = bytearray(s)
    ruim[-1] ^= 1
    assert selo.abrir(bytes(ruim)) is None


def test_chave_local_criada_uma_vez_e_so_do_usuario(tmp_path, monkeypatch):
    arq = tmp_path / "k" / "chave_cache"
    monkeypatch.setenv(selo.VAR, str(arq))
    selo.esquecer()
    try:
        k = selo.chave()
        assert arq.read_bytes() == k and len(k) == 32
        selo.esquecer()
        assert selo.chave() == k                                  # relida, não trocada
        s = selo.selar(b"x")
        monkeypatch.setenv(selo.VAR, str(tmp_path / "outra"))
        assert selo.abrir(s) is None                              # outra máquina/usuário: não abre
    finally:
        selo.esquecer()


def test_cache_disco_ignora_pickle_de_fora(proj):
    CD.gravar(proj, "rodadas", "a" * 16, {"x": [1, 2]})
    assert CD.ler(proj, "rodadas", "a" * 16) == {"x": [1, 2]}
    arq = CD._arq(proj, "rodadas", "b" * 16)
    _Bomba.rodou.clear()
    arq.write_bytes(pickle.dumps(_Bomba()))                       # .pkl posto por outro na pasta do cache
    assert CD.ler(proj, "rodadas", "b" * 16) is None and not _Bomba.rodou
    arq.write_bytes(selo.MAGICA + b"\0" * 32 + pickle.dumps(_Bomba()))   # selo falso
    assert CD.ler(proj, "rodadas", "b" * 16) is None and not _Bomba.rodou
    a = CD._arq(proj, "rodadas", "a" * 16)
    b = bytearray(a.read_bytes())
    b[-3] ^= 1                                                    # o nosso, adulterado
    a.write_bytes(bytes(b))
    assert CD.ler(proj, "rodadas", "a" * 16) is None


def test_pacote_ignora_indice_e_partes_de_fora(tmp_path):
    pasta = tmp_path / "figuras"
    e = PK.Escritor(pasta, 2)
    e.parte("k1", 0, b"meta")
    e.parte("k1", 1, b"png")
    arq = e.fechar()
    PK.esquecer()
    assert PK.ler(pasta, "k1") == (b"meta", b"png")
    b = bytearray(arq.read_bytes())
    b[len(PK.CABECA) + selo.TAM + 1] ^= 1                         # a parte 0 adulterada: o item não volta
    arq.write_bytes(bytes(b))
    PK.esquecer()
    assert PK.ler(pasta, "k1") is None
    _Bomba.rodou.clear()                                          # índice de pickle sem selo (pacote de fora)
    ind = pickle.dumps(_Bomba())
    fora = pasta / f"pacote-1-1{PK.EXT}"
    fora.write_bytes(PK.CABECA + ind + len(PK.CABECA).to_bytes(8, "little") + PK.FIM)
    PK.esquecer()
    assert PK.ler_indice(fora) is None and not _Bomba.rodou
