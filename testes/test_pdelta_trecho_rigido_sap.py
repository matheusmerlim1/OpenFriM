"""2ª ordem (P-Δ) com trecho rígido e U como o SAP2000 (24/dez): o trecho rígido (joint offset, ponto de inserção)
sem esforço normal na KG e com a rigidez da flambagem (nucleo/trecho_rigido), e a KG sem o termo de torção (N·Ip/A),
que o SAP2000 não tem. Antes: coluna de seção composta com joint offset U2 +0,99 % e M2 da base +0,6 %; coluna de U
sem offset U2 +2,0 %; treliça com offset −0,13 %. Valores do SAP2000 26 (instância própria oculta, OAPI, caso
estático não linear P-Delta com o padrão P, tolerância 1e-8, MaxLength 500 mm com AtJoints)."""
import numpy as np
import pytest

from nucleo import solver_montagem as SM
from nucleo import solver_rapido as SR
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.leitura import ler_sap
from nucleo.sap.mastan import montar_mastan
from nucleo.sap.modelo_sap import Padrao
from testes import test_flambagem_trecho_rigido_sap as T


def _u(m, cardinal):
    """U 4" × 1/8" (C) no lugar da seção composta, com o ponto cardinal 9 (ou no centroide)."""
    m.secoes["CP"] = secao_parametrica("CP", "C", "A36", 101.6, 40.0, 3.175, 3.175)
    for b in m.barras.values():
        if b["secao"] == "CP":
            b.pop("jt_off", None)
            if cardinal:
                b["cardinal"] = 9


def coluna(sec, off, fator):
    m = T.coluna(off if sec == "CP" else False)
    if sec == "U":
        _u(m, off)
    topo = max(m.juntas, key=lambda n: m.juntas[n][2])
    p = Padrao("P", 0.0)
    p.nos.append((topo, np.array([100.0, 100.0, -10000.0 * fator, 0, 0, 0])))
    m.padroes["P"] = p
    return m


def trelica(sec, off, fator):
    m = T.trelica(off if sec == "CP" else False)
    if sec == "U":
        _u(m, off)
    sup = sorted([n for n in m.juntas if abs(m.juntas[n][2] - 700.0) < 1e-6], key=lambda n: m.juntas[n][0])
    p = Padrao("P", 0.0)
    for q in sup:
        p.nos.append((q, np.array([0, 200.0, -20000.0 * fator, 0, 0, 0])))
    m.padroes["P"] = p
    return m


# (modelo, seção, offset/cardinal, fator da carga) → junta, (U1, U2) mm e (M1, M2) kN·m da base do SAP2000
CASOS = {("coluna", "CP", True, 1.0644837577396202): (9, (15.5054, 8.68986), (0.292299, -0.363607)),
         ("coluna", "U", True, 0.4988697536480643): (9, (50.1132, 6.0509), (0.234962, -0.42572)),
         ("coluna", "U", False, 0.49892008331751486): (9, (32.7459, 2.42808), (0.212114, -0.363376)),
         ("trelica", "CP", True, 10.988193979853074): (7, (8.67005, -4.78396), None),
         ("trelica", "U", True, 11.200864735704025): (7, (8.92464, 4.48566), None)}


@pytest.mark.parametrize("caso", sorted(CASOS, key=str))
def test_pdelta_igual_ao_sap2000(tmp_path, caso):
    nome, sec, off, fator = caso
    m = (coluna if nome == "coluna" else trelica)(sec, off, fator)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    rod = pj.rodar("C1", "2a", "interno")
    j, u, mb = CASOS[caso]
    d = next(r for r in pj.deslocamentos_juntas(rod) if str(r["Joint"]) == str(j))
    assert [d["U1"], d["U2"]] == pytest.approx(u, rel=5e-4)
    if mb:
        r = next(r for r in pj.reacoes(rod) if str(r["Joint"]) == "1")
        assert [r["M1"], r["M2"]] == pytest.approx(mb, rel=5e-4)


def test_lote_e_denso_iguais(tmp_path):
    """A P-Δ densa (referência dos testes) faz o mesmo que a esparsa com trecho rígido."""
    m = coluna("CP", True, 1.0644837577396202)
    mod, _ = montar_mastan(ler_sap(escrever_s2k(m, tmp_path / "m.$2k")), "C1")
    a, b = SR.resolver_2a(mod), SM.resolver_2a(mod)
    assert np.allclose(a.desloc, b.desloc, rtol=1e-6, atol=1e-8)       # trecho rígido: K com 1 000× (≈1e-7)
