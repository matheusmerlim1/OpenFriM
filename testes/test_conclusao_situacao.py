"""Frase da CONCLUSÃO da memória (23/dez): quando um perfil reprova, o deslocamento que passa não pode aparecer como
reprovado — a frase diz o que NÃO ATENDE e o que ATENDE."""
from nucleo.memoria_calculo.resumo import _situacao

_AISC = {1: {"razao": 1.02, "secao": "U 4 x 1/8", "combo": "C1"}, 2: {"razao": 0.5, "secao": "U 3", "combo": "C1"}}
_FL_OK = (0.75, "6,46 mm ≤ 8,57 mm", True)
_FL_NAO = (1.2, "10 mm > 8,57 mm", False)
_N = "NBR 8800"


def test_atende_tudo():
    s = _situacao(True, [], _FL_OK, [], {2: _AISC[2]}, _N)
    assert s == "A estrutura ATENDE à NBR 8800 e ao limite de deslocamento em serviço."


def test_perfil_reprova_flecha_passa():
    s = _situacao(False, [1], _FL_OK, [], _AISC, _N)
    assert s.startswith("A estrutura NÃO ATENDE à NBR 8800.")
    assert "O deslocamento em serviço ATENDE ao limite." in s
    assert "NÃO ATENDE ao limite" not in s


def test_so_flecha_reprova():
    s = _situacao(False, [], _FL_NAO, [], {2: _AISC[2]}, _N)
    assert "Os perfis ATENDEM à NBR 8800." in s
    assert "O deslocamento em serviço NÃO ATENDE ao limite." in s


def test_verificacao_complementar_reprova():
    extras = [["Chumbadores", "1,10", "—", "—", "NÃO ATENDE"]]
    s = _situacao(False, [], None, extras, {2: _AISC[2]}, _N)
    assert "Os perfis ATENDEM" in s and "NÃO ATENDE: Chumbadores." in s


def test_traducoes_existem():
    import json
    from pathlib import Path
    base = Path(__file__).resolve().parents[1] / "nucleo" / "idioma"
    for l in ("en", "es"):
        j = json.loads((base / f"{l}_relatorio_01.json").read_text(encoding="utf-8"))["exato"]
        for k in ("Os perfis ATENDEM", "O deslocamento em serviço ATENDE ao limite.",
                  "O deslocamento em serviço NÃO ATENDE ao limite.", "NÃO ATENDE: "):
            assert k in j
