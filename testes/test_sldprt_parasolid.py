"""Parasolid binário da partição (nucleo.sldprt.parasolid): blocos zlib, cabeçalho, ponteiros de 2/4 bytes e nós
validados por ponteiros cruzados — com partições sintéticas e, se existir, um arquivo real."""
import struct
from pathlib import Path

import pytest

from nucleo.sldprt import container as C
from nucleo.sldprt import parasolid as X
from nucleo.sldprt import sintetico as S

REAL = Path(r"C:\SolidworksDB\Weldment Profiles\Fiber\F0257-01.SLDPRT")
RET = [[(0, 0), (100, 0), (100, 50), (0, 50)]]


def test_particao_junta_os_blocos_e_para_nas_deltas():
    xt = S.xt_prisma(RET, 1000)
    sec = S.secao_particao(xt, bloco=300, resto=128)
    deltas = b"\x00" * 20 + b"PS\x00\x00\x00<: TRANSMIT FILE (deltas)"      # bloco seguinte: ignorado
    assert X.particao(sec + deltas) == xt
    assert X.particao(S.secao_particao(xt)) == xt


def test_cabecalho():
    cab = X.cabecalho(S.CABECALHO)
    assert cab == {"tipo": "partition", "versao": 3401254, "esquema": "SCH_3401254_34101_13006"}
    assert X.cabecalho(b"lixo")["tipo"] == ""


@pytest.mark.parametrize("v", [2, 0x7FFF, 0x8000, 40000, 0x12345])
def test_ponteiro_de_2_ou_4_bytes(v):
    dado = S._Escritor.ptr(v) + struct.pack(">i", 7)
    (idx, n), fim = X._ler(dado, 0, "i")
    assert idx == v and n == 7 and fim == len(dado)


def test_ler_passa_do_fim_da_none():
    assert X._ler(b"\x00", 0, "") is None
    assert X._ler(b"\x00\x05\x00", 0, "i") is None


@pytest.mark.parametrize("base", [10, 40000])
def test_nos_do_prisma_sintetico(base):
    N = X.nos(S.xt_prisma(RET, 1000, origem=(10, 20, 30), base_indice=base))
    assert {k: len(v) for k, v in N.items()} == {"pontos": 8, "vertices": 8, "fins": 24, "arestas": 12,
                                                 "lacos": 6, "faces": 6, "cascas": 1, "curvas": 12,
                                                 "superficies": 6}
    assert {c["tipo"] for c in N["curvas"].values()} == {"reta"}
    assert {s["tipo"] for s in N["superficies"].values()} == {"plano"}
    xs = sorted(p["pos"][0] for p in N["pontos"].values())
    assert xs[0] == pytest.approx(0.010) and xs[-1] == pytest.approx(1.010)       # metro


def test_tubo_sintetico_tem_circulos_e_cilindros_sem_vertices():
    N = X.nos(S.xt_prisma([("C", 0, 0, 30), ("C", 0, 0, 25)], 500))
    assert not N["vertices"]
    assert sorted(round(c["raio"], 6) for c in N["curvas"].values()) == [0.025, 0.025, 0.03, 0.03]
    assert sorted(s["tipo"] for s in N["superficies"].values()) == ["cilindro", "cilindro", "plano", "plano"]


def test_lixo_parecido_com_no_nao_entra():
    """Código de ponto seguido de valores impossíveis (vetor não unitário, sentido inválido) é descartado."""
    xt = S.CABECALHO + b"\x00\x1e\x00\x10" + struct.pack(">i", 1) + b"\x00\x01" * 5 + b"+" + struct.pack(
        ">6d", 0, 0, 0, 2, 0, 0) + b"\x00\x32\x00\x11" + struct.pack(">i", 1) + b"\x00\x01" * 5 + b"?"
    assert list(X._candidatos(xt, 30)) == []
    assert list(X._candidatos(xt, 50)) == []


def test_arquivo_real():
    if not REAL.exists():
        pytest.skip("arquivo do SOLIDWORKS de exemplo ausente nesta máquina")
    xt = X.particao(C.ler_secoes(REAL)["Contents/Config-0-Partition"])
    assert X.cabecalho(xt) == {"tipo": "partition", "versao": 3301260, "esquema": "SCH_3301260_33103_13006"}
    N = X.nos(xt)
    assert len(N["vertices"]) == len(N["pontos"]) == 1164
    assert len(N["arestas"]) == 1746 and len(N["faces"]) == 658 and len(N["cascas"]) == 38
