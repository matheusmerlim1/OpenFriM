"""Flambagem com joint offset (trecho rígido) como o SAP2000 (24/dez): o SAP2000 trata o trecho rígido como rígido e
sem rigidez geométrica. O programa o fazia com 30 × a maior barra e com o esforço normal dele na KG: uma coluna de
seção composta (U 4" × 1/8" + L 1 1/2" × 1/8", General) com joint offset global (0; −50,8; −2,356) saía 0,7 % abaixo
do SAP2000 e, com J pequeno, aparecia um modo de torção que o SAP2000 não tem (2,887). Valores do SAP2000 26
(instância própria, OAPI, caso Buckling com as cargas de C1, MaxLength 500 mm como a malha do programa)."""
import numpy as np
import pytest

from nucleo import flambagem_esparsa as FE
from nucleo import trecho_rigido as TR
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import Padrao

COMPOSTA = dict(SectionName="CP", Material="A36", Shape="General", t3=101.6, t2=67.290768, Area=776.208125,
                TorsConst=62118.73708, I33=866395.1291, I22=172734.9949, I23=0.0, AS2=443.5475, AS3=362.9025,
                S33Top=17055.02223, S33Bot=17055.02223, S22Left=5475.497962, S22Right=4832.57717,
                Z33=22102.49417, Z22=8108.758409, R33=33.41, R22=14.92, CGOffset3=-2.098483, CGOffset2=0.0, Cw=0.0)
OFF = [0.0, -50.8, -2.356358798]


def _base(sec: dict):
    m = NB.novo_modelo()
    m.padroes.clear()
    m.materiais["A36"]["E"] = 200000.0
    m.secoes["CP"] = dict(COMPOSTA, **sec)
    return m


def _banzo(m, a, b, off):
    f = NB.adicionar_barra(m, a, b, "CP")
    m.barras[f]["ang"] = 90.0
    if off:
        o = list(OFF if off is True else off)
        m.barras[f]["jt_off"] = {"sis": "GLOBAL", "i": o, "j": list(o)}


def _combo(m, p):
    m.padroes["P"] = p
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}


def coluna(off=True, sec=None):
    """Coluna engastada de 2 000 mm em 8 barras de 250 mm, 10 kN no topo."""
    m = _base(sec or {})
    ns = [NB.adicionar_no(m, 0, 0, k * 250.0) for k in range(9)]
    for a, b in zip(ns[:-1], ns[1:]):
        _banzo(m, a, b, off)
    m.restricoes[ns[0]] = (True,) * 6
    p = Padrao("P", 0.0)
    p.nos.append((ns[-1], np.array([0, 0, -10000.0, 0, 0, 0])))
    _combo(m, p)
    return m


def trelica(off=True, sec=None):
    """Treliça plana de 12 painéis de 500 mm, altura 700 mm: banzo superior da seção composta; banzo inferior e alma
    em tubo (não flambam primeiro); fora do plano travada nos nós pares de cima; 20 kN em cada nó de cima."""
    m = _base(sec or {})
    m.secoes["BI"] = secao_parametrica("BI", "Pipe", "A36", 168.3, 0, 0, 7.1)
    m.secoes["AL"] = secao_parametrica("AL", "Pipe", "A36", 114.3, 0, 0, 6.0)
    inf = [NB.adicionar_no(m, k * 500.0, 0, 0) for k in range(13)]
    sup = [NB.adicionar_no(m, k * 500.0, 0, 700.0) for k in range(13)]
    for k in range(12):
        NB.adicionar_barra(m, inf[k], inf[k + 1], "BI")
        _banzo(m, sup[k], sup[k + 1], off)
        a, b = (inf[k], sup[k + 1]) if k < 6 else (inf[k + 1], sup[k])
        NB.adicionar_barra(m, a, b, "AL")
    for k in range(13):
        NB.adicionar_barra(m, inf[k], sup[k], "AL")
    m.restricoes[inf[0]] = (True, True, True, False, False, False)
    m.restricoes[inf[-1]] = (False, True, True, False, False, False)
    for q in sup[::2]:
        m.restricoes[q] = (False, True, False, False, False, False)
    p = Padrao("P", 0.0)
    for q in sup:
        p.nos.append((q, np.array([0, 0, -20000.0, 0, 0, 0])))
    _combo(m, p)
    return m


J1 = {"TorsConst": 1765.0}
AS0 = {"AS2": 0.0, "AS3": 0.0}
# (modelo, offset, seção) → (λ1–3 do SAP2000 26, tolerância); antes: coluna com offset 2,1146/10,4889/18,923,
# com J pequeno 2,1145/2,8871 (torção que o SAP2000 não tem); treliça com offset 21,9734/25,9802/33,547
CASOS = {("coluna", False, ()): ((2.1294, 10.6555, 19.0552), 1e-4),
         ("coluna", True, ()): ((2.1294, 10.6555, 19.0552), 5e-4),
         ("coluna", True, ("AS0",)): ((2.1310, 10.6887, 19.1824), 5e-4),
         ("coluna", True, ("J1",)): ((2.1294, 10.6555, 19.0552), 5e-4),
         ("trelica", False, ()): ((22.0621, 26.1106, 33.7240), 1e-4),
         ("trelica", True, ()): ((21.9764, 25.9902, 33.5611), 1e-4),
         ("trelica", True, ("AS0",)): ((23.8163, 28.6757, 37.0521), 1e-4),
         ("trelica", True, ("J1",)): ((21.9197, 25.9209, 33.4838), 1e-4)}


