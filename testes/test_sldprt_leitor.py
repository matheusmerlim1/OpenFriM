"""ler_sldprt (nucleo.sldprt.leitor): arquivo inteiro → propriedades, lista de corte, corpos e membros ligados aos
itens da lista de corte; e a conversão para o dicionário de nucleo.leitor_sw."""
import json
from pathlib import Path

import pytest

from nucleo.sldprt import dados_leitor_sw, ler_sldprt
from nucleo.sldprt import sintetico as S

REAL = Path(r"C:\SolidworksDB\Weldment Profiles\Fiber\F0257-01.SLDPRT")
TEE = [(-50, 0), (-50, -10), (-5, -10), (-5, -100), (5, -100), (5, -10), (50, -10), (50, 0)]
TUBO = [("C", 0, 0, 30.15), ("C", 0, 0, 26.65)]


@pytest.fixture
def arquivo(tmp_path):
    xts = [S.xt_prisma([TEE], 1500, corpo=3, base_indice=10),
           S.xt_prisma([TEE], 1500, origem=(0, 1000, 0), corpo=4, base_indice=2000),
           S.xt_prisma(TUBO, 800, origem=(0, 500, 0), eixo=(0, 0, 1), corpo=5, base_indice=4000),
           S.xt_prisma([[(0, 0), (400, 0), (400, 300), (0, 300)]], 12, origem=(0, 0, 900), eixo=(0, 0, 1),
                       corpo=6, base_indice=6000)]
    itens = [{"nome": "Item1", "comprimento": 1500, "descricao": "PERFIL T 100x100", "quantidade": 2,
              "material": "ASTM A36"},
             {"nome": "Item2", "comprimento": 1500, "descricao": "OUTRO", "quantidade": 1},
             {"nome": "Item3", "comprimento": 800, "descricao": "TUBO Ø2'' SCH. 40", "quantidade": 1}]
    p = tmp_path / "peca.SLDPRT"
    p.write_bytes(S.sldprt(xts, itens, {"Material": "ASTM A572"}))
    return p


def test_ler_sldprt_sintetico(arquivo):
    r = ler_sldprt(arquivo)
    json.dumps(r)                                                 # só tipos do Python
    assert r["propriedades"] == {"Material": "ASTM A572"} and not r["avisos"]
    assert r["parasolid"]["tipo"] == "partition"
    assert len(r["corpos"]) == 4 and len(r["membros"]) == 3 and len(r["chapas"]) == 1
    por = {m["corpo"]: m for m in r["membros"]}
    assert por[3]["perfil"] == por[4]["perfil"] == "PERFIL T 100x100"      # 2 corpos iguais = quantidade 2
    assert por[3]["ligacao"] == "comprimento e quantidade" and por[3]["material"] == "ASTM A36"
    assert por[5]["perfil"] == "TUBO Ø2'' SCH. 40" and por[5]["secao"]["D"] == pytest.approx(60.3)
    assert r["chapas"][0]["comprimento"] == pytest.approx(12)


def test_dados_leitor_sw_agrupa_por_perfil(arquivo):
    d = dados_leitor_sw(ler_sldprt(arquivo))
    assert d["material"] == "ASTM A572"
    nomes = {g["perfil"]: len(g["barras"]) for g in d["membros"]}
    assert nomes == {"PERFIL T 100x100": 2, "TUBO Ø2'' SCH. 40": 1}
    assert all(g["segs"] and all(b["corte"] for b in g["barras"]) for g in d["membros"])


def test_dados_leitor_sw_vira_modelo(arquivo):
    from nucleo import leitor_sw as LS
    m, res = LS.modelo_de_sw(dados_leitor_sw(ler_sldprt(arquivo)))
    assert len(res["barras"]) == 3
    assert not [a for a in res["avisos"] if "encaixou" in a]


def test_arquivo_sem_secoes(tmp_path):
    p = tmp_path / "vazio.SLDPRT"
    p.write_bytes(b"nada aqui")
    r = ler_sldprt(p)
    assert r["membros"] == [] and r["avisos"]


def test_arquivo_real():
    if not REAL.exists():
        pytest.skip("arquivo do SOLIDWORKS de exemplo ausente nesta máquina")
    r = ler_sldprt(REAL)
    assert len(r["secoes"]) == 46 and len(r["membros"]) == 38 and not r["chapas"]
    assert r["propriedades"]["Material"] == "ASTM A36"
    assert all(m.get("ligacao") == "comprimento e quantidade" for m in r["membros"])
