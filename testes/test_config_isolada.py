"""Testes e janelas fora da tela não gravam nas configurações REAIS do usuário — regressão de 19/dez: a lista de
recentes real (seta do Abrir) tinha arquivos de pastas temporárias de testes/demonstrações (…\\Temp\\tmpXXXX\\c.$2k,
…\\scratchpad\\…\\fg.$2k). A suíte usa OPENFRIM_CONFIG (conftest) e o conftest confere, a cada teste, que o registro
do usuário não ganhou nada de pasta temporária."""
from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QSettings

from testes.conftest import config_real
from testes.test_simulacoes import app  # noqa: F401
from interface import config_janela as CJ


def _recentes_reais():
    return {k: v for k, v in config_real().items() if k.lower().endswith("recentes")}


def test_suite_usa_o_ini_temporario(app):  # noqa: F811
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    assert os.environ.get("OPENFRIM_CONFIG")
    assert j.cfg.format() == QSettings.IniFormat
    assert os.path.normcase(j.cfg.fileName()) == os.path.normcase(os.environ["OPENFRIM_CONFIG"])
    j.modificado = False
    j.close()


def test_janela_fora_da_tela_sem_config_nao_grava_no_registro(app, monkeypatch, tmp_path):  # noqa: F811
    """Script/demonstração sem OPENFRIM_CONFIG: cópia temporária (lê o que o usuário tem; grava fora do registro)."""
    from interface.app import Janela
    monkeypatch.delenv("OPENFRIM_CONFIG", raising=False)
    antes = _recentes_reais()
    j = Janela(fora_da_tela=True)
    try:
        assert j.cfg.format() == QSettings.IniFormat
        assert "openfrim_config_" in j.cfg.fileName()      # .ini temporário (interface.config_janela)
        real = QSettings(CJ.ORG, CJ.APP)
        for k in real.allKeys():                         # o que o usuário tem gravado aparece na cópia
            assert j.cfg.value(k) == real.value(k)
        j.lembrar_arquivo(str(tmp_path / "demo.$2k"))
        j.cfg.sync()
        assert str(tmp_path / "demo.$2k") in j.recentes()
        assert _recentes_reais() == antes                # e o registro não mudou
    finally:
        j.modificado = False
        j.close()


def test_plataforma_offscreen_tambem_e_fora_da_tela(monkeypatch):
    monkeypatch.delenv("OPENFRIM_CONFIG", raising=False)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    assert CJ.abrir(False).format() == QSettings.IniFormat


def test_com_openfrim_config_usa_o_arquivo(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "c.ini"))
    cfg = CJ.abrir(True)
    assert cfg.format() == QSettings.IniFormat and cfg.fileName().endswith("c.ini")


@pytest.mark.skipif(os.name != "nt", reason="registro do Windows")
def test_guarda_do_conftest_le_o_registro_sem_gravar():
    """A conferência do conftest só lê (duas leituras seguidas iguais; nada criado)."""
    assert config_real() == config_real()
