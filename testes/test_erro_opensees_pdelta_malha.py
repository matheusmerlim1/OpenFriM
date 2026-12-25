"""Registro (24/dez): a 2ª ordem do OpenSees (geomTransf PDelta) fica um pouco fora da do solver interno também em
barra sem rótula (~2–7e-5 no pórtico curto; −0,32 % na coluna de U perto da crítica, em que o interno bate com o
SAP2000 a 2e-6, testes/test_pdelta_trecho_rigido_sap.py). Causa: a PDelta do OpenSees é só a P-Δ da corda; a KG
consistente do interno tem também o P-δ dentro do elemento. Prova: a diferença cai com 1/n² ao dividir as barras —
o OpenSees converge para o interno (e o interno não muda). O OpenSees fica como está (malha de 500 mm do projeto);
o solver interno é a referência da 2ª ordem."""
import copy

import numpy as np
import pytest

from nucleo import opensees as O, solver as S
from nucleo.modelo import Barra, Material, Modelo, No, Secao

pytestmark = pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
PRESO = (True,) * 6


def _portico():
    s = Secao(1, "S", A=5000.0, Izz=3.0e7, Iyy=1.0e7, J=1.0e5, Cw=0.0, Zzz=0.0, Zyy=0.0, Ayy=1500.0, Azz=3500.0)
    m = Material(1, "A", E=200000.0, nu=0.3, Fy=250.0)
    nos = [No(1, 0, 0, 0, restricao=PRESO), No(2, 0, 0, 1200.0), No(3, 900.0, 0, 1200.0),
           No(4, 900.0, 0, 0, restricao=PRESO)]
    nos[1].carga = (8000.0, 5000.0, -3000.0, 0.0, 0.0, 0.0)
    return Modelo(nos=nos, barras=[Barra(1, 1, 2, 1, 1), Barra(2, 2, 3, 1, 1), Barra(3, 3, 4, 1, 1)],
                  secoes=[s], materiais=[m])


def _dividir(mod, n):
    mod = copy.deepcopy(mod)
    nid, bid, novas = max(x.id for x in mod.nos), max(b.id for b in mod.barras), []
    for b in list(mod.barras):
        a, c = mod.no(b.ni), mod.no(b.nj)
        pts = [b.ni]
        for k in range(1, n):
            nid += 1
            t = k / n
            mod.nos.append(No(nid, a.x + t * (c.x - a.x), a.y + t * (c.y - a.y), a.z + t * (c.z - a.z)))
            pts.append(nid)
        pts.append(b.nj)
        for k in range(n):
            bid += 1
            novas.append(Barra(b.id if k == 0 else bid, pts[k], pts[k + 1], b.secao, b.material))
    mod.barras = novas
    return mod


def test_pdelta_do_opensees_converge_para_o_interno(tmp_path):
    difs = []
    for n in (1, 2, 4):
        mod = _dividir(_portico(), n)
        a, b = S.resolver_2a_ordem(mod), O.rodar(copy.deepcopy(mod), "2a", tmp_path / str(n))[-1]
        difs.append(np.abs(b.desloc[:4] - a.desloc[:4]).max() / np.abs(a.desloc[:4, :3]).max())
    assert difs[0] < 1e-4                               # o resíduo registrado
    assert difs[2] < difs[0] / 4                        # ~1/n²: a falta do P-δ no elemento (2,4e-5 → 4,3e-6)
