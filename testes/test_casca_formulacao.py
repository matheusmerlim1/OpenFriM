"""Análise em CASCAS (27/dez): casca Fina (Kirchhoff) e superfície de referência deslocada (topo/fundo/razão) —
nucleo/casca_config + nucleo/casca_formulacao, conferidas com a teoria de vigas/placas e com o SAP2000 (Shell-Thin).
Em BARRAS nada muda (mesmas flechas de antes)."""
import json
from pathlib import Path

import pytest

from nucleo import casca_config as CC
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.saida_sap import mastan_para_sap6
from nucleo.solver import resolver_1a_ordem

E = 200000.0


def _rodar(m, combo="DEAD"):
    mod, mapa = montar_mastan(m, combo)
    r = resolver_1a_ordem(mod)
    return mod, {j: mastan_para_sap6(r.desloc[n - 1]) for j, n in mapa["juntas"].items()}


def _tira(n=10, L=1000.0, b=100.0, t=10.0):
    """Tira em balanço (casca, ν = 0) no plano XY, engastada em x = 0; devolve (m, nós da ponta)."""
    m = MD.novo_modelo()
    m.materiais["A36"]["E"], m.materiais["A36"]["nu"] = E, 0.0
    MD.definir_secao_area(m, "CH", "casca", "A36", t)
    m.malha_area = 1e6
    a = [MD.adicionar_no(m, L * i / n, 0.0, 0.0) for i in range(n + 1)]
    c = [MD.adicionar_no(m, L * i / n, b, 0.0) for i in range(n + 1)]
    for i in range(n):
        MD.adicionar_area(m, [a[i], a[i + 1], c[i + 1], c[i]], "CH")
    for k in (a[0], c[0]):
        MD.definir_apoio(m, k, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    return m, (a[-1], c[-1])


def test_tracao_excentrica_pela_face_de_baixo():
    """Nós na face de baixo (referência "fundo"): força axial P nos nós = P no plano médio + momento P·t/2 →
    flecha da ponta M·L²/(2EI); no plano médio (padrão) a mesma força não fletiria a tira."""
    L, b, t, P = 1000.0, 100.0, 10.0, 1000.0
    m, ponta = _tira(L=L, b=b, t=t)
    for k in ponta:
        MD.carga_nodal(m, "DEAD", k, [P / 2, 0, 0, 0, 0, 0])
    _, d0 = _rodar(m)
    assert abs(d0[ponta[0]][2]) < 1e-6
    CC.definir_modelo(m, "cascas")
    CC.definir_geral(m, ref="fundo")
    _, d = _rodar(m)
    w = P * t / 2 * L ** 2 / (2 * E * b * t ** 3 / 12)
    assert abs(d[ponta[0]][2]) == pytest.approx(w, rel=0.02)
    giro = P * t / 2 * L / (E * b * t ** 3 / 12)                                   # θ da ponta = M·L/(EI)
    assert d[ponta[0]][0] == pytest.approx(P * L / (E * b * t) + giro * t / 2, rel=0.02)   # face de baixo estica +
    CC.definir_geral(m, ref="topo")
    _, d2 = _rodar(m)
    assert d2[ponta[0]][2] == pytest.approx(-d[ponta[0]][2], rel=1e-6)          # do outro lado: flecha oposta
    CC.definir_area(m, min(m.areas), inv=True)                                   # inverter faces numa área
    assert CC.efetivo(m, min(m.areas))["inv"] is True


def test_em_barras_os_ajustes_nao_entram():
    m, ponta = _tira()
    for k in ponta:
        MD.carga_nodal(m, "DEAD", k, [0, 0, -50.0, 0, 0, 0])
    _, d0 = _rodar(m)
    CC.definir_geral(m, ref="fundo", form="fina")         # configurado, mas o modelo de análise é BARRAS
    CC.definir_area(m, min(m.areas), t=20.0)
    mod, d1 = _rodar(m)
    assert d1[ponta[0]] == pytest.approx(d0[ponta[0]], rel=0, abs=0)
    assert not any(c.get("fina") or c.get("exc") for c in mod.cascas)


def test_espessura_e_material_por_area():
    m, ponta = _tira()
    for k in ponta:
        MD.carga_nodal(m, "DEAD", k, [0, 0, -50.0, 0, 0, 0])
    CC.definir_modelo(m, "cascas")
    _, d10 = _rodar(m)
    for k in m.areas:
        CC.definir_area(m, k, t=20.0)
    mod, d20 = _rodar(m)
    assert {c["t"] for c in mod.cascas} == {20.0}
    assert d10[ponta[0]][2] / d20[ponta[0]][2] == pytest.approx(8.0, rel=0.03)    # flexão ∝ 1/t³


def _placa(n, t, apoio):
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
    for k in m.areas:
        MD.carga_area(m, "DEAD", k, "Gravidade (−Z)", 0.01)
    return m, ids[n // 2, n // 2]


def test_fina_perto_do_shell_thin_do_sap2000():
    """Placa engastada 8 × 8, t = 10 e 100 mm: a Fina fica perto do Shell-Thin do SAP2000 (DKQ) e da teoria de
    Kirchhoff (0,00126·q·a⁴/D) — na espessa (t/a = 0,1) a Fina dá a flecha sem cortante, menor."""
    sap = json.loads(Path(__file__).with_name("erro_casca_sap.json").read_text(encoding="utf-8"))["casos"]
    m, centro = _placa(8, 10.0, "e")
    CC.definir_modelo(m, "cascas")
    CC.definir_geral(m, form="fina")
    _, d = _rodar(m)
    u_thin = sap["p8_e_u_10_thin"]["U"]
    assert abs(d[centro][2] - u_thin) / abs(u_thin) < 0.06
    D = E * 10.0 ** 3 / (12 * (1 - 0.3 ** 2))
    assert abs(d[centro][2]) == pytest.approx(0.00126 * 0.01 * 1000.0 ** 4 / D, rel=0.03)
    m2, c2 = _placa(8, 100.0, "e")
    _, esp = _rodar(m2)
    CC.definir_modelo(m2, "cascas")
    CC.definir_geral(m2, form="fina")
    _, fin = _rodar(m2)
    assert abs(fin[c2][2]) < 0.9 * abs(esp[c2][2])
