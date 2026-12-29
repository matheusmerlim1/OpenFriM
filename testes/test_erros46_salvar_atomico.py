"""Regressão (erros-46): o .$2k era gravado direto por cima do projeto (write_text trunca antes): uma falha no meio
da gravação (disco cheio, unidade de rede que caiu) deixava o projeto pela metade, sem a versão anterior. Agora grava
num temporário ao lado e troca no fim (os.replace)."""
from pathlib import Path

import pytest

from nucleo import modelos_prontos as MP
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k


def test_falha_no_meio_mantem_o_arquivo_anterior(tmp_path, monkeypatch):
    m = MP.gerar("plataforma")
    arq = escrever_s2k(m, tmp_path / "p.$2k")
    antes = arq.read_bytes()
    original = Path.write_text

    def metade(self, texto, *a, **k):
        original(self, texto[: len(texto) // 2], *a, **k)
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_text", metade)
    with pytest.raises(OSError):
        escrever_s2k(m, arq)
    monkeypatch.undo()
    assert arq.read_bytes() == antes
    assert [p.name for p in tmp_path.iterdir()] == ["p.$2k"]          # sem o temporário
    assert len(ler_sap(arq).barras) == len(m.barras)


def test_gravacao_normal_igual(tmp_path):
    m = MP.gerar("plataforma")
    a = escrever_s2k(m, tmp_path / "a.$2k")
    b = escrever_s2k(m, a)                                          # por cima de si mesmo
    assert b == a and [p.name for p in tmp_path.iterdir()] == ["a.$2k"]
    assert len(ler_sap(a).barras) == len(m.barras)
