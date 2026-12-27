"""Erros-26: mola de nó e recalque em nó com eixos locais (JOINT LOCAL AXES). Antes a mola CoordSys=Local e o recalque
em nó com eixos eram lidos nos eixos globais, com aviso. Agora (nucleo/apoio_local) a mola Local é mola acoplada do nó
a um auxiliar preso (só nas direções locais livres) e o recalque (Local, ou GLOBAL decomposto nos eixos do nó) age só
nas direções locais presas ou com mola, aplicado no auxiliar; mola GLOBAL em nó com eixos fica nos globais. Comparado
com o SAP2000 26 (eixos, restrições, molas e recalques criados pela OAPI): reações, deslocamentos, esforços e λ iguais.
Modelo testes/bateria_sap_erros26.mola_recalque_local; valores em erros26_sap.json "mola_recalque"."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros26_sap.json").read_text(encoding="utf-8"))["mola_recalque"]


def _s2k(pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros26 import mola_recalque_local
    return escrever_s2k(mola_recalque_local(), Path(pasta) / "m.$2k", limpo=True)


def test_mola_e_recalque_locais_iguais_ao_sap():
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(_s2k(t), t, so=["C1"])
    of = {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}
    d = diferencas(of, SAP)
    assert d and max(v for v, _ in d.values()) < 1e-3, d       # SAP2000 com 6 casas: rotações ~1e-3 rad


def test_flambagem_igual_ao_sap(tmp_path):
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(_s2k(tmp_path), tmp_path / "p")
    lam = [float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert lam == pytest.approx(SAP["lambda_sap"][:3], rel=1e-5)


def test_leitura_sem_aviso_e_tabela_de_volta(tmp_path):
    from nucleo.sap.leitura import ler_sap
    m = ler_sap(_s2k(tmp_path))
    assert not [a for a in m.avisos if "eixos globais" in a or "ignorado" in a], m.avisos
    assert m.molas_no_local == {1, 4} and 8 in m.molas_no
    from nucleo.molas_no import linhas_s2k
    assert {r["Joint"]: r["CoordSys"] for r in linhas_s2k(m, str)} == {"1": "Local", "4": "Local", "8": "GLOBAL"}


def test_recalque_global_so_nas_direcoes_presas():
    """Nó 3 (eixos 0, 35°, 0; U1 local livre): Z global −4 mm vira só a parte em U3 local (U1 livre não recebe)."""
    from nucleo import apoio_local as AL
    from testes.bateria_sap_erros26 import mola_recalque_local
    m = mola_recalque_local()
    U, livres = AL.recalque_local(m, 3, [0, 0, -4.0, 0, 0, 0], "GLOBAL")
    loc = AL.para_local(AL.eixos(m, 3), U)
    assert livres is True and abs(loc[0]) < 1e-12 and loc[2] == pytest.approx(-4.0 * np.cos(np.radians(35)))
