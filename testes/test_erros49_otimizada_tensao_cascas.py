"""Erros r49 (7): Análise otimizada com o modelo em CASCAS — a coluna/gráfico "maior tensão" saía 0 MPa em todas as
variantes (a malha em cascas não tem elemento de barra e só as barras eram lidas). Agora vale a maior tensão normal
das cascas (face pior), da mesma ordem da tensão normal das barras no modelo em barras."""
import os

from nucleo import casca_config as CC
from nucleo.otimizacao import rodar as RO
from nucleo.otimizacao import variaveis as V
from nucleo.projeto import Projeto

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


def _tensao(tmp_path, modo, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    p = Projeto.abrir(MODELO, tmp_path / modo)
    CC.definir_modelo(p.sap, modo)
    p.atualizar()
    v0 = V.descobrir(p.sap)[0]
    r = RO.rodar_variante(p, [v0], {v0["chave"]: v0["atual"]}, ["AISC 360-16"], 1.0)
    assert r["erro"] is None
    return r["tensao"]


def test_maior_tensao_em_cascas_nao_e_zero(tmp_path, monkeypatch):
    barras = _tensao(tmp_path, "barras", monkeypatch)
    cascas = _tensao(tmp_path, "cascas", monkeypatch)
    assert barras > 0 and cascas > 0
    assert 0.5 < cascas / barras < 2.0


def test_tensao_cascas_zero_no_modelo_em_barras(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    p = Projeto.abrir(MODELO, tmp_path / "b")
    r = p.rodar(p.combos[0], "1a", "interno")
    assert RO._tensao_cascas(p, r) == 0.0
