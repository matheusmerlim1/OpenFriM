"""Segurança (tempo-64): .$2k/.s2k corrompido ou malicioso é recusado com mensagem clara (nucleo/sap/entrada_valida),
sem travar nem deixar valor não finito entrar no modelo; o arquivo bom continua abrindo igual."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from nucleo.leitor_s2k import ler_tabelas
from nucleo.projeto import Projeto
from nucleo.sap import entrada_valida as EV

BASE = (Path(__file__).resolve().parent / "erro_2l_antiga.$2k").read_text(encoding="utf-8")


def _abrir(tmp_path, texto):
    p = tmp_path / "m.$2k"
    p.write_text(texto, encoding="utf-8")
    antes = p.read_bytes()
    try:
        return Projeto.abrir(p, pasta_trabalho=tmp_path / "pt")
    finally:
        assert p.read_bytes() == antes                       # o arquivo do usuário nunca é regravado
        assert not (tmp_path / "pt").exists()                # nada gravado na pasta de trabalho


def test_arquivo_bom_abre(tmp_path):
    m = _abrir(tmp_path, BASE).sap
    assert len(m.juntas) == 14 and len(m.barras) == 25
    assert all(np.isfinite(p).all() for p in m.juntas.values())


@pytest.mark.parametrize("velho,novo,trecho", [
    ("XorR=500 ", "XorR=nan ", "XorR=nan"),
    ("XorR=500 ", "XorR=1e999 ", "XorR=inf"),
    ("XorR=500 ", "XorR=-inf ", "XorR=-inf"),
    ("Area=463.70875", "Area=inf", "Area=inf"),
    ("E1=199947.9788", "E1=NaN", "E1=nan"),
])
def test_numero_nao_finito_recusado(tmp_path, velho, novo, trecho):
    with pytest.raises(EV.ArquivoInvalido, match="não é um número finito") as e:
        _abrir(tmp_path, BASE.replace(velho, novo, 1))
    assert trecho in str(e.value) and "registro" in str(e.value)


def test_campo_ausente_e_texto_no_lugar_de_numero(tmp_path):
    with pytest.raises(EV.ArquivoInvalido, match="falta o campo 'Y'"):
        _abrir(tmp_path, BASE.replace("XorR=500   Y=0", "XorR=500", 1))
    with pytest.raises(EV.ArquivoInvalido, match="valor inválido"):
        _abrir(tmp_path, BASE.replace("XorR=500 ", "XorR=abc ", 1))


def test_lixo_binario_nao_abre_como_modelo_vazio(tmp_path):
    with pytest.raises(EV.ArquivoInvalido, match="nenhuma tabela"):
        _abrir(tmp_path, "\x00\x01\x02 lixo" * 500)
    p = tmp_path / "vazio.$2k"
    p.write_text("", encoding="utf-8")
    assert ler_tabelas(p) == {}                              # vazio continua sendo modelo vazio (sem erro)


def test_arquivo_grande_demais_nem_e_lido(tmp_path, monkeypatch):
    p = tmp_path / "g.$2k"
    p.write_text(BASE, encoding="utf-8")
    monkeypatch.setattr(EV, "MAX_BYTES", 100)
    with pytest.raises(EV.ArquivoInvalido, match="grande demais"):
        ler_tabelas(p)


def test_rotulo_nan_continua_nome(tmp_path):
    p = tmp_path / "r.$2k"
    p.write_text('TABLE:  "CONNECTIVITY - AREA"\n   Area=nan   NumJoints=3   Joint1=1   Joint2=2   Joint3=3\n',
                 encoding="utf-8")
    assert ler_tabelas(p)["CONNECTIVITY - AREA"][0]["NumJoints"] == 3.0


def test_coordenada_estourada_na_conversao():
    m = SimpleNamespace(juntas={1: np.array([0.0, 0.0, 0.0]), 2: np.array([np.inf, 0.0, 0.0])},
                        rotulos={"juntas": {2: "N2"}})
    with pytest.raises(EV.ArquivoInvalido, match="nó N2"):
        EV.conferir_modelo(m)


def test_erro_de_codigo_nao_e_mascarado():
    assert EV.erro_de_montagem(RuntimeError("x")) is None
    assert EV.erro_de_montagem(ValueError("barra 1: nó 9 não existe")) is None
