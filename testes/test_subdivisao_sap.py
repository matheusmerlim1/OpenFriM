"""Subdivisão das barras (malha de cálculo, trechos ≤ 500 mm) × SAP2000 26.3 (23/dez): modelos genéricos rodados no
SAP2000 (instância própria) com a malha do usuário (AutoMesh só nos nós, sem comprimento máximo) e com MaxLength =
500 mm. Os números abaixo são do SAP2000 (N, mm; kN, kN·m na saída).

- 1ª ordem: a barra é exata (Timoshenko com carga no vão) — subdividir não muda reação, deslocamento nem esforço
  nas pontas; só dá mais estações no diagrama. Igual ao SAP2000 nos dois casos.
- 2ª ordem e flambagem: a subdivisão muda o resultado. Com a MESMA malha o solver interno dá o SAP2000 (λ igual a
  0,01 %); a malha de 500 mm do programa é mais fina que a do SAP2000 sem malha (1 elemento por barra), que
  superestima a carga crítica (pilar birrotulado: 12/π² = +21,6 %; pilar engastado-rotulado do pórtico: +50 %).
- Regressão: pilar desenhado no plano XZ com carga distribuída em Y (fora do plano): o atalho do pórtico plano
  travava UZ/RX/RY e a carga sumia (giro 0 contra 0,000976 rad do SAP2000)."""
import numpy as np
import pytest

from nucleo.conversor_sap import ler_sap
from nucleo.opensees import OPENSEES
from nucleo.projeto import Projeto
from nucleo.sap.mastan import montar_mastan
from nucleo.solver import flambagem_elastica, resolver_1a_ordem

SEC = {"W200": "t3=200   t2=150   tf=10   tw=6   Area=4080   TorsConst=108487,84   I33=30016000   I22=5628240"
                "   AS2=1200   AS3=2500   S33Top=300160   S33Bot=300160   S22Left=75043,2   S22Right=75043,2"
                "   Z33=333600   Z22=114120   R33=85,77215600122244   R22=37,1412249156553",
       "W150": "t3=150   t2=100   tf=8   tw=5   Area=2270   TorsConst=37865,0967   I33=9076676,667   I22=1334729,167"
               "   AS2=750   AS3=1333,333"}


