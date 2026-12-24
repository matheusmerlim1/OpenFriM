"""Regressão (24/dez): OpenSees com mecanismo SEM carga — o pilar com a torção livre nas duas pontas (caso "mistos"
de testes/bateria_sap_box) dava "a análise linear falhou (sistema singular)" na 1ª ordem e na flambagem, enquanto o
SAP2000 e o solver interno resolvem. Agora o GDL do mecanismo é preso e o OpenSees roda de novo
(nucleo/opensees_mecanismo), com o aviso; com carga no mecanismo o erro continua."""
import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes import bateria_sap_box as B

sem_opensees = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
TOPO_LIVRE = (True, True, False, True, False, False)


def _pj(tmp_path, m):
    return Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")


@sem_opensees
def test_mistos_opensees_resolve_como_o_interno(tmp_path):
    pj = _pj(tmp_path, B.mistos())
    os_, it = pj.rodar("C1", "1a", "opensees"), pj.rodar("C1", "1a", "interno")
    assert any(a.startswith("Mecanismo sem carga") and "RZ" in a for a in os_.avisos)
    Ro, Ri = os_.passos[-1].reacoes, it.passos[-1].reacoes
    assert np.allclose(Ro, Ri, atol=1e-6 * np.abs(Ri).max())
    lo = pj.rodar("C1", "flamb", "opensees").passos[-1].fator_carga
    li = pj.rodar("C1", "flamb", "interno").passos[-1].fator_carga
    assert lo == pytest.approx(li, rel=1e-2)


@sem_opensees
def test_carga_no_mecanismo_continua_dando_erro(tmp_path):
    m = B.mistos()
    topo = next(j for j, r in m.restricoes.items() if r == TOPO_LIVRE)
    m.padroes["P"].nos.append((topo, np.array([0, 0, 0, 0, 0, 1000.0])))
    with pytest.raises(RuntimeError, match="singular"):
        _pj(tmp_path, m).rodar("C1", "1a", "opensees")


def test_gdl_e_preso_sem_opensees(tmp_path):
    """Localização dos GDL (todos os GDL, como o OpenSees) e o modelo preso, sem rodar o OpenSees."""
    from nucleo import opensees_mecanismo as OM
    mod = _pj(tmp_path, B.mistos()).malha("C1")[0]
    trav = OM.gdl(mod)
    assert len(trav) == 1 and trav[0] % 6 == 4                       # RZ da malha (X, Z, −Y): índice 4
    novo = OM.preso(mod, trav)
    assert novo.nos[trav[0] // 6].restricao[4] and not mod.nos[trav[0] // 6].restricao[4]
    assert OM.gdl(novo) == []
