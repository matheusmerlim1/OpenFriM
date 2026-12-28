"""Tempo r58 (3): salvar o projeto (.$2k) — o mesmo texto, mais rápido.

- exportar_sap_tabelas._linha formata float/int/str simples ali mesmo (o texto de _v);
- nos_barras.direcao_nome guardado por (x, y, z) (o mesmo nome do allclose com cada direção; erro igual).
O arquivo do andaime grande salvo é o mesmo, byte a byte, do salvo com as duas funções antigas."""
import numpy as np
import pytest

from nucleo.edicao import exportar_sap_tabelas as ET
from nucleo.edicao import nos_barras as NB
from testes.cronometro import mais_rapida


def _linha_antiga(**kw) -> str:
    return "   " + "   ".join(f"{k}={ET._v(v)}" for k, v in kw.items())


def _direcao_antiga(v) -> str:
    for k, d in NB.DIRECOES.items():
        if np.allclose(d, v):
            return k
    raise ValueError(f"direção {v} sem nome no SAP2000")


VALORES = [0.0, -0.0, 1.0, 1e-300, 1.2345678901234, -7e22, float("inf"), float("nan"), 0, 7, -3, True, False,
           np.float64(2.5), np.int64(4), np.float32(1.5), "Yes", "", "com espaço", "a=b", [1, "x y"], {"a": 1},
           (2.0, "b"), None]


def test_linha_igual():
    for k, v in enumerate(VALORES):
        assert ET._linha(A=v, B=k, C=VALORES[-k - 1]) == _linha_antiga(A=v, B=k, C=VALORES[-k - 1])
    assert ET._linha() == _linha_antiga()


def test_linha_mais_rapida():
    kw = {"Frame": 12345, "Joint": "N12", "X": 1234.5678, "Y": -0.25, "Z": 3e3, "Mirror": False, "Nome": "W 200"}
    mais_rapida(lambda: [ET._linha(**kw) for _ in range(3000)], lambda: [_linha_antiga(**kw) for _ in range(3000)])


def test_direcao_igual_ao_allclose():
    rng = np.random.default_rng(4)
    vs = [d.copy() for d in NB.DIRECOES.values()] + [d + 1e-9 for d in NB.DIRECOES.values()]
    vs += [d + 1e-4 for d in NB.DIRECOES.values()] + list(rng.normal(size=(50, 3)))
    vs += [[0, 0, -1], (0.0, 0.0, -1.0), np.array([0, 0, -1], int), [np.nan, 0, 1], [0.0, 1.0, 0.0]]
    for _ in range(2):                                     # a 2ª volta vem do guardado
        for v in vs:
            try:
                esperado = _direcao_antiga(v)
            except ValueError:
                with pytest.raises(ValueError):
                    NB.direcao_nome(v)
                continue
            assert NB.direcao_nome(v) == esperado


def test_arquivo_salvo_igual(tmp_path, monkeypatch):
    from nucleo.edicao import exportar_sap as ES
    from testes.modelos_grandes import andaime_grande
    m = andaime_grande(6, 2, 3, 3)
    novo = ES.escrever_s2k(m, tmp_path / "novo.$2k", limpo=True).read_bytes()
    monkeypatch.setattr(ES, "_linha", _linha_antiga)
    monkeypatch.setattr(ES, "direcao_nome", _direcao_antiga)
    monkeypatch.setattr(ET, "_linha", _linha_antiga)    # as tabelas das áreas e dos links
    velho = ES.escrever_s2k(m, tmp_path / "velho.$2k", limpo=True).read_bytes()
    assert novo.replace(b"novo.$2k", b"") == velho.replace(b"velho.$2k", b"")
