"""Rodada 39 de tempo — tamanho e data do arquivo sem abri-lo (nucleo/estado_arquivo): os mesmos st_size e
st_mtime_ns do os.stat (arquivo novo, regravado, vazio, com acento no caminho), None para o que não existe, pasta pelo
os.stat; png_fundo confere os bytes guardados com ela (arquivo regravado por fora não devolve os bytes velhos)."""
import os
import time

from nucleo import estado_arquivo as EA, png_fundo as PF


def test_igual_ao_os_stat(tmp_path):
    pasta = tmp_path / "ação ç"
    pasta.mkdir()
    for k, n in enumerate((0, 1, 70000, 3 * 2 ** 20)):
        p = pasta / f"f{k}.png"
        p.write_bytes(os.urandom(n))
        st = os.stat(p)
        assert EA.marca(p) == (st.st_size, st.st_mtime_ns)
        assert EA.marca(str(p)) == (st.st_size, st.st_mtime_ns)
    time.sleep(0.02)
    p.write_bytes(b"outro")                                # regravado: outra data e outro tamanho
    st = os.stat(p)
    assert EA.marca(p) == (st.st_size, st.st_mtime_ns)
    assert EA.marca(pasta / "nao_existe.png") is None
    assert EA.marca(tmp_path / "nenhuma" / "x.png") is None
    st = os.stat(pasta)
    assert EA.marca(pasta) == (st.st_size, st.st_mtime_ns)


def test_png_fundo_com_a_marca(tmp_path):
    p = tmp_path / "a.png"
    p.write_bytes(b"PNG1")
    PF.guardar_bytes(p, b"PNG1")
    with PF.manter():
        assert PF.tomar(p) == b"PNG1"
        time.sleep(0.02)
        p.write_bytes(b"PNG22")                            # regravado por fora (savefig, cópia)
        assert PF.tomar(p) is None