def _s2k(juntas, apoios, barras, nodais=(), dist=(), pontuais=()):
    o = ['TABLE:  "PROGRAM CONTROL"', '   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"',
         'TABLE:  "JOINT COORDINATES"']
    o += [f"   Joint={n}   CoordSys=GLOBAL   CoordType=Cartesian   XorR={x}   Y={y}   Z={z}" for n, (x, y, z) in
          juntas.items()]
    o += ['TABLE:  "JOINT RESTRAINT ASSIGNMENTS"']
    o += [f"   Joint={n}   " + "   ".join(f"{g}={'Yes' if g in r else 'No'}" for g in ("U1", "U2", "U3", "R1", "R2",
                                                                                     "R3")) for n, r in apoios.items()]
    o += ['TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"',
          "   Material=A36   UnitWeight=0   UnitMass=0   E1=200000   G12=76923,0769230769   U12=0,3   A1=1,17E-05",
          'TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"', "   Material=A36   Fy=250   Fu=400   EffFy=275   EffFu=440",
          'TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"']
    o += [f'   SectionName={s}   Material=A36   Shape="I/Wide Flange"   {SEC[s]}' for s in sorted({b[2] for b in
                                                                                             barras.values()})]
    o += ['TABLE:  "CONNECTIVITY - FRAME"'] + [f"   Frame={f}   JointI={i}   JointJ={j}" for f, (i, j, _) in
                                               barras.items()]
    o += ['TABLE:  "FRAME SECTION ASSIGNMENTS"'] + [f"   Frame={f}   AnalSect={s}" for f, (_, _, s) in barras.items()]
    o += ['TABLE:  "LOAD PATTERN DEFINITIONS"', "   LoadPat=CARGA   DesignType=Dead   SelfWtMult=0",
          'TABLE:  "LOAD CASE DEFINITIONS"', "   Case=CARGA   Type=LinStatic",
          'TABLE:  "CASE - STATIC 1 - LOAD ASSIGNMENTS"', '   Case=CARGA   LoadType="Load pattern"   LoadName=CARGA'
          '   LoadSF=1', 'TABLE:  "JOINT LOADS - FORCE"']
    o += [f"   Joint={n}   LoadPat=CARGA   CoordSys=GLOBAL   F1={F[0]}   F2={F[1]}   F3={F[2]}   M1=0   M2=0   M3=0"
          for n, F in nodais]
    o += ['TABLE:  "FRAME LOADS - DISTRIBUTED"']
    o += [f"   Frame={f}   LoadPat=CARGA   CoordSys=GLOBAL   Type=Force   Dir={d}   DistType=RelDist   RelDistA={a}"
          f"   RelDistB={b}   FOverLA={qa}   FOverLB={qb}".replace(".", ",") for f, d, a, b, qa, qb in dist]
    o += ['TABLE:  "FRAME LOADS - POINT"']
    o += [f"   Frame={f}   LoadPat=CARGA   CoordSys=GLOBAL   Type=Force   Dir={d}   DistType=RelDist   RelDist={x}"
          f"   Force={F}".replace(".", ",") for f, d, x, F in pontuais]
    o += ['TABLE:  "COMBINATION DEFINITIONS"', '   ComboName=C1   ComboType="Linear Add"   CaseName=CARGA'
          '   ScaleFactor=1   SteelDesign=Strength', "END TABLE DATA", ""]
    return "\n".join(o)


ENG = "U1 U2 U3 R1 R2 R3"
PILAR = _s2k({1: (0, 0, 0), 2: (0, 0, 5000)}, {1: "U1 U2 U3 R3", 2: "U1 U2"}, {1: (1, 2, "W150")},
             nodais=[(2, (0, 0, -50000))], dist=[(1, "Y", 0, 1, 0.05, 0.05)])
PORTICO = _s2k({1: (0, 0, 0), 2: (0, 0, 4000), 3: (6000, 0, 0), 4: (6000, 0, 4000)},
               {1: ENG, 3: ENG, 2: "U2", 4: "U2"}, {1: (1, 2, "W200"), 2: (3, 4, "W200"), 3: (2, 4, "W200")},
               nodais=[(2, (20000, 0, -300000)), (4, (0, 0, -300000))], dist=[(3, "Gravity", 0, 1, 20, 20)])
CARGAS = _s2k({1: (0, 0, 0), 2: (6000, 0, 0), 3: (0, 3000, 0), 4: (4000, 3000, 0), 5: (0, 6000, 0),
               6: (0, 6000, 3000)}, {1: "U1 U2 U3 R1", 2: "U2 U3", 3: ENG, 4: ENG, 5: ENG},
              {"VA": (1, 2, "W200"), "VB": (3, 4, "W200"), "PC": (5, 6, "W200")}, nodais=[(6, (0, 0, -50000))],
              dist=[("VA", "Gravity", 0.2, 0.7, 5, 15), ("VA", "Gravity", 0, 1, 3, 3), ("VB", "Gravity", 0, 1, 0, 10),
                    ("PC", "X", 0, 1, 2, 6)], pontuais=[("VA", "Gravity", 0.35, 20000)])


def _proj(tmp_path, nome, txt):
    arq = tmp_path / f"{nome}.$2k"
    arq.write_text(txt, encoding="utf-8")
    return Projeto.abrir(arq, tmp_path / f"t_{nome}")


def _juntas(p, rod):
    return {str(p.sap.nome_junta(d["Joint"])): d for d in p.deslocamentos_juntas(rod)}


def _reacoes(p, rod):
    return {str(p.sap.nome_junta(d["Joint"])): d for d in p.reacoes(rod)}


