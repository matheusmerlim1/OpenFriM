"""Malha automática das cascas que cabe na memória (nucleo/casca_malha_auto, decisão do usuário 28/dez):
- a contagem sem montar a malha é a da conversão (cascas e GDL livres);
- modelo que cabe: os tamanhos automáticos de antes (mesmas estações; mesma conversão, bit a bit);
- modelo que não cabe: elemento automático maior de forma uniforme, nunca abaixo do mínimo ao longo da barra; a
  malha configurada à mão não muda; aviso e Ver malha dizem tamanho usado × pedido, cascas e memória (en/es);
- nem a malha mais grossa cabe: aviso claro (MalhaNaoCabe), nunca MemoryError;
- estimativa de memória dentro de ±30 % do pico medido (processo novo);
- galpão padrão e galpao(3,4) em cascas rodam no teto do processo (OPENFRIM_TESTE_GRANDE=1, rodar dentro do
  limitador de 1/3 da RAM: python -P limitado.py --fracao 3 -- python -P -m pytest …)."""
import math
import os
import subprocess
import sys
import textwrap

import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_conversao as CV
from nucleo import casca_malha_auto as A
from nucleo.casca_perfil import tamanho_auto
from nucleo.sap.geometria import nos_no_meio
from testes.modelos_galpao import galpao

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRANDE = pytest.mark.skipif(not os.environ.get("OPENFRIM_TESTE_GRANDE"), reason="pesado: OPENFRIM_TESTE_GRANDE=1")


def _galpao(np_=1, npan=2):
    m = galpao(np_, npan, n_combos=2, n_strength=1)
    CC.definir_modelo(m, "cascas")
    return m


def _n_cascas(mc) -> int:
    return sum(1 for a in mc.areas.values() if a.get("perfil"))


def test_contagem_igual_a_da_conversao():
    m = _galpao()
    for fator in (1.0, 3.0, 64.0):
        for n_min in (4, 2):
            aj = {"fator": fator, "n_min": n_min}
            mc = CV.converter(m, aj)
            nc, nn = A.contar(m, fator, n_min)
            assert nc == _n_cascas(mc)
            meio = nos_no_meio(m)
            livres = sum(len(mp["pts"]) * (len(mp["x"]) - 2 - len(meio.get(f, ())))
                         for f, mp in mc.casca_mapa.items())
            assert nn == livres


def test_modelo_que_cabe_nao_muda(monkeypatch):
    m = _galpao()
    monkeypatch.setattr(A, "orcamento_mb", lambda: 1e9)
    mc = CV.converter(m)
    assert mc.casca_ajuste["fator"] == 1.0 and not mc.casca_ajuste["ajustada"] and mc.casca_ajuste["cabe"]
    assert not [a for a in mc.avisos_casca if "memória" in a]
    for f, mp in mc.casca_mapa.items():                   # as estações do tamanho automático de antes
        b = m.barras[f]
        s = m.secoes[b["secao"]]
        L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
        n = max(2, math.ceil(L / tamanho_auto(s) - 1e-9))
        assert len(mp["x"]) - 1 == n + n % 2 or len(mp["x"]) > n          # (+ juntas do meio do vão)
    ref = CV.converter(m, {"fator": 1.0, "n_min": 4})                      # o caminho sem ajuste
    assert sorted(ref.juntas) == sorted(mc.juntas)
    assert all(np.array_equal(ref.juntas[k], mc.juntas[k]) for k in ref.juntas)
    assert ref.areas == mc.areas


def test_ajuste_uniforme_e_malha_manual(monkeypatch):
    m = _galpao()
    f_mao = sorted(m.barras)[0]
    CV.definir(m, str(f_mao), malha=150.0)
    pedido = A.ajuste(m, 1e9)
    monkeypatch.setattr(A, "uso_processo_mb", lambda: 0.0)          # processo "vazio": a base inteira conta
    monkeypatch.setattr(A, "orcamento_mb", lambda: A.mb_reservado(pedido["gdl"] / 3) / A.FOLGA_RES)
    mc = CV.converter(m)
    aj = mc.casca_ajuste
    assert aj["ajustada"] and aj["cabe"] and aj["fator"] > 1 and aj["cascas"] < aj["cascas_pedido"]
    assert aj["mb"] <= A.FOLGA_RES * aj["orcamento"]
    assert len(mc.casca_mapa[f_mao]["x"]) == len(CV.converter(m, {"fator": 1.0, "n_min": 4}).casca_mapa[f_mao]["x"])
    for f, mp in mc.casca_mapa.items():                   # mínimo de elementos ao longo da barra
        assert len(mp["x"]) - 1 >= aj["n_min"]
    assert any("ajustada para caber na memória" in a and f"{aj['fator']:g}×" in a for a in mc.avisos_casca)


def test_textos_traduzidos():
    from nucleo import idioma as I
    info = {"fator": 3.0, "n_min": 4, "cascas": 1234, "cascas_pedido": 5678, "gdl": 9, "mb": 2048.0,
            "orcamento": 6144.0, "cabe": True, "ajustada": True}
    from nucleo import casca_malha as CM
    textos = A.textos(info) + A.textos(dict(info, cabe=False))
    linha = CM.resumo({"n_nos": 1, "n_cascas": 0, "n_barras": 0, "ajuste": info}).splitlines()[-1]
    assert "Malha ajustada à memória" in linha and "3×" in linha and "1234" in linha and "5678" in linha
    try:
        for cod, chave in (("en", "Shells"), ("es", "Cáscaras")):
            I.definir(cod)
            for t in textos:
                assert I.t(t).startswith(chave), (cod, I.t(t))
            assert I.t(linha) != linha
    finally:
        I.definir("pt")


