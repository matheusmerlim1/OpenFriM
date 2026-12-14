"""OpenSees (nucleo/opensees.py) — mesmo modelo do MASTAN2; regressões de 08/dez."""
import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.modelo import Barra, Material, Modelo, No, Secao
from nucleo.solver import resolver_1a_ordem

pytestmark = pytest.mark.skipif(not O.OPENSEES.exists(), reason="OpenSees.exe não instalado")

SEC_W = {"Shape": "I/Wide Flange", "t3": 157.0, "t2": 153.0, "tf": 9.3, "tw": 6.6}


def _balanco(carga=(0.0, -1000.0, 0.0, 0, 0, 0), L=2000.0, ay=np.inf):
    mod = Modelo(titulo="balanço", unidades="N, mm")
    mod.nos = [No(1, 0, 0, 0, restricao=(True,) * 6), No(2, L / 2, 0, 0), No(3, L, 0, 0, carga=carga)]
    mod.secoes = [Secao(1, "W150X29.8", 3759.0, 16999044.0, 5554760.0, 91767.0, 0.0, 250000.0, 120000.0, ay, ay)]
    mod.materiais = [Material(1, "A36", 200000.0, 0.3, 250.0)]
    mod.barras = [Barra(1, 1, 2, 1, 1), Barra(2, 2, 3, 1, 1)]
    return mod


def test_1a_ordem_igual_ao_solver(tmp_path):
    mod = _balanco(ay=1036.0)           # com deformação por cortante (Timoshenko)
    r = O.rodar(mod, "1a", tmp_path)[-1]
    s = resolver_1a_ordem(mod)
    assert np.allclose(r.desloc, s.desloc, rtol=1e-6, atol=1e-9)
    assert np.allclose(r.esforcos, s.esforcos, rtol=1e-6, atol=1e-6)     # mesma convenção de sinais do MASTAN2


def test_pasta_com_acento(tmp_path):
    """14/dez: o Tcl não abria "… - içamento - opensees/…" (caminho absoluto com acento no script)."""
    pasta = tmp_path / "Cálculos - içamento" / "trabalho"
    r = O.rodar(_balanco(), "1a", pasta, "ICAM_GERAL")[-1]
    assert np.allclose(r.desloc, resolver_1a_ordem(_balanco()).desloc, rtol=1e-6, atol=1e-9)
    r = O.rodar(_balanco(carga=(-1000.0, 0, 0, 0, 0, 0)), "flamb", pasta, "ICAM_GERAL")[-1]
    assert r.modos


def test_flambagem_euler_balanco(tmp_path):
    L = 4000.0
    mod = _balanco(carga=(-1000.0, 0, 0, 0, 0, 0), L=L)
    mod.barras = [Barra(k + 1, k + 1, k + 2, 1, 1) for k in range(8)]
    mod.nos = [No(k + 1, L * k / 8, 0, 0) for k in range(9)]
    mod.nos[0].restricao = (True,) * 6
    mod.nos[-1].carga = (-1000.0, 0, 0, 0, 0, 0)
    lam = O.rodar(mod, "flamb", tmp_path)[-1].modos[0][0]
    pcr = np.pi ** 2 * 200000.0 * 5554760.0 / (2 * L) ** 2 / 1000.0   # eixo fraco, K = 2
    assert lam == pytest.approx(pcr, rel=0.02)


def test_inelastica_nao_para_na_plastificacao_total(tmp_path):
    """ElasticPP puro deixava a flexibilidade singular quando a seção plastificava inteira (parada falsa em 3,04 no
    C7 do caso de validação); com Steel01 (b = 0,0005) a análise passa do momento plástico."""
    mod = _balanco(carga=(0, -1000.0, 0, 0, 0, 0))
    Mp = 250.0 * 2 * (153.0 * 9.3 * (157.0 - 9.3) / 2 + 6.6 * (157.0 / 2 - 9.3) ** 2 / 2)
    res = O.rodar(mod, "inel2", tmp_path, secoes_sap={"W150X29.8": SEC_W}, passos=(1.0, 200, 200.0))
    assert res[-1].fator_carga * 1000.0 * 2000.0 > 1.02 * Mp
    assert res[-1].escoou is not None and res[-1].escoou[0, 0]          # rótula no engaste


