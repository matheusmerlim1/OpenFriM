"""Segurança (tempo-64): arquivos escolhidos pelo usuário fora do .$2k — modelo de folha (.json) e o .$2k aberto na
versão web — com dado ruim dão mensagem clara (ValueError) e nada entra no modelo."""
import json
from pathlib import Path

import pytest

from nucleo.detalhe import modelos_folha as MF

BASE = Path(__file__).resolve().parent / "erro_2l_antiga.$2k"


def _json(tmp_path, d, texto=None):
    p = tmp_path / "f.json"
    p.write_text(texto if texto is not None else json.dumps({"openfrim_modelo_folha": 1, **d}), encoding="utf-8")
    return p


def test_modelo_de_folha_bom_ida_e_volta(tmp_path):
    mod = {"nome": "X", "formato": "A3", "linhas": [[0, 0, 10, 10]], "textos": [[1, 2, 3, "t"]]}
    out = MF.abrir(MF.salvar(mod, tmp_path / "b.json"))
    assert out["linhas"] == [[0.0, 0.0, 10.0, 10.0]] and out["nome"] == "X" and out["formato"] == "A3"


@pytest.mark.parametrize("d", [
    {"linhas": [5, 6]},                       # número no lugar da lista
    {"campos": ["nao", "e", "dict"]},         # lista no lugar do dicionário
    {"textos": [None]},
    {"formato": {"a": 1}},                    # formato que nem é texto: cai no padrão (não quebra)
])
def test_tipo_errado_vira_mensagem(tmp_path, d):
    p = _json(tmp_path, d)
    if "formato" in d:
        assert MF.abrir(p)["formato"] == MF.F.PADRAO
        return
    with pytest.raises(ValueError, match="corrompido"):
        MF.abrir(p)


def test_numero_nao_finito_recusado(tmp_path):
    for txt in ('{"openfrim_modelo_folha": 1, "linhas": [[0, NaN, 1, 1]]}',
                '{"openfrim_modelo_folha": 1, "moldura": [0, 0, Infinity, 1]}',
                '{"openfrim_modelo_folha": 1, "linhas": [["0", "inf", 1, 1]]}'):
        with pytest.raises(ValueError, match="não finito"):
            MF.abrir(_json(tmp_path, {}, txt))


def test_json_quebrado_e_grande_demais(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        MF.abrir(_json(tmp_path, {}, '{"openfrim_modelo_folha": 1, "linhas": [[0,'))
    monkeypatch.setattr(MF, "MAX_JSON", 10)
    with pytest.raises(ValueError, match="grande demais"):
        MF.abrir(_json(tmp_path, {"nome": "x" * 50}))


def test_web_abrir_s2k_corrompido_e_valueerror():
    from nucleo import web
    texto = BASE.read_text(encoding="utf-8").replace("XorR=500 ", "XorR=nan ", 1)
    with pytest.raises(ValueError, match="não é um número finito") as e:
        web.abrir("m.$2k", texto.encode("utf-8"))
    assert type(e.value) is ValueError                # o trabalhador da página só mostra a mensagem de ValueError
