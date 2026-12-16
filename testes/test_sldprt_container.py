"""Contêiner dos arquivos do SOLIDWORKS 2015+ (nucleo.sldprt.container): nomes ofuscados, deflate cru, blocos livres
ignorados e diretório no fim — com arquivo sintético e, se existir nesta máquina, um arquivo real."""
import struct
import zlib
from pathlib import Path

import pytest

from nucleo.sldprt import container as C

REAL = Path(r"C:\SolidworksDB\Weldment Profiles\Fiber\F0257-01.SLDPRT")


@pytest.mark.parametrize("k", range(1, 8))
def test_nome_ofuscado_volta_para_ascii(k):
    nome = "Contents/Config-0-Partition"
    assert C.nome_legivel(C.ofuscar_nome(nome, k)) == nome


def test_nome_ilegivel_ou_vazio_da_none():
    assert C.nome_legivel(b"") is None
    assert C.nome_legivel(b"\x00\x00\x00") is None


def test_secoes_do_conteiner_sintetico():
    itens = {"Contents/DisplayLists": b"malha" * 50, "Header2": b"\x01\x02" * 10, "docProps/custom.xml": b"<a/>",
             "ThirdPty/Vazio": b""}
    dados = C.montar(itens, k=3)
    secs = C.secoes(dados)
    assert [s["nome"] for s in secs] == list(itens)
    assert {s["nome"]: s["dados"] for s in secs} == itens


def test_bloco_livre_com_mesmo_nome_e_ignorado():
    """O bloco livre (tamanho original que não confere) do começo não substitui a seção válida."""
    dados = C.montar({"Contents/DisplayLists": b"certo" * 20}, lixo=True)
    assert C.secoes(dados)[0]["dados"] == b"certo" * 20


def test_nome_repetido_vale_o_apontado_pelo_diretorio():
    nb = C.ofuscar_nome("Header2")

    def registro(dado):
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        z = c.compress(dado) + c.flush()
        return C.MARCADOR + bytes(8) + struct.pack("<III", len(z), len(dado), len(nb)) + nb + z

    r1, r2 = registro(b"novo"), registro(b"velho")
    pos_novo = 20
    corpo = bytes(20) + r1 + r2
    dire = C.MARCADOR + bytes(8) + struct.pack("<III", 0, 4, len(nb)) + bytes(12) + struct.pack(
        "<I", pos_novo - 12) + nb
    assert C.secoes(corpo + dire)[0]["dados"] == b"novo"
    assert C.secoes(corpo)[0]["dados"] == b"velho"          # sem diretório: a última válida


def test_ler_secoes_de_arquivo(tmp_path):
    p = tmp_path / "x.SLDPRT"
    p.write_bytes(C.montar({"PreviewPNG": b"\x89PNG" + bytes(30)}))
    assert C.ler_secoes(p) == {"PreviewPNG": b"\x89PNG" + bytes(30)}


def test_arquivo_real_tem_particao_e_lista_de_corte():
    if not REAL.exists():
        pytest.skip("arquivo do SOLIDWORKS de exemplo ausente nesta máquina")
    s = C.ler_secoes(REAL)
    assert len(s) == 46
    assert "Contents/Config-0-Partition" in s and "docProps/Config-0-Cutlist-Properties.xml" in s
    assert s["PreviewPNG"].startswith(b"\x89PNG")
