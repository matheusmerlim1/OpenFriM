"""Rodada 46 de tempo (testes que dependem da ordem): o conftest devolve TODAS as configurações da sessão de testes
ao que eram no início de cada teste — test_diagrama deixava vista/diagrama = 0 e o test_erro_relatorio_segundo_plano
seguinte gerava as figuras sem o diagrama (Word com o nome de outra figura igual, só no lote). Os testes deste
arquivo rodam em ordem: o 1º grava, o 2º confere que nada passou."""
from interface import config_janela
from testes.conftest import _restaurar_config

_CHAVES = {"vista/diagrama": "0", "t46/nova": "x", "grafico/opcoes": "{}"}


def test_1_grava_configuracoes():
    cfg = config_janela.abrir()
    for k, v in _CHAVES.items():
        cfg.setValue(k, v)
    cfg.sync()
    assert config_janela.abrir().value("vista/diagrama") == "0"


def test_2_nada_passou_do_teste_anterior():
    cfg = config_janela.abrir()
    assert not any(cfg.contains(k) for k in _CHAVES)


def test_restaurar_config_volta_ao_estado_de_antes():
    cfg = config_janela.abrir()
    cfg.setValue("t46/fica", "a")
    cfg.setValue("t46/muda", "b")
    antes = {k: cfg.value(k) for k in cfg.allKeys()}
    cfg.setValue("t46/muda", "c")
    cfg.setValue("t46/sai", "d")
    cfg.remove("t46/fica")
    _restaurar_config(cfg, antes)
    assert {k: cfg.value(k) for k in cfg.allKeys()} == antes
    for k in ("t46/fica", "t46/muda"):
        cfg.remove(k)
