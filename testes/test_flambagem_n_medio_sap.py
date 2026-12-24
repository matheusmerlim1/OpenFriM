"""Esforço normal da KG na flambagem = média das pontas do elemento, como o SAP2000 (24/dez). O programa usava o N da
ponta I: com peso próprio o N do pilar varia no elemento e o da ponta de baixo deixava o λ ~1 % abaixo do SAP2000
(pórtico de tubos) e −0,4 % no galpão de tubos (11,0237 × 11,0837 do SAP2000 na combinação com a passarela).
Valores do SAP2000 26 (instância própria oculta, OAPI, Buckling com as cargas de C1, MaxLength 500 mm + AtJoints)."""
import numpy as np
import pytest

from nucleo import flambagem_esparsa as FE
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import CargaPonto, Padrao


def portico(pp=0.0, dz=0.0, x=3000.0, P=50000.0):
    """Pórtico engastado de tubos: pilares 4 000 mm, viga de 6 000 mm (subindo dz), carga P vertical na viga a x
    (projeção horizontal), 100 kN no topo de cada pilar, peso próprio × pp."""
    m = NB.novo_modelo()
    m.padroes.clear()
    m.materiais["A36"]["E"] = 200000.0
    m.secoes["T"] = secao_parametrica("T", "Pipe", "A36", 114.3, 0, 0, 6.0)
    m.secoes["V"] = secao_parametrica("V", "Pipe", "A36", 88.9, 0, 0, 3.2)
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 4000.0)
    c, d = NB.adicionar_no(m, 6000.0, 0, 4000.0 + dz), NB.adicionar_no(m, 6000.0, 0, 0)
    NB.adicionar_barra(m, a, b, "T")
    NB.adicionar_barra(m, d, c, "T")
    f = NB.adicionar_barra(m, b, c, "V")
    p = Padrao("P", pp)
    if P:
        p.pontos.append(CargaPonto(f, np.array([0, 0, -1.0]), x * float(np.hypot(6000.0, dz)) / 6000.0, P))
    for n in (b, c):
        p.nos.append((n, np.array([0, 0, -100000.0, 0, 0, 0])))
    m.restricoes[a] = m.restricoes[d] = (True,) * 6
    m.padroes["P"] = p
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    return m


# caso → (kwargs, λ1–3 do SAP2000 26); antes (N da ponta I): peso 0,81976/1,17943/1,37575, peso + inclinada + pontual
# fora da malha 0,35654/0,83659/0,84749
CASOS = {"peso": (dict(pp=30.0, P=0.0), (0.82841, 1.19160, 1.39012)),
         "peso_inclinada_pontual": (dict(pp=30.0, dz=2000.0, x=2700.0), (0.35974, 0.84381, 0.85460)),
         "pontual_no_vao": (dict(), (0.73988, 0.97410, 1.22864)),
         "pontual_fora_da_malha": (dict(x=2700.0), (0.73860, 0.97734, 1.22889))}


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_lambda_igual_ao_sap2000(tmp_path, caso):
    kw, sap = CASOS[caso]
    pj = Projeto.abrir(escrever_s2k(portico(**kw), tmp_path / "m.$2k"), tmp_path / "t")
    lam = [x for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert lam == pytest.approx(sap, rel=1e-4)


def test_normais_media_das_pontas():
    """Tração +: ponta I = −esforço[0], ponta J = +esforço[6]; sem as colunas da ponta J, a da ponta I."""
    esf = np.zeros((2, 12))
    esf[0, 0], esf[0, 6] = 10.0, -12.0          # compressão 10 em I e 12 em J
    esf[1, 0], esf[1, 6] = -5.0, 5.0            # tração constante 5
    assert FE.normais(esf).tolist() == [-11.0, 5.0]
    assert FE.normais(esf[:, :6]).tolist() == [-10.0, 5.0]


@pytest.mark.parametrize("lote", [True, False])
def test_pdelta_com_peso_proprio_igual_ao_sap2000(lote):
    """2ª ordem com o mesmo N médio: pórtico com peso próprio × 30, 2 kN laterais e 20 kN em cada topo, 10 kN na
    viga. U1 dos topos no SAP2000 26 (P-Delta não linear, tolerância 1e-8): 57,96862/57,80185 mm; com o N da ponta
    I o programa dava 58,544 (+0,99 %)."""
    from nucleo import solver as S
    from nucleo.sap.leitura import ler_sap
    from nucleo.sap.mastan import montar_mastan
    import tempfile
    from pathlib import Path
    m = portico(pp=30.0, P=10000.0)
    m.padroes["P"].nos = [(j, np.array([2000.0, 0, -20000.0, 0, 0, 0])) for j, _ in m.padroes["P"].nos]
    with tempfile.TemporaryDirectory() as d:
        mod, mapa = montar_mastan(ler_sap(escrever_s2k(m, Path(d) / "m.$2k")), "C1")
    r = S.resolver_2a_ordem(mod, tol=1e-10, max_iter=200, lote=lote)
    u = [r.desloc[mapa["juntas"][j] - 1, 0] for j in (2, 3)]
    assert u == pytest.approx([57.96862, 57.80185], rel=2e-6)