@pytest.mark.parametrize("uso", [0.0, 2000.0])
def test_nem_a_mais_grossa_cabe_aviso_sem_memoryerror(monkeypatch, tmp_path, uso):
    """Casca-4: a memória ocupada pelo processo é FIXADA (antes vinha do processo real: numa seleção ampla, com
    ≥ ~300 MB ocupados, erros-48 desconta a base inteira e a malha mais grossa — ~4 MB a mais — cabia nos 6,5 MB de
    10 MB × FOLGA; sozinho passava). 1 MB de orçamento: nem o que a mais grossa pede além do processo cabe."""
    from nucleo.projeto import Projeto
    m = _galpao()
    monkeypatch.setattr(A, "uso_processo_mb", lambda: uso)
    monkeypatch.setattr(A, "orcamento_mb", lambda: 1.0)
    pj = Projeto(os.path.join(tmp_path, "g.$2k"), os.path.join(tmp_path, "g"), m)
    with pytest.raises(CV.MalhaNaoCabe) as e:
        CV.modelo_analise(pj)
    assert "não cabe na memória" in str(e.value) and not isinstance(e.value, MemoryError)
    assert "_sap_casca" not in pj.__dict__


_MEDIR = textwrap.dedent("""
    import ctypes, ctypes.wintypes as W, os, sys, tempfile, shutil
    sys.path.insert(0, sys.argv[1])
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "8")
    from nucleo import casca_config as CC, casca_malha_auto as A
    from nucleo.projeto import Projeto
    from testes.modelos_galpao import galpao
    class PMC(ctypes.Structure):
        _fields_ = [("cb", W.DWORD), ("n", W.DWORD), ("pico", ctypes.c_size_t), ("ws", ctypes.c_size_t)] + [
            (f"x{i}", ctypes.c_size_t) for i in range(6)]
    m = galpao(2, 2, n_combos=2, n_strength=1)
    CC.definir_modelo(m, "cascas")
    A.orcamento_mb = lambda: float(sys.argv[2])
    tmp = tempfile.mkdtemp()
    try:
        pj = Projeto(os.path.join(tmp, "g.$2k"), os.path.join(tmp, "g"), m)
        pj.rodar(pj.combos[0], "1a", "interno")
        aj = pj.__dict__["_sap_casca"].casca_ajuste
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    p = PMC(); p.cb = ctypes.sizeof(p)
    k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = W.HANDLE
    ps = ctypes.WinDLL("psapi"); ps.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.c_void_p, W.DWORD]
    ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
    print(aj["mb_fisica"], p.pico / 2 ** 20, aj["fator"])
""")


@pytest.mark.skipif(sys.platform != "win32", reason="memória do processo (Windows)")
def test_estimativa_dentro_de_30_por_cento(tmp_path):
    from nucleo.paralelo import job_livre_mb
    livre = job_livre_mb()
    if livre is not None and livre < 3000:              # o processo filho fica no mesmo teto (o SuperLU reserva
        pytest.skip("menos de 3 GB livres no Job Object")  # bem mais do que usa)
    arq = tmp_path / "medir.py"
    arq.write_text(_MEDIR, encoding="utf-8")
    r = subprocess.run([sys.executable, "-P", str(arq), RAIZ, "2400"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    est, pico, fator = map(float, r.stdout.split()[-3:])
    assert fator > 1.0
    assert abs(est / pico - 1) <= 0.30, (est, pico)


def _rodar(m):
    import tempfile
    import shutil
    from nucleo.projeto import Projeto
    tmp = tempfile.mkdtemp()
    try:
        pj = Projeto(os.path.join(tmp, "g.$2k"), os.path.join(tmp, "g"), m)
        r = pj.rodar(pj.combos[0], "1a", "interno")
        return r, pj.__dict__["_sap_casca"].casca_ajuste
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@GRANDE
def test_galpao_padrao_em_cascas_cabe():
    m = galpao(n_combos=2, n_strength=1)
    CC.definir_modelo(m, "cascas")
    r, aj = _rodar(m)
    assert aj["ajustada"] and aj["cabe"] and np.isfinite(np.asarray(r.final.desloc)).all()


@GRANDE
def test_galpao_3_4_em_cascas_roda():
    r, aj = _rodar(_galpao(3, 4))
    assert aj["cabe"] and np.isfinite(np.asarray(r.final.desloc)).all()


def test_falta_de_memoria_no_superlu_tem_texto_claro(monkeypatch):
    import scipy.sparse as sp
    import scipy.sparse.linalg as SL
    from nucleo import superlu_dono as SD
    A = sp.identity(5, format="csc")
    for erro in (MemoryError(), RuntimeError("SUPERLU_MALLOC fails for buf in intCalloc() at line 173")):
        def falha(*a, _e=erro, **kw):
            raise _e
        monkeypatch.setattr(SL, "splu", falha)
        with pytest.raises(SD.SemMemoria) as e:
            SD.splu(A)
        assert "Memória insuficiente" in str(e.value) and "5 equações" in str(e.value)

    def singular(*a, **kw):
        raise RuntimeError("Factor is exactly singular")
    monkeypatch.setattr(SL, "splu", singular)
    with pytest.raises(RuntimeError, match="singular"):
        SD.splu(A)
