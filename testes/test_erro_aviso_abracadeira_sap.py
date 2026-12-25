"""Exportação para o SAP2000 de andaime com abraçadeiras que giram (hipótese padrão, nucleo.abracadeira_giro): o .$2k
leva a barra da abraçadeira rígida e o SAP2000 dá os resultados do modelo rígido (usuários simulados, andaime:
reações até 43 % e torção dos tubos ≠ 0 contra o programa; com abraçadeiras rígidas nos dois, iguais em 0,00 %).
Até a exportação levar o giro (pendente), a exportação avisa — em pt, en e es (erros-8, 25/dez)."""
from pathlib import Path

import pytest

from nucleo import abracadeira_giro as AG

AQUI = Path(__file__).with_name("usuarios")


def _andaime(tmp_path):
    from nucleo.projeto import Projeto
    return Projeto.abrir(str(AQUI / "modelos" / "andaime.$2k"), tmp_path).sap


def test_andaime_com_abracadeiras_que_giram_avisa(tmp_path):
    m = _andaime(tmp_path)
    av = AG.aviso_sap(m)
    assert av and av.split()[0].isdigit() and int(av.split()[0]) > 0 and "RÍGIDA" in av
    m.abracadeiras_rigidas = True
    assert AG.aviso_sap(m) is None                     # caminho rígido: o .$2k é o modelo


def test_sem_abracadeira_nao_avisa():
    from testes.bateria_sap_erros8 import portico_tubo
    assert AG.aviso_sap(portico_tubo()) is None


@pytest.mark.parametrize("lingua, palavra", [("en", "coupler"), ("es", "abrazadera")])
def test_aviso_traduzido(tmp_path, lingua, palavra):
    from nucleo import idioma
    av = AG.aviso_sap(_andaime(tmp_path))
    try:
        idioma.definir(lingua)
        tr = idioma.t(av)
    finally:
        idioma.definir("pt")
    assert palavra in tr and "giram" not in tr
