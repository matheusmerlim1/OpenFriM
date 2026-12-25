"""U (Channel) com modificador de torção/cortante como o SAP2000 26 (erros-8, 25/dez).

O SAP2000 calcula J e AS2 do U pelas dimensões e chega aos do perfil de catálogo por JMod/A2Mod (gravados no .$2k).
Com JMod ≠ 1 o acoplamento cortante V2 × torção do centro de cisalhamento NÃO é o da barra com o centro de cisalhamento
deslocado (Tᵀ·k·T): no balanço, giro sob V2 e deslocamento sob torção saem × √JMod (÷ √A2Mod), e o deslocamento sob V2
só ÷ A2Mod no termo do acoplamento — o elemento fica com flexibilidade cortante–torção indefinida em trechos curtos
(K não definida: a flambagem caía em "not positive definite"). Antes: pórtico de U de catálogo 10 % fora na translação
e na razão (bateria erros-7), treliça de U 10_10 com torção 100 % fora (bateria r24). Agora solver_lote.acoplamento_sap
+ geometria.acoplamento_u e a flambagem com K não definida (flambagem_esparsa._nao_definida).

Valores do SAP2000 26 (instância própria oculta pela OAPI): balanço vertical C150X12.2 com 1 kN na direção 2 (X) ou
100 kN·mm de torção na ponta — U1 (mm) e R3 (rad) da ponta."""
import tempfile
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes import bateria_sap_util as BU
from testes.bateria_sap_modelos import FIXO, _base, _combo, _sec

JD = 24821.139852951535                 # J do C150X12.2 pelas dimensões (o do SAP2000 sem modificador)
FV, FT = [1000.0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 1e5]
# nome: (força, comprimento, mudanças na seção, nome da seção, U1 e R3 do SAP2000)
CASOS = {
    "v_catalogo": (FV, 3000, {}, "U", 9.446306, -0.0423026),         # JMod 1,233 (catálogo)
    "t_catalogo": (FT, 3000, {}, "U", -4.230265, 0.127451),
    "v_jmod2": (FV, 3000, {"TorsConst": 2 * JD}, "U", 9.009429, -0.0332126),
    "t_jmod2": (FT, 3000, {"TorsConst": 2 * JD}, "U", -3.321256, 0.0785621),
    "v_jmod2_a2mod2": (FV, 3000, {"TorsConst": 2 * JD, "AS2": 1544.32}, "U", 8.633155, -0.0234848),
    "t_jmod2_a2mod2": (FT, 3000, {"TorsConst": 2 * JD, "AS2": 1544.32}, "U", -2.348483, 0.0785621),
    "v_500": (FV, 500, {}, "U", 0.236464, -0.0070504),                # trecho curto: K do elemento não definida
    "t_500": (FT, 500, {}, "U", -0.705044, 0.0212418),
}
# perfil da biblioteca do SAP2000 (FromFile): sem modificador → acoplamento de sempre; o SAP2000 usa um centro de
# cisalhamento ~1 % mais perto do centroide que o das dimensões (29,60 × 29,89 mm; pendente)
BIBLIOTECA = {"v_biblioteca": (FV, -0.0377199), "t_biblioteca": (FT, -3.771992)}


def _balanco(F, H, mud, nome, perfil="C150X12.2"):
    m = _base(0.0)
    _sec(m, nome, perfil)
    m.secoes[nome].update(mud)
    if nome != perfil:
        _como_catalogo(m, nome)
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, H)
    NB.adicionar_barra(m, a, b, nome)
    m.restricoes[a] = FIXO
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array(F, float)))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def _como_catalogo(m, nome):
    """C150 com outro nome: o SAP2000 rodou o .$2k de antes da erros-10 (dimensões + modificadores = catálogo). Desde
    a erros-10 o U fora da biblioteca é o das dimensões; aqui o mesmo .$2k, com os modificadores explícitos na seção
    (JMod ≠ 1 — o que estes testes conferem)."""
    from nucleo.sap.props_sap import modificadores, props_sap, u_pelas_dimensoes
    s = m.secoes[nome]
    m.secoes[nome] = dict(u_pelas_dimensoes(s, nome), **modificadores(s, props_sap(s)))
    return m


@pytest.mark.parametrize("caso", list(CASOS))
def test_balanco_igual_ao_sap2000(tmp_path, caso):
    F, H, mud, nome, u1, r3 = CASOS[caso]
    d = BU.resultados_of(_balanco(F, H, mud, nome), tmp_path)["desloc"]["2"]
    assert d[0] == pytest.approx(u1, rel=2e-5, abs=1e-6)
    assert d[5] == pytest.approx(r3, rel=2e-5, abs=1e-8)


@pytest.mark.parametrize("caso", list(BIBLIOTECA))
def test_perfil_da_biblioteca_sem_fator(tmp_path, caso):
    F, ref = BIBLIOTECA[caso]
    m = _balanco(F, 3000, {}, "C150X12.2")
    d = BU.resultados_of(m, tmp_path)["desloc"]["2"]
    of = d[5] if caso.startswith("v") else d[0]
    assert of == pytest.approx(ref, rel=0.011)          # ~1 %: centro de cisalhamento da biblioteca (pendente)


def _secoes_mastan(m):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = Path(tempfile.mkdtemp())
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")
    from nucleo.sap.mastan import montar_mastan
    return montar_mastan(pj.sap, "C1")[0].secoes


def test_u_de_secao_propria_sem_modificador_nao_muda():
    """Não regressão do galpão (treliças de U de seção própria, já iguais ao SAP2000): sem modificador, acop = 1 e o
    centro de cisalhamento é o de antes."""
    from testes.bateria_sap_modelos import trelica_u_param
    from nucleo.sap.geometria import centro_cisalhamento_u
    from nucleo.sap.constantes import SINAL_ABAS_U
    m = trelica_u_param()
    us = [s for s in _secoes_mastan(m) if s.zsc]
    assert us and all(s.acop == 1.0 for s in us)
    esperado = [abs(SINAL_ABAS_U * centro_cisalhamento_u(s)) for s in m.secoes.values()]
    assert all(any(abs(abs(s.zsc) - e) <= 1e-9 * e for e in esperado) for s in us)


def test_flambagem_com_k_nao_definida_densa_e_esparsa(monkeypatch):
    """K do pórtico de U de catálogo não é definida (trechos de 500 mm): os dois caminhos da flambagem dão o λ."""
    import nucleo.solver as S
    from testes import bateria_sap_erros7 as B
    lam = {}
    for g in (600, 10):
        monkeypatch.setattr(S, "GDL_ESPARSO", g)
        lam[g] = BU.resultados_of(_como_catalogo(B.portico_u(), "U"), Path(tempfile.mkdtemp()), True)["lambda"]
    assert lam[600] == pytest.approx([5.83906553139009, 9.331329039020853, 20.420596122129684], rel=2e-3)
    assert lam[10] == pytest.approx(lam[600], rel=1e-5)