def test_carga_distribuida_fora_do_plano_nao_some(tmp_path):
    """Pilar birrotulado de 5 m no plano XZ com 0,05 N/mm em Y: SAP2000 R1 = ±0,000975541 rad, M2 no meio
    = q·L²/8 = 0,15625 kN·m. Antes o solver interno dava giro 0 (atalho do pórtico plano)."""
    p = _proj(tmp_path, "pilar", PILAR)
    rod = p.rodar("C1", "1a", "interno")
    d = _juntas(p, rod)
    assert d["2"]["R1"] == pytest.approx(0.000975541230274557, rel=1e-4)
    assert d["1"]["R1"] == pytest.approx(-0.000975541230274557, rel=1e-4)
    m2 = max(abs(float(e["M2"])) for e in p.esforcos(rod))
    assert m2 == pytest.approx(0.15625, rel=1e-4)


@pytest.mark.parametrize("nome", ["portico", "cargas"])
def test_1a_nao_depende_da_subdivisao(tmp_path, nome):
    """1ª ordem: malha de 500 mm × sem subdividir (só nos nós e nas quebras de carga) — deslocamentos dos nós do
    modelo e esforços nas pontas das barras iguais (a barra de Timoshenko com a carga do vão é exata)."""
    m = ler_sap(_proj(tmp_path, nome, {"portico": PORTICO, "cargas": CARGAS}[nome]).arquivo)
    res = []
    for tr in (500.0, 1e12):
        mod, mapa = montar_mastan(m, "C1", trecho_max=tr)
        r = resolver_1a_ordem(mod)
        d = np.array([r.desloc[mapa["juntas"][j] - 1] for j in sorted(m.juntas)])
        pontas = np.array([np.r_[r.esforcos[v["elementos"][0] - 1][:6], r.esforcos[v["elementos"][-1] - 1][6:]]
                           for _, v in sorted(mapa["barras"].items())])
        res.append((d, pontas, len(mod.nos)))
    assert res[0][2] > res[1][2]                              # a malha de 500 mm tem mais nós
    np.testing.assert_allclose(res[0][0], res[1][0], rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(res[0][1], res[1][1], rtol=1e-9, atol=1e-6)


def test_1a_igual_ao_sap(tmp_path):
    """Pórtico (vão 6 m, pilares 4 m) e vigas/pilar com carga trapezoidal, triangular e pontual — SAP2000 26.3."""
    p = _proj(tmp_path, "portico", PORTICO)
    rod = p.rodar("C1", "1a", "interno")
    d, r = _juntas(p, rod)["2"], _reacoes(p, rod)["1"]
    assert (d["U1"], d["U3"], d["R2"]) == pytest.approx((14.851170370, -1.738691891, 0.010442348), rel=1e-4)
    assert (r["F1"], r["F3"], r["M2"]) == pytest.approx((6.475488036, 354.693145682, -2.720899801), rel=1e-4)
    p = _proj(tmp_path, "cargas", CARGAS)
    rod = p.rodar("C1", "1a", "interno")
    R, d = _reacoes(p, rod), _juntas(p, rod)
    assert (R["1"]["F3"], R["2"]["F3"]) == pytest.approx((37.25, 30.75), rel=1e-4)
    assert (R["3"]["F3"], R["3"]["M2"], R["4"]["M2"]) == pytest.approx((6.031005032, -5.395343397, 7.937989936),
                                                                       rel=1e-4)
    assert (R["5"]["F1"], R["5"]["M2"]) == pytest.approx((-12.0, -21.0), rel=1e-4)
    assert (d["6"]["U1"], d["6"]["U3"]) == pytest.approx((8.548062367, -0.183823529), rel=1e-4)
    va = {round(float(e["Station"]), 3): e for e in p.esforcos(rod) if p.sap.nome_barra(e["Frame"]) == "VA"}
    assert (float(va[0.0]["V2"]), float(va[2100.0]["M3"])) == pytest.approx((-37.25, 69.18), rel=1e-4)


def test_cortante_dos_dois_lados_da_carga_pontual(tmp_path):
    """Viga VA (6 m) com 20 kN a 0,35·L: o SAP2000 dá DUAS linhas em x = 2100 mm, V2 = −25,1 (antes da carga) e
    −5,1 kN (depois), com o mesmo M3 = 69,18 kN·m; antes o programa dava só −25,1. Nas outras estações internas
    (malha de 500 mm, sem força concentrada) segue uma linha só, como o SAP2000 sem malha."""
    p = _proj(tmp_path, "cargas", CARGAS)
    for motor in ("interno",) + (("opensees",) if OPENSEES.exists() else ()):
        rod = p.rodar("C1", "1a", motor)
        va = [e for e in p.esforcos(rod) if p.sap.nome_barra(e["Frame"]) == "VA"]
        xs = [round(float(e["Station"]), 3) for e in va]
        assert [x for x in xs if xs.count(x) > 1] == [2100.0, 2100.0]
        a, b = (e for e in va if round(float(e["Station"]), 3) == 2100.0)
        assert (float(a["V2"]), float(b["V2"])) == pytest.approx((-25.1, -5.1), abs=1e-3)
        assert float(a["M3"]) == pytest.approx(float(b["M3"])) == pytest.approx(69.18, rel=1e-4)


# λ do SAP2000 (caso Buckling com as cargas de C1): sem malha (AutoMesh só nos nós, como os modelos do usuário) e com
# MaxLength = 500 mm (a malha do programa)
LAMBDA_SAP = {"pilar": (2.56268, 2.1056022881), "portico": (5.7843972550, 3.8612253923),
              "cargas": (6.2102272366, 6.1622632174)}


@pytest.mark.parametrize("nome", sorted(LAMBDA_SAP))
def test_flambagem_igual_ao_sap_com_a_mesma_malha(tmp_path, nome):
    """Malha do programa (500 mm) = SAP2000 com MaxLength 500 mm; sem subdividir = SAP2000 sem malha. A diferença
    entre as duas é a discretização (o SAP2000 sem malha superestima λ), não o elemento. OpenSees (23/dez): era
    +0,6 % a +2,3 % (KG só P-Δ do printA); agora N do OpenSees + KG consistente = SAP2000."""
    p = _proj(tmp_path, nome, {"pilar": PILAR, "portico": PORTICO, "cargas": CARGAS}[nome])
    sem, com = LAMBDA_SAP[nome]
    assert p.rodar("C1", "flamb", "interno").final.fator_carga == pytest.approx(com, rel=5e-3)
    if OPENSEES.exists():
        assert p.rodar("C1", "flamb", "opensees").final.fator_carga == pytest.approx(com, rel=5e-3)
    mod, _ = montar_mastan(p.sap, "C1", trecho_max=1e12)
    fat, _ = flambagem_elastica(mod)
    assert min(f for f in fat if f > 0) == pytest.approx(sem, rel=5e-3)


def test_2a_portico_igual_ao_sap_pdelta(tmp_path):
    """P-Delta do SAP2000 (caso não linear, MaxLength 500 mm): topo U1 = 17,384 mm (1ª ordem 14,851),
    M2 nas bases −5,001 e −49,943 kN·m."""
    p = _proj(tmp_path, "portico", PORTICO)
    rod = p.rodar("C1", "2a", "interno")
    R = _reacoes(p, rod)
    assert _juntas(p, rod)["2"]["U1"] == pytest.approx(17.384198178, rel=5e-3)
    assert (R["1"]["M2"], R["3"]["M2"]) == pytest.approx((-5.001417486, -49.942583744), abs=0.25)   # 0,5 % do maior


BALANCO = _s2k({1: (0, 0, 0), 2: (3000, 0, 0)}, {1: ENG}, {1: (1, 2, "W200")},
               nodais=[(2, (-100000, 1000, -10000))], dist=[(1, "Gravity", 0, 1, 2, 2)])


@pytest.mark.parametrize("motor", ["interno", pytest.param("opensees", marks=pytest.mark.skipif(
    not OPENSEES.exists(), reason="sem OpenSees.exe"))])
def test_2a_igual_ao_sap_pdelta_nos_dois_motores(tmp_path, motor):
    """P-Delta do SAP2000 (MaxLength 500 mm). O OpenSees usava Corotational na 2ª ordem: ponta do balanço (100 kN de
    compressão + 1 kN lateral) 4,2 % acima, carga horizontal do pilar 8,4 % acima e torção que o SAP2000 não tem;
    a cortante vinha com a parcela N·Δ/L (V3 de 1,09 a 1,59 kN contra 1,00). Agora PDelta + cortante sem N·Δ/L."""
    p = _proj(tmp_path, "balanco", BALANCO)
    rod = p.rodar("C1", "2a", motor)
    d = _juntas(p, rod)["2"]
    assert (d["U2"], d["U3"]) == pytest.approx((11.765280289, -19.998371719), rel=5e-3)
    est = [e for e in p.esforcos(rod)]
    assert max(abs(float(e["T"])) for e in est) < 1e-6
    assert [float(e["V3"]) for e in est] == pytest.approx([-1.0] * len(est), abs=0.01)
    assert float(est[0]["M3"]) == pytest.approx(-40.999810236, rel=1e-3)
    p = _proj(tmp_path, "cargas", CARGAS)
    rod = p.rodar("C1", "2a", motor)
    assert _juntas(p, rod)["6"]["U1"] == pytest.approx(8.800853668, rel=2e-3)
    assert _reacoes(p, rod)["5"]["M2"] == pytest.approx(-21.427330304, rel=2e-3)
    p = _proj(tmp_path, "portico", PORTICO)
    assert _juntas(p, p.rodar("C1", "2a", motor))["2"]["U1"] == pytest.approx(17.384198178, rel=5e-3)


def _razoes(p, combo="C1"):
    res = p.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=[combo])
    return {p.sap.nome_barra(f): v for f, v in res.items() if isinstance(v, dict) and "razao" in v}


