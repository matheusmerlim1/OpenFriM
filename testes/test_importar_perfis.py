"""Biblioteca de perfis do SOLIDWORKS (15/dez: "tem tubos que não estão no programa"): além da pasta padrão, as
"Weldment Profile Folders" das opções do SOLIDWORKS (ex. a da empresa, com os tubos NBR 5590). Sem SOLIDWORKS."""
import json

import pytest

from nucleo import importar_perfis as IP
from nucleo import perfis_sw as P


def test_chave_da_pasta_padrao_e_da_empresa(tmp_path):
    emp = tmp_path / "SolidworksDB" / "Weldment Profiles"
    arq = emp / "Profiles" / "TUBO REDONDO NBR 5590 (Schedule).SLDLFP"
    assert IP.chave(emp, arq) == "SolidworksDB/Profiles/TUBO REDONDO NBR 5590 (Schedule).SLDLFP"
    assert IP.chave(IP.PADRAO, IP.PADRAO / "ansi" / "pipe.sldlfp") == "ansi/pipe.sldlfp"


def test_pastas_das_opcoes_do_solidworks(monkeypatch, tmp_path):
    emp = tmp_path / "SolidworksDB" / "Weldment Profiles"
    emp.mkdir(parents=True)
    import winreg

    class K:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(winreg, "OpenKey", lambda *a: K())
    versoes = ["SOLIDWORKS 2023"]
    monkeypatch.setattr(winreg, "EnumKey", lambda k, i: versoes[i] if i < len(versoes) else (_ for _ in ()).throw(OSError()))
    monkeypatch.setattr(winreg, "QueryValueEx", lambda k, n: (f"{emp};{tmp_path / 'nao existe'}", 1))
    monkeypatch.setattr(IP, "PADRAO", tmp_path / "padrao-ausente")
    assert IP.pastas() == [emp]


def test_tubo_da_empresa_entra_no_catalogo(monkeypatch, tmp_path):
    """Bruto com o tubo NBR 5590 da pasta da empresa → perfil no seletor (catálogo refeito sem SOLIDWORKS)."""
    monkeypatch.setattr(P, "ARQ_BRUTO", tmp_path / "bruto.json")
    monkeypatch.setattr(P, "ARQ_CATALOGO", tmp_path / "cat.json")
    P.ARQ_BRUTO.write_text(json.dumps({"SolidworksDB/Profiles/TUBO REDONDO NBR 5590 (Schedule).SLDLFP": {
        "TUBO SCH. 80 Ø168,30 x 10,97 ESP. mm": [["C", 0, 0, 84.15], ["C", 0, 0, 73.18]]}}), encoding="utf-8")
    monkeypatch.setattr(IP, "pastas", lambda: [])
    r = IP.importar(refazer=True)
    cat = json.loads(P.ARQ_CATALOGO.read_text(encoding="utf-8"))
    nome = "TUBO_SCH._80_Ø168,30_x_10,97_ESP._mm"
    assert r["perfis"] == 1 and cat[nome]["forma"] in ("Pipe", "O") and "SolidworksDB" in cat[nome]["familia"]
    assert cat[nome]["d"] == pytest.approx(168.3, abs=0.1)
    P.carregar.cache_clear()
    from nucleo.edicao.secoes import catalogo
    catalogo.cache_clear()