@pytest.mark.parametrize("caso", sorted(CASOS))
def test_composta_com_joint_offset_igual_ao_sap2000(tmp_path, caso):
    modelo, off, mods = caso
    sec = {k: v for nm in mods for k, v in {"J1": J1, "AS0": AS0}[nm].items()}
    m = (coluna if modelo == "coluna" else trelica)(off, sec)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    lam = [x for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    sap, tol = CASOS[caso]
    assert lam == pytest.approx(sap, rel=tol)


def test_sem_trecho_rigido_os_mesmos_objetos(tmp_path):
    """Modelo sem trecho rígido: o mesmo modelo e o mesmo N (a flambagem sai bit a bit a de antes)."""
    from nucleo.sap.leitura import ler_sap
    from nucleo.sap.mastan import montar_mastan
    d = tmp_path
    mod, _ = montar_mastan(ler_sap(escrever_s2k(coluna(False), d / "m.$2k")), "C1")
    N = np.arange(len(mod.barras), dtype=float)
    mod2, N2 = FE._sem_trecho_rigido(mod, N)
    assert mod2 is mod and N2 is N
    mod_o, _ = montar_mastan(ler_sap(escrever_s2k(coluna(True), d / "o.$2k")), "C1")
    No = np.ones(len(mod_o.barras))
    mo, n2 = FE._sem_trecho_rigido(mod_o, No)
    rig = [b.secao for b in mod_o.barras if mod_o.secoes[b.secao - 1].nome.startswith("RIGIDO")]
    assert rig and mo is not mod_o and n2.sum() == len(mod_o.barras) - len(rig)
    novo = mo.secoes[mo.barras[[b.secao for b in mod_o.barras].index(rig[0])].secao - 1]
    assert novo.A == pytest.approx(mod_o.secoes[rig[0] - 1].A * TR.RIGIDO_MAX / 30.0)   # offset de 50,8 mm: 1 000×


# joint offset residual de ~1,2 mm (galpão de tubos, 24/dez): com 1 000× em todo trecho rígido a K ficava mal
# condicionada — coluna de seção composta 2,1985 (+3,2 %), tubo 9,5140 (−0,27 %), galpão −0,8 a −2,3 %. Valores do
# SAP2000 26 (instância própria oculta, OAPI, Buckling com C1, MaxLength 500 mm)
CURTO = [0.0, -1.228, -0.059]
CASOS_CURTO = {"composta": (2.129417, 10.655469, 19.055183), "tubo": (9.539704, 9.539704, 83.31009)}


@pytest.mark.parametrize("sec", sorted(CASOS_CURTO))
def test_offset_curto_igual_ao_sap2000(tmp_path, sec):
    m = coluna(CURTO)
    if sec == "tubo":
        m.secoes["CP"] = secao_parametrica("CP", "Pipe", "A36", 101.6, 0, 0, 2.0)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    lam = [x for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert lam == pytest.approx(CASOS_CURTO[sec], rel=1e-3)


def test_fator_pelo_comprimento_do_trecho():
    """Trecho curto (1,2 mm) fica com 30× (o da 1ª ordem); o de 50,8 mm com 1 000×; potências de 2 no meio."""
    from nucleo.modelo import Barra, Modelo, No, Secao
    mod = Modelo()
    mod.nos = [No(1, 0, 0, 0), No(2, 250, 0, 0), No(3, 250, 1.2, 0), No(4, 250, 50.8, 0), No(5, 250, 0, 20)]
    mod.secoes = [Secao(1, "U", 1, 1, 1, 1, 0, 1, 1), Secao(2, "RIGIDO", 30, 30, 30, 30, 0, 30, 30)]
    mod.barras = [Barra(1, 1, 2, 1, 1), Barra(2, 2, 3, 2, 1), Barra(3, 2, 4, 2, 1), Barra(4, 2, 5, 2, 1)]
    e = np.array([False, True, True, True])
    f = TR._fatores(mod, e)
    assert f[0] == 1.0 and f[1] == pytest.approx(TR.RIGIDO_MAX / 30.0)
    assert f[2] == 2.0 ** np.floor(np.log2(TR.R_RIGIDO * (20 / 250) ** 3 / 30))
    novo, msk = TR.preparar(mod)
    assert list(msk) == list(e) and len(novo.secoes) == 5 and mod.barras[1].secao == 2
