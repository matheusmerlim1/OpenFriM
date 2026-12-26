"""Erros 15 (3): cascas (placa quadrada) do programa × SAP2000 26 — comparação registrada, sem correção.

Placa 1 000 × 1 000 mm (A36, E = 200 000, ν = 0,3), malha n × n de áreas, bordas apoiadas (w = 0) ou engastadas,
q = 0,01 N/mm² ou P = 10 kN no centro, t = 10 (fina) e 100 mm (espessa). SAP2000: instância própria oculta, Shell-Thick
e Shell-Thin (o programa só tem a casca espessa — Mindlin MITC4; Shell-Thin lido vira a espessa). Valores em
erro_casca_sap.json. Medido (|OF − SAP| / SAP, deslocamento do centro):
- apoiada, carga uniforme: 0,3 % (8 × 8), 0,9 % (4 × 4) — Kirchhoff 0,00406·q·a⁴/D = 2,217 mm; OF 2,210, SAP 2,217;
- engastada 8 × 8: 3,2 % (t = 10) e 3,6 % (t = 100) — Kirchhoff 0,688 mm: OF 0,684 (−0,6 %), SAP 0,707 (+2,8 %);
  Mindlin t/a = 0,1 (0,00150·q·a⁴/D = 0,000819 mm): OF 0,00081, SAP 0,00084 — o programa fica mais perto da teoria;
  as reações de canto da engastada também diferem (SAP2000 −0,65 kN no canto, teoria ≈ 0, OF 0,05);
- Shell-Thin do SAP2000 (DKQ): 5 % na engastada 8 × 8 (17–24 % em 4 × 4).
Diferença de formulação dos elementos (converge com a malha), não erro de conta. O teste segura o programa nessas
diferenças (ganho/piora aparece aqui)."""
import json
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erro_casca_sap.json").read_text(encoding="utf-8"))["casos"]
# caso → maior |OF − SAP| / SAP do deslocamento do centro medido (+ folga de 0,3 ponto)
TOL = {"p8_s_u_10": 0.006, "p4_s_u_10": 0.012, "p8_s_p_10": 0.017, "p8_e_u_10": 0.035, "p8_e_u_100": 0.039,
       "p8_e_p_10": 0.036, "p8_e_u_10_thin": 0.054, "p4_s_u_100": 0.032}


def _placa(n, apoio, carga, t):
    from nucleo import modelador as MD
    a = 1000.0
    m = MD.novo_modelo()
    MD.definir_secao_area(m, "CH", "casca", "A36", t)
    m.malha_area = a / n
    ids = {(i, j): MD.adicionar_no(m, a * i / n, a * j / n, 0.0) for i in range(n + 1) for j in range(n + 1)}
    for i in range(n):
        for j in range(n):
            MD.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
    for (i, j), k in ids.items():
        if i in (0, n) or j in (0, n):
            MD.definir_apoio(m, k, (True, True, True, False, False, False) if apoio == "s" else (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    if carga == "u":
        for k in m.areas:
            MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", 0.01)
    else:
        MD.carga_nodal(m, "DEAD", ids[n // 2, n // 2], [0, 0, -10000.0, 0, 0, 0])
    return m, ids[n // 2, n // 2]


@pytest.mark.parametrize("caso", sorted(TOL))
def test_deslocamento_do_centro_perto_do_sap(tmp_path, caso):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos
    p = caso.split("_")
    m, centro = _placa(int(p[0][1:]), p[1], p[2], float(p[3]))
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")       # arquivo do programa (com casca)
    r = pj.rodar("DEAD", "1a", "interno")
    u = {x["Joint"]: float(x["U3"]) for x in tabela_deslocamentos(pj.sap, pj.mapa("DEAD"), r.final, "DEAD")}
    assert abs(u[centro] - SAP[caso]["U"]) / abs(SAP[caso]["U"]) <= TOL[caso]
