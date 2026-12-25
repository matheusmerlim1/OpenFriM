"""PNG guardados para o Word (nucleo/png_fundo.guardar_bytes/tomar, r26) eram devolvidos pelo caminho, sem olhar o
arquivo (25/dez): bytes não tomados (figura que o Word não usou, memória do andaime em SMath, que nunca toma) ficavam
até o fim da próxima memória do Word (até 300 MB), e um arquivo regravado nesse meio por outro caminho (savefig,
cópia, outra ferramenta) entrava no Word com a imagem VELHA. Agora cada bytes guardado leva o tamanho e a data do
arquivo e tomar() só os devolve se o arquivo ainda é aquele; a memória do andaime solta os guardados no fim."""
import os
import time

import numpy as np

from nucleo import png_fundo as PF


def test_arquivo_regravado_nao_devolve_bytes_velhos(tmp_path):
    PF.soltar_bytes()
    p = tmp_path / "f.png"
    PF.gravar(np.zeros((20, 30, 3), np.uint8), p)               # fora do lote: grava e guarda
    velho = p.read_bytes()
    PF.gravar(np.full((20, 30, 3), 200, np.uint8), tmp_path / "g.png")
    novo = (tmp_path / "g.png").read_bytes()
    time.sleep(0.02)
    p.write_bytes(novo)                                         # outro caminho regrava o arquivo
    assert novo != velho and PF.tomar(p) is None               # lê do disco (o atual)
    assert PF.tomar(tmp_path / "g.png") == novo                 # o que não mudou continua vindo da memória
    PF.soltar_bytes()


def test_mesmo_tamanho_outra_data(tmp_path):
    PF.soltar_bytes()
    p = tmp_path / "f.png"
    p.write_bytes(b"abcdefgh")
    PF.guardar_bytes(p, b"abcdefgh")
    st = os.stat(p)
    p.write_bytes(b"ABCDEFGH")
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
    assert PF.tomar(p) is None
    p.write_bytes(b"12345678")
    PF.guardar_bytes(p, b"x")                                   # bytes que não são os do arquivo: não guarda
    assert PF.tomar(p) is None and PF._bytes == {}


def test_memoria_do_andaime_solta_os_guardados():
    import inspect
    from interface.janela import memoria_andaime
    assert "PF.soltar_bytes()" in inspect.getsource(memoria_andaime)
