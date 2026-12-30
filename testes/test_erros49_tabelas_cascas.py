"""Erros r49 (9): botão Tabelas (aba Resultados) com o modelo em CASCAS — KeyError na "Element Joint Forces - Frames"
(a barra virou cascas e não está no mapa das barras): a janela das tabelas não abria e o erro ia para o registro."""
import os

from nucleo import casca_config as CC
from nucleo import tabelas_sap
from nucleo.projeto import Projeto

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


def test_todas_as_tabelas_em_cascas(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    p = Projeto.abrir(MODELO, tmp_path / "t")
    CC.definir_modelo(p.sap, "cascas")
    p.atualizar()
    rods = [p.rodar(p.combos[0], an, "interno") for an in ("1a", "flamb")]
    nomes = {t[0]: t for t in tabelas_sap.todas(p, rods, p.verificar_aisc("1a", True, "interno"))}
    assert "Element Joint Forces - Frames" in nomes and "Joint Displacements" in nomes
    assert len(nomes["Joint Displacements"][2]) == len(p.sap.juntas)


def test_pontas_no_modelo_em_barras_continua(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    p = Projeto.abrir(MODELO, tmp_path / "b")
    r = p.rodar(p.combos[0], "1a", "interno")
    assert len(tabelas_sap.forcas_nas_pontas(p, r)) == 2 * len(p.sap.barras)