def test_fator_limite_criterio_5pc():
    f = np.linspace(0.1, 6.0, 60)
    d = np.where(f < 4.0, f * 10.0, 40.0 + (f - 4.0) * 1000.0)            # rigidez cai a 1 % em 4,0
    assert O.fator_limite(f, d) == pytest.approx(4.0, abs=0.11)


def test_carregar_le_cada_array_uma_vez(tmp_path, monkeypatch):
    """carregar() relia (descomprimia) o array inteiro a cada passo → 19 GB no caso de validação (08/dez)."""
    from nucleo.modelo import Resultados
    n = 300
    res = [Resultados(tipo="x", fator_carga=0.01 * k, desloc=np.zeros((50, 6)), reacoes=np.zeros((50, 6)),
                      esforcos=np.zeros((60, 12))) for k in range(n)]
    O.salvar(res, tmp_path / "r.npz")
    leituras = []
    orig = np.lib.npyio.NpzFile.__getitem__

    def conta(self, k):
        leituras.append(k)
        return orig(self, k)
    monkeypatch.setattr(np.lib.npyio.NpzFile, "__getitem__", conta)
    out = O.carregar(tmp_path / "r.npz")
    assert len(out) == n and len(leituras) <= 10


def test_ler_nao_carrega_arquivo_inteiro(tmp_path, monkeypatch):
    """A inelástica grava ~0,5 GB de texto; read_text() dava MemoryError sob o teto de RAM (08/dez)."""
    from pathlib import Path
    mod = _balanco()
    arq = tmp_path / "x.out"
    with open(arq, "w") as fh:
        for k in range(3):
            fh.write(f"PASSO {k}\n")
            for n in mod.nos:
                fh.write(f"N {n.id} " + " ".join(["0.5"] * 12) + "\n")
            for b in mod.barras:
                fh.write(f"E {b.id} " + " ".join(["1.0"] * 12) + "\n")
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: (_ for _ in ()).throw(AssertionError("read_text")))
    res = O._ler(arq, mod, "x")
    assert len(res) == 3 and res[-1].esforcos[0, 0] == 1.0 and O._tem_passo(arq)


def _coluna(L=4000.0, ay=1036.0, carga=(-1000.0, 0, 0, 0, 0, 0)):
    mod = _balanco(L=L, ay=ay)
    mod.barras = [Barra(k + 1, k + 1, k + 2, 1, 1) for k in range(8)]
    mod.nos = [No(k + 1, L * k / 8, 0, 0) for k in range(9)]
    mod.nos[0].restricao = (True,) * 6
    mod.nos[-1].carga = carga
    return mod


def test_flambagem_com_area_de_cortante(tmp_path):
    """ElasticTimoshenkoBeam não tem rigidez geométrica: Kg = 0 → nenhum modo (08/dez). Agora forceBeamColumn com
    seção elástica com cisalhamento."""
    lam = O.rodar(_coluna(), "flamb", tmp_path)[-1].modos[0][0]
    pcr = np.pi ** 2 * 200000.0 * 5554760.0 / (2 * 4000.0) ** 2 / 1000.0
    assert lam == pytest.approx(pcr, rel=0.02)


def test_2a_ordem_com_area_de_cortante_amplifica(tmp_path):
    """Com ElasticTimoshenkoBeam a 2ª ordem saía igual à 1ª (amplificação 1,00 com P = 0,5 Pcr, 08/dez)."""
    mod = _coluna(carga=(-0.5 * 171320.0, 0, 1000.0, 0, 0, 0))
    d1 = O.rodar(mod, "1a", tmp_path)[-1].desloc[-1, 2]
    d2 = O.rodar(mod, "2a", tmp_path)[-1].desloc[-1, 2]
    assert d2 / d1 == pytest.approx(2.0, rel=0.03)