# Steel Frame Design do SAP2000 26.3 (ASD, estações padrão; PMM Details): Cb e razão. O programa usa a F1-1 com M3
# nos pontos exatos 1/4, 1/2, 3/4. O SAP2000 dá Cb menor — e não é a F1-1 com os momentos das estações dele: com
# estações de 50 mm a viga triangular V2 dá 1,136364 (= 12,5/11, o da carga uniforme) contra 1,1594 da F1-1; usar a
# estação mais próxima do quarto acertava VA (1,1749) mas errava V1/V2. Regra do SAP2000 ainda não identificada.
CB_SAP = {"VA": (1.174938, 1.777624)}


@pytest.mark.xfail(strict=True, reason="Cb do SAP2000 ≠ F1-1 nos quartos (regra do SAP2000 não identificada)")
def test_cb_igual_ao_sap(tmp_path):
    """VA (6 m, pontual a 2100, trapezoidal e uniforme): SAP2000 Cb = 1,174938, razão 1,777624; programa 1,1933 e
    1,7503. VB e PC (Cb sem efeito ou quartos simples) já são iguais: 0,158950 e 0,478347."""
    p = _proj(tmp_path, "cargas", CARGAS)
    p.rodar("C1", "1a", "interno")
    r = _razoes(p)
    assert (r["VB"]["razao"], r["PC"]["razao"]) == pytest.approx((0.158950158, 0.478347441), rel=1e-4)
    cb, raz = CB_SAP["VA"]
    assert r["VA"]["detalhes"]["Cb"] == pytest.approx(cb, rel=1e-3)
    assert r["VA"]["razao"] == pytest.approx(raz, rel=1e-3)
