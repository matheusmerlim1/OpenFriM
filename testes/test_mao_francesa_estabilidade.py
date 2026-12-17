"""Mão francesa com coluna e guarda-corpo: o conjunto montado só com a ferramenta é estável na análise.

As abraçadeiras giram (sem momento), então peça presa por uma só abraçadeira vira mecanismo: o pé da coluna
tem de ser engastado (ligação mista) e o guarda-corpo precisa de poste contínuo e corrimão preso à viga.
Valores genéricos, diferentes de qualquer caso real.
"""
import numpy as np

from nucleo import esboco as S
from nucleo import mao_francesa as MF
from nucleo import trelica3d as T3
from nucleo.edicao.combinacoes import definir_combinacao
from nucleo.projeto import Projeto


def _rodar(**par):
    p = Projeto.novo()
    m = p.sap
    e = S.esboco_do_modelo(m)
    base = dict(afastados=True, rotuladas=True, mf_qtd=3, mf_dist=1200, mf_repetir="esq", mf_inclinada="baixo",
                mf_inc_ini=300, mf_altura=1000, mf_ponto=1500, mf_pendurais=0, mf_transv=0, mf_coluna=1600,
                mf_n_col=2, mf_gc_h=1000, mf_gc_alt="", mf_gc_onde="ambas", mf_gc_recuo=200, mf_balanco=150,
                mf_ligacao="misto")
    base.update(par)
    t = T3.nova(m, "mao", [S.nova_linha(e, (0, 0, 2500), (2000, 0, 2500))["id"]], **base)
    definir_combinacao(m, "C1", [("DEAD", 1.0)])
    tab = p.deslocamentos_juntas(p.rodar("C1", "1a"))
    return m, t, max(np.sqrt(d["U1"] ** 2 + d["U2"] ** 2 + d["U3"] ** 2) for d in tab)


def test_coluna_e_guarda_corpo_estaveis_no_peso_proprio():
    m, t, u = _rodar()
    assert u < 100.0                                                  # sem mecanismo (antes dava dezenas de metros)
    n = MF.resumo(T3.segmentos(m, t))
    assert n["coluna"] == 3 and n["poste"] >= 3


def test_corrimao_de_baixo_apoiado_na_viga_por_padrao():
    t = dict(MF.PADRAO, afastados=True, mf_gc_h=1100, mf_gc_alt="")
    h, alts = MF.MX.guarda(t, apoio=60)
    assert h == 1100 and alts[0] == 1100 and np.isclose(alts[1], 550) and alts[-1] == 60
    assert ("viga", "corrimao") in MF.LIGA or ("corrimao", "viga") in MF.LIGA
