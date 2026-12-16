"""Memória de cálculo do andaime no formato da memória de andaime da equipe (SMath) (pedido de 15/dez): pior caso de cada tipo de tubo e de
abraçadeira, quadro-resumo e, no fim, as análises do programa — números e arquivo SMath (.sm)."""
import math
import xml.etree.ElementTree as ET

import pytest

from nucleo import abracadeiras as AB
from nucleo import esboco as S
from nucleo import memoria_andaime as MA
from nucleo import memoria_andaime_sm as MS
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto
from testes.test_simulacoes import app, j  # noqa: F401


def _andaime(tmp_path):
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    P = [(0, 0, 0), (3000, 0, 0), (3000, 1500, 0), (0, 1500, 0)]
    ids = [S.nova_linha(e, P[k], P[(k + 1) % 4])["id"] for k in range(4)]
    T3.nova(m, "andaime", ids[:1], altura=4000.0, nivel=2000.0, vao_c=1500.0, vao_l=1500.0)
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    for n, c in m.juntas.items():
        if abs(c[2] - 4000) < 1:
            M.carga_nodal(m, "LIVE", n, (300, 0, -3000, 0, 0, 0))
    M.definir_combinacao(m, "D+L", [("DEAD", 1.0), ("LIVE", 1.0)])
    return Projeto(tmp_path / "a.$2k", tmp_path / "t", m)


def test_pior_caso_por_tipo_refaz_a_conta_do_programa(tmp_path):
    p = _andaime(tmp_path)
    a = p.verificar_aisc("1a", True, "interno")
    d = MA.dados(p, a, AB.verificar(p, ["D+L"]))
    grupos = [g for g, _ in d["piores"]]
    assert grupos == ["Montantes (colunas)", "Longarinas", "Travessas", "Diagonais"]
    for g, c in d["piores"]:
        assert c["razao"] == max(a[f]["razao"] for f, pp in MA.papeis(p.sap).items() if MA.GRUPOS[pp] == g)
        assert c["fu"] == pytest.approx(c["razao"], rel=1e-6)          # E3 + H1-1 refeitas = AISC do programa
        if c["compressao"]:
            s = c["secao"]
            Fe = math.pi ** 2 * s["E"] / (c["L"] / s["r"]) ** 2
            Fcr = 0.658 ** (s["Fy"] / Fe) * s["Fy"] if s["Fy"] / Fe <= 2.25 else 0.877 * Fe       # E3-2 / E3-3
            assert c["Pa"] == pytest.approx(Fcr * s["A"] / 1.67 / 1e3)
    assert [x["tipo"] for x in d["abracadeiras"]] == ["RA", "SW"]
    assert d["dim"] == {"C": 3000.0, "L": 1500.0, "H": 4000.0, "z0": 0.0}
    sw = d["quadro"][-1]
    assert sw["verificacao"].startswith("Abraçadeira giratória (SW)") and sw["situacao"] == "OK"
    assert d["atende"] and d["fu_max"] == max(q["fu"] for q in d["quadro"])
    assert d["reacao"]["F3"] > 0 and d["peso"] == pytest.approx(MA.peso_tubos(p.sap, list(MA.papeis(p.sap))))


def test_arquivo_smath_com_as_secoes_da_memoria(tmp_path):
    p = _andaime(tmp_path)
    a = p.verificar_aisc("1a", True, "interno")
    ab = AB.verificar(p, ["D+L"])
    arq = MS.gerar(p, tmp_path / "m.sm", MA.dados(p, a, ab), a, None, {"cliente": "CLIENTE X"})
    txt = arq.read_text(encoding="utf-8")
    ET.fromstring(txt)                                                  # XML válido para o SMath
    for s in ("1. Premissas", "2. Resumo executivo", "3. Documentos de referência", "4. Dimensões",
              "5. Resistência dos materiais", "6. Cargas", "7. Verificações", "8. Resumo das verificações",
              "9. Conclusão", "10. Análises do programa", "CLIENTE X", "EN 12811-1", "Tabela 1"):
        assert s in txt, s
    assert "0.877*F.e" in txt or "0.658^" in txt


def test_botao_memoria_do_andaime(j, tmp_path):
    p = _andaime(tmp_path)
    j._carregar(p)
    arq = j.memoria_andaime(str(tmp_path / "rel" / "memoria.sm"), vistas=("Deformada",))
    assert arq.exists() and j.aisc and j.abrac_res
    assert any((tmp_path / "rel" / "imagens").glob("*.png"))
    assert "Deformada" in arq.read_text(encoding="utf-8")              # análises do programa no fim
